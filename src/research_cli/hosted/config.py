"""Load a mounted caller registry once at startup; never consult a user's profile."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass, field
from pathlib import Path


_INDEX_KEYS = {"TGSTAT_IDR", "TGSTAT_IDRK", "TGSTAT_SIRK", "TGSTAT_CSRK", "TGSTAT_SETTINGS"}
_MESSAGE_KEYS = {"TELEGRAM_API_ID", "TELEGRAM_API_HASH", "TELEGRAM_SESSION"}
PROVIDER_KEYS = {
    "bgpt": {"BGPT_API_KEY"},
    "brave": {"BRAVE_API_KEY", "BRAVE_SEARCH_API_KEY"},
    "exa": {"EXA_API_KEY"},
    "firecrawl": {"FIRECRAWL_API_KEY"},
    "reddit": {"REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"},
    "x": {"X_AUTH_TOKEN", "X_CT0"},
    "telegram": _INDEX_KEYS | _MESSAGE_KEYS,
}
_ALLOWED = frozenset().union(*PROVIDER_KEYS.values())
_SESSIONS = {"TELEGRAM_SESSION", "TGSTAT_SIRK", "X_AUTH_TOKEN"}


@dataclass(frozen=True)
class Caller:
    id: str
    identity: str = field(repr=False)
    providers: dict[str, str] = field(repr=False)

    def keys_for(self, provider: str, operation: str, *, enrich: bool = False) -> dict[str, str]:
        allowed = PROVIDER_KEYS[provider]
        if provider == "x" and operation != "search":
            return {}
        if provider == "telegram":
            if operation in {"get", "download"}:
                allowed = _MESSAGE_KEYS
            elif operation in {"sources", "mentions", "export"} or (operation == "search" and not enrich):
                allowed = _INDEX_KEYS
            elif operation != "search":
                return {}
        return {key: self.providers[key] for key in allowed if key in self.providers}


class Callers:
    def __init__(self, entries: list[Caller], *, trusted_ingress: bool):
        self._entries = tuple(entries)
        self.trusted_ingress = trusted_ingress

    def authenticate(self, header: str | None, *, login: str | None = None) -> Caller | None:
        if self.trusted_ingress:
            if header is not None or not login:
                return None
            return next((c for c in self._entries if c.identity == login), None)
        if login is not None:
            return None
        # Operator-issued, high-entropy tokens only. These are not passwords.
        match = re.fullmatch(r"Bearer ([A-Za-z0-9._~-]{32,256})", header or "", re.ASCII | re.I)
        if not match:
            return None
        digest = hashlib.sha256(match[1].encode("ascii")).hexdigest()
        found = None
        for caller in self._entries:
            if hmac.compare_digest(digest, caller.identity):
                found = caller
        return found


def unique_object(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate key")
    return result


def _provider_settings(value: object, *, required: bool = False) -> dict[str, str]:
    if not isinstance(value, dict) or not value.keys() <= _ALLOWED:
        raise ValueError("unknown provider setting")
    if required and not value:
        raise ValueError("expected provider settings")
    for setting in value.values():
        if not isinstance(setting, str) or not setting or not setting.isprintable() or setting != setting.strip():
            raise ValueError("invalid provider setting")
    return value


def validate_providers(value: object) -> dict[str, str]:
    """Validate a service-level provider mapping; it must hold at least one allowed setting."""
    return dict(_provider_settings(value, required=True))


def _caller(entry: dict, trusted_ingress: bool) -> Caller:
    key = "login" if trusted_ingress else "token_sha256"
    if not isinstance(entry, dict) or set(entry) != {"id", key, "providers"}:
        raise ValueError("unexpected caller fields")
    caller = Caller(entry["id"], entry[key], _provider_settings(entry["providers"]))
    if not isinstance(caller.id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", caller.id):
        raise ValueError("invalid caller ID")
    pattern = r"[a-z0-9._+-]{1,64}@[a-z0-9.-]{1,189}" if trusted_ingress else r"[0-9a-f]{64}"
    if not isinstance(caller.identity, str) or not re.fullmatch(pattern, caller.identity):
        raise ValueError("invalid identity")
    return caller


def load_callers(path: Path, *, trusted_ingress: bool = False) -> Callers:
    with path.open("rb") as source:
        raw = source.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("configuration too large")
    document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(document, dict) or set(document) != {"callers"}:
        raise ValueError("expected a callers registry")
    entries = document["callers"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= 256:
        raise ValueError("expected 1 to 256 callers")
    callers = [_caller(entry, trusted_ingress) for entry in entries]
    if len({c.id for c in callers}) != len(callers) or len({c.identity for c in callers}) != len(callers):
        raise ValueError("duplicate caller ID or identity")
    for key in _SESSIONS:
        sessions = [c.providers[key] for c in callers if key in c.providers]
        if len(set(sessions)) != len(sessions):
            raise ValueError("personal sessions cannot be shared across callers")
    return Callers(callers, trusted_ingress=trusted_ingress)


def load_providers(path: Path) -> dict[str, str]:
    """Load the single service-level provider file for a private tailnet service."""
    with path.open("rb") as source:
        raw = source.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("configuration too large")
    document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    if not isinstance(document, dict) or set(document) != {"providers"}:
        raise ValueError("expected a provider configuration")
    return validate_providers(document["providers"])
