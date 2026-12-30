"""X (Twitter) post search and tweet content.

Search: logged-in web GraphQL SearchTimeline (public web Bearer, ct0 CSRF,
auth_token cookie, generated x-client-transaction-id).
Content (threads + replies): public api.fxtwitter.com without auth/cookies.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.parse import urlparse

from research_cli.errors import MissingKeyError, ProviderHttpError
from research_cli.http import (
    HttpRequest,
    Transport,
    execute_json,
    join_url,
    urllib_transport,
    with_query,
)
from research_cli.providers.x_transaction import (
    EXTRA_BYTE,
    KEYWORD,
    ClientTransaction,
    extract_main_script_url,
    extract_ondemand_hash,
    ondemand_url,
)
from research_cli.update import cache_dir

DEFAULT_ORIGIN = "https://x.com"
FXTWITTER_ORIGIN = "https://api.fxtwitter.com"
ASSET_ORIGIN = "https://abs.twimg.com"
HOME_PATH = "/home"
ROOT_PATH = "/"
# Public web client token shipped in the JS bundle (not a user secret).
WEB_BEARER = (
    "AAAAAAAAAAAAAAAAAAAAANRILgAAAAAAnNwIzUejRCOuH5E6I8xnZz4puTs="
    "1Zv7ttfk8LF81IUq16cHjhLTvJu4FA33AGWWjCpTnA"
)
BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/151.0.0.0 Safari/537.36"
)
PRODUCTS = {
    "latest": "Latest",
    "top": "Top",
    "people": "People",
    "media": "Photos",
}
# Captured from the live web client 2026-08-28. Unknown flags default True.
DEFAULT_FEATURES: dict[str, bool] = {
    "rweb_video_screen_enabled": False,
    "rweb_cashtags_enabled": True,
    "profile_label_improvements_pcf_label_in_post_enabled": True,
    "responsive_web_profile_redirect_enabled": True,
    "rweb_tipjar_consumption_enabled": False,
    "verified_phone_label_enabled": False,
    "creator_subscriptions_tweet_preview_api_enabled": True,
    "responsive_web_graphql_timeline_navigation_enabled": True,
    "premium_content_api_read_enabled": False,
    "communities_web_enable_tweet_community_results_fetch": True,
    "c9s_tweet_anatomy_moderator_badge_enabled": True,
    "responsive_web_grok_analyze_button_fetch_trends_enabled": False,
    "responsive_web_grok_analyze_post_followups_enabled": True,
    "rweb_cashtags_composer_attachment_enabled": True,
    "responsive_web_jetfuel_frame": True,
    "responsive_web_grok_share_attachment_enabled": True,
    "responsive_web_grok_annotations_enabled": True,
    "articles_preview_enabled": True,
    "responsive_web_edit_tweet_api_enabled": True,
    "rweb_conversational_replies_downvote_enabled": False,
    "graphql_is_translatable_rweb_tweet_is_translatable_enabled": True,
    "view_counts_everywhere_api_enabled": True,
    "longform_notetweets_consumption_enabled": True,
    "responsive_web_twitter_article_tweet_consumption_enabled": True,
    "content_disclosure_indicator_enabled": True,
    "content_disclosure_ai_generated_indicator_enabled": True,
    "responsive_web_grok_show_grok_translated_post": True,
    "responsive_web_grok_analysis_button_from_backend": True,
    "post_ctas_fetch_enabled": False,
    "freedom_of_speech_not_reach_fetch_enabled": True,
    "standardized_nudges_misinfo": True,
    "tweet_with_visibility_results_prefer_gql_limited_actions_policy_enabled": True,
    "longform_notetweets_rich_text_read_enabled": True,
    "longform_notetweets_inline_media_enabled": False,
    "responsive_web_grok_image_annotation_enabled": True,
    "responsive_web_grok_imagine_annotation_enabled": True,
    "responsive_web_grok_community_note_auto_translation_is_enabled": True,
    "responsive_web_enhance_cards_enabled": False,
}
FALLBACK_QUERY_IDS = {
    "SearchTimeline": "hyPfJYJ_XAtDYoslQc-Rgg",
}
_OP_RE = re.compile(
    r'queryId:"([A-Za-z0-9_-]+)",operationName:"(SearchTimeline)"'
    r',operationType:"query",metadata:\{featureSwitches:(\[[^\]]*\])'
)
_STATUS_RE = re.compile(r"(?:/status/|/i/web/status/)(\d+)")
BOOTSTRAP_TTL_S = 3600.0
BOOTSTRAP_CACHE_VERSION = 1
COOKIE_EXPIRED = "x cookies expired; set X_AUTH_TOKEN and X_CT0"


@dataclass(frozen=True)
class GraphQLOp:
    query_id: str
    features: dict[str, bool]


@dataclass
class XClient:
    tx: ClientTransaction
    ops: dict[str, GraphQLOp]


def bootstrap_cache_file(
    origin: str, environ: Mapping[str, str] | None = None
) -> Path:
    env = os.environ if environ is None else environ
    digest = hashlib.sha256(origin.rstrip("/").encode("utf-8")).hexdigest()[:16]
    return cache_dir(env) / "x-bootstrap" / f"{digest}.json"


def _client_to_blob(origin: str, saved_at: float, client: XClient) -> dict[str, Any]:
    return {
        "version": BOOTSTRAP_CACHE_VERSION,
        "origin": origin.rstrip("/"),
        "saved_at": saved_at,
        "key_bytes": base64.b64encode(client.tx.key_bytes).decode("ascii"),
        "animation_key": client.tx.animation_key,
        "keyword": client.tx.keyword,
        "extra": client.tx.extra,
        "ops": {
            name: {"query_id": op.query_id, "features": dict(op.features)}
            for name, op in client.ops.items()
        },
    }


def _client_from_blob(data: Any) -> XClient | None:
    if not isinstance(data, dict):
        return None
    if data.get("version") != BOOTSTRAP_CACHE_VERSION:
        return None
    key_b64 = data.get("key_bytes")
    animation_key = data.get("animation_key")
    if not isinstance(key_b64, str) or not isinstance(animation_key, str):
        return None
    if not key_b64 or not animation_key:
        return None
    try:
        key_bytes = base64.b64decode(key_b64)
    except (ValueError, TypeError):
        return None
    if not key_bytes:
        return None
    extra_raw = data.get("extra", EXTRA_BYTE)
    try:
        extra = int(extra_raw)
    except (TypeError, ValueError):
        return None
    keyword = data.get("keyword") or KEYWORD
    if not isinstance(keyword, str):
        return None
    ops: dict[str, GraphQLOp] = {}
    raw_ops = data.get("ops") or {}
    if not isinstance(raw_ops, dict):
        return None
    for name, raw in raw_ops.items():
        if not isinstance(name, str) or not isinstance(raw, dict):
            return None
        query_id = raw.get("query_id")
        if not isinstance(query_id, str) or not query_id:
            return None
        features_raw = raw.get("features") or {}
        if not isinstance(features_raw, dict):
            return None
        features = {str(flag): bool(value) for flag, value in features_raw.items()}
        ops[name] = GraphQLOp(query_id=query_id, features=features)
    return XClient(
        tx=ClientTransaction(
            key_bytes=key_bytes,
            animation_key=animation_key,
            keyword=keyword,
            extra=extra,
        ),
        ops=ops,
    )


def _read_disk_bootstrap(
    origin: str,
    environ: Mapping[str, str],
    now: float,
) -> XClient | None:
    path = bootstrap_cache_file(origin, environ)
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("origin") != origin.rstrip("/"):
        return None
    try:
        saved_at = float(data.get("saved_at"))
    except (TypeError, ValueError):
        return None
    if now - saved_at >= BOOTSTRAP_TTL_S:
        return None
    return _client_from_blob(data)


def _write_disk_bootstrap(
    origin: str,
    environ: Mapping[str, str],
    now: float,
    client: XClient,
) -> None:
    path = bootstrap_cache_file(origin, environ)
    blob = _client_to_blob(origin, now, client)
    tmp = path.with_name(path.name + ".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(blob, separators=(",", ":")), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def _cookie_header(auth_token: str, ct0: str) -> str:
    return f"auth_token={auth_token}; ct0={ct0}"


def _asset_origin(origin: str) -> str:
    if origin.rstrip("/") == DEFAULT_ORIGIN:
        return ASSET_ORIGIN
    return origin.rstrip("/")


def _rewrite_asset_url(url: str, origin: str) -> str:
    if origin.rstrip("/") == DEFAULT_ORIGIN:
        return url
    parsed = urlparse(url)
    if parsed.scheme in {"http", "https"} and parsed.netloc in {
        "abs.twimg.com",
        "x.com",
        "twitter.com",
    }:
        return join_url(origin, parsed.path)
    if url.startswith("/"):
        return join_url(origin, url)
    return url


def _page_headers(auth_token: str, ct0: str) -> dict[str, str]:
    return {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Cookie": _cookie_header(auth_token, ct0),
        "User-Agent": BROWSER_UA,
        "x-csrf-token": ct0,
        "x-twitter-auth-type": "OAuth2Session",
        "x-twitter-active-user": "yes",
        "x-twitter-client-language": "en",
    }


def _graphql_headers(
    auth_token: str,
    ct0: str,
    tid: str,
    *,
    origin: str,
    referer_path: str = "/search",
) -> dict[str, str]:
    referer = join_url(origin, referer_path)
    return {
        "Accept": "*/*",
        "Authorization": f"Bearer {WEB_BEARER}",
        "Content-Type": "application/json",
        "Cookie": _cookie_header(auth_token, ct0),
        "Referer": referer,
        "User-Agent": BROWSER_UA,
        "x-client-transaction-id": tid,
        "x-csrf-token": ct0,
        "x-twitter-active-user": "yes",
        "x-twitter-auth-type": "OAuth2Session",
        "x-twitter-client-language": "en",
    }


def _execute_text(
    request: HttpRequest,
    *,
    transport: Transport | None,
    timeout: float,
) -> str:
    send = transport if transport is not None else (
        lambda req: urllib_transport(req, timeout=timeout)
    )
    try:
        response = send(request)
    except (URLError, TimeoutError, OSError) as exc:
        raise ProviderHttpError("x", 0, str(exc)) from exc
    text = response.body.decode("utf-8", errors="replace")
    if response.status in {401, 403}:
        raise MissingKeyError(
            "x", ("X_AUTH_TOKEN", "X_CT0"), detail=COOKIE_EXPIRED
        )
    if response.status >= 400:
        raise ProviderHttpError("x", response.status, text[:500] or "empty body")
    if not text.strip():
        raise ProviderHttpError("x", response.status, "empty response body")
    return text


def _raise_if_expired(exc: ProviderHttpError) -> None:
    if exc.status in {401, 403}:
        raise MissingKeyError(
            "x", ("X_AUTH_TOKEN", "X_CT0"), detail=COOKIE_EXPIRED
        ) from exc


def _graphql_json(
    request: HttpRequest,
    *,
    transport: Transport | None,
    timeout: float,
) -> Any:
    try:
        return execute_json(
            request, provider="x", transport=transport, timeout=timeout
        )
    except ProviderHttpError as exc:
        _raise_if_expired(exc)
        raise


def build_home_request(
    *,
    auth_token: str,
    ct0: str,
    origin: str = DEFAULT_ORIGIN,
    path: str = HOME_PATH,
) -> HttpRequest:
    return HttpRequest(
        method="GET",
        url=join_url(origin, path),
        headers=_page_headers(auth_token, ct0),
        body=None,
    )


def build_asset_request(url: str, *, auth_token: str, ct0: str) -> HttpRequest:
    return HttpRequest(
        method="GET",
        url=url,
        headers={
            "Accept": "*/*",
            "Cookie": _cookie_header(auth_token, ct0),
            "User-Agent": BROWSER_UA,
            "Referer": "https://x.com/",
        },
        body=None,
    )


def parse_graphql_ops(js: str) -> dict[str, GraphQLOp]:
    ops: dict[str, GraphQLOp] = {}
    for match in _OP_RE.finditer(js):
        query_id, name, flags_js = match.group(1), match.group(2), match.group(3)
        flags = re.findall(r'"([^"]+)"', flags_js)
        if not flags:
            flags = re.findall(r"'([^']+)'", flags_js)
        features = {flag: DEFAULT_FEATURES.get(flag, True) for flag in flags}
        ops[name] = GraphQLOp(query_id=query_id, features=features)
    return ops


def _features_for(op: GraphQLOp | None) -> dict[str, bool]:
    if op is not None and op.features:
        return op.features
    return dict(DEFAULT_FEATURES)


def _query_id(ops: dict[str, GraphQLOp], name: str) -> str:
    if name in ops and ops[name].query_id:
        return ops[name].query_id
    fallback = FALLBACK_QUERY_IDS.get(name)
    if fallback:
        return fallback
    raise ProviderHttpError("x", 0, f"missing GraphQL query id for {name}")


def _network_bootstrap(
    *,
    auth_token: str,
    ct0: str,
    origin: str,
    transport: Transport | None,
    timeout: float,
) -> XClient:
    try:
        home = _execute_text(
            build_home_request(auth_token=auth_token, ct0=ct0, origin=origin),
            transport=transport,
            timeout=timeout,
        )
    except MissingKeyError:
        home = _execute_text(
            build_home_request(
                auth_token=auth_token,
                ct0=ct0,
                origin=origin,
                path=ROOT_PATH,
            ),
            transport=transport,
            timeout=timeout,
        )
    asset = _asset_origin(origin)
    ondemand = _execute_text(
        build_asset_request(
            _rewrite_asset_url(ondemand_url(extract_ondemand_hash(home), asset), origin),
            auth_token=auth_token,
            ct0=ct0,
        ),
        transport=transport,
        timeout=timeout,
    )
    tx = ClientTransaction.from_documents(home, ondemand)
    ops: dict[str, GraphQLOp] = {}
    main_src = extract_main_script_url(home)
    if main_src:
        if main_src.startswith("/"):
            main_src = join_url(asset, main_src)
        main_js = _execute_text(
            build_asset_request(
                _rewrite_asset_url(main_src, origin),
                auth_token=auth_token,
                ct0=ct0,
            ),
            transport=transport,
            timeout=timeout,
        )
        ops = parse_graphql_ops(main_js)
    return XClient(tx=tx, ops=ops)


def bootstrap(
    *,
    auth_token: str,
    ct0: str,
    origin: str = DEFAULT_ORIGIN,
    transport: Transport | None = None,
    timeout: float = 60.0,
    clock: Callable[[], float] | None = None,
    cache: dict[str, tuple[float, XClient]] | None = None,
    environ: Mapping[str, str] | None = None,
) -> XClient:
    now = (clock or time.time)()
    key = origin.rstrip("/")
    env = os.environ if environ is None else environ
    if cache is not None:
        hit = cache.get(key)
        if hit is not None and now - hit[0] < BOOTSTRAP_TTL_S:
            return hit[1]
        client = _network_bootstrap(
            auth_token=auth_token,
            ct0=ct0,
            origin=origin,
            transport=transport,
            timeout=timeout,
        )
        cache[key] = (now, client)
        return client
    if transport is None:
        disk = _read_disk_bootstrap(key, env, now)
        if disk is not None:
            return disk
    client = _network_bootstrap(
        auth_token=auth_token,
        ct0=ct0,
        origin=origin,
        transport=transport,
        timeout=timeout,
    )
    if transport is None:
        _write_disk_bootstrap(key, env, now, client)
    return client


def _product_name(product: str) -> str:
    key = (product or "latest").strip().lower()
    if key not in PRODUCTS:
        raise ProviderHttpError(
            "x", 0, f"unknown product {product!r}; use latest, top, people, media"
        )
    return PRODUCTS[key]


def build_search_request(
    query: str,
    *,
    auth_token: str,
    ct0: str,
    query_id: str,
    tid: str,
    count: int = 20,
    product: str = "Latest",
    cursor: str | None = None,
    features: dict[str, bool] | None = None,
    origin: str = DEFAULT_ORIGIN,
) -> HttpRequest:
    variables: dict[str, Any] = {
        "rawQuery": query,
        "count": count,
        "querySource": "typed_query",
        "product": product,
        "withGrokTranslatedBio": False,
        "withQuickPromoteEligibilityTweetFields": False,
    }
    if cursor:
        variables["cursor"] = cursor
    url = with_query(
        join_url(origin, f"/i/api/graphql/{query_id}/SearchTimeline"),
        {
            "variables": json.dumps(variables, separators=(",", ":")),
            "features": json.dumps(
                features or DEFAULT_FEATURES, separators=(",", ":")
            ),
        },
    )
    return HttpRequest(
        method="GET",
        url=url,
        headers=_graphql_headers(auth_token, ct0, tid, origin=origin),
        body=None,
    )


def parse_tweet_ref(value: str) -> str:
    raw = (value or "").strip()
    if not raw:
        raise ProviderHttpError("x", 0, "missing tweet id or URL")
    if raw.isdigit():
        return raw
    path = raw
    if "://" in raw:
        path = urlparse(raw).path or raw
    match = _STATUS_RE.search(path)
    if match:
        return match.group(1)
    if path.strip("/").isdigit():
        return path.strip("/")
    raise ProviderHttpError("x", 0, f"invalid tweet id or URL: {value}")


def _user_core(result: dict[str, Any]) -> dict[str, Any]:
    user = ((result.get("core") or {}).get("user_results") or {}).get("result")
    if not isinstance(user, dict):
        return {}
    core = user.get("core") if isinstance(user.get("core"), dict) else {}
    legacy = user.get("legacy") if isinstance(user.get("legacy"), dict) else {}
    return {
        "id": user.get("rest_id"),
        "name": core.get("name") or legacy.get("name"),
        "username": core.get("screen_name") or legacy.get("screen_name"),
    }


def _tweet_text(result: dict[str, Any], legacy: dict[str, Any]) -> str | None:
    note = result.get("note_tweet")
    if isinstance(note, dict):
        nested = (note.get("note_tweet_results") or {}).get("result")
        if isinstance(nested, dict) and isinstance(nested.get("text"), str):
            return nested["text"]
    text = legacy.get("full_text") or legacy.get("text")
    return text if isinstance(text, str) else None


def _expanded_urls(legacy: dict[str, Any]) -> list[dict[str, Any]]:
    entities = legacy.get("entities")
    if not isinstance(entities, dict):
        return []
    raw = entities.get("urls")
    if not isinstance(raw, list):
        return []
    urls: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        tco = item.get("url")
        expanded = item.get("expanded_url") or item.get("unwound_url")
        if not tco and not expanded:
            continue
        urls.append(
            {
                "url": tco,
                "expanded_url": expanded,
                "display_url": item.get("display_url"),
            }
        )
    return urls


def _best_video_url(media: dict[str, Any]) -> str | None:
    info = media.get("video_info")
    if not isinstance(info, dict):
        return None
    variants = info.get("variants")
    if not isinstance(variants, list):
        return None
    best: str | None = None
    best_br = -1
    for variant in variants:
        if not isinstance(variant, dict):
            continue
        href = variant.get("url")
        if not isinstance(href, str) or not href:
            continue
        ctype = str(variant.get("content_type") or "")
        if "mp4" not in ctype and not href.endswith(".mp4"):
            continue
        try:
            bitrate = int(variant.get("bitrate") or 0)
        except (TypeError, ValueError):
            bitrate = 0
        if bitrate >= best_br:
            best_br = bitrate
            best = href
    return best


def _media_items(tweet: dict[str, Any], legacy: dict[str, Any]) -> list[dict[str, Any]]:
    bags: list[Any] = [legacy.get("extended_entities"), legacy.get("entities")]
    if tweet is not legacy:
        bags.extend(
            [
                (tweet.get("legacy") or {}).get("extended_entities")
                if isinstance(tweet.get("legacy"), dict)
                else None,
                tweet.get("extended_entities"),
            ]
        )
    source: list[Any] | None = None
    for bag in bags:
        if isinstance(bag, dict) and isinstance(bag.get("media"), list):
            source = bag["media"]
            break
    if not source:
        return []
    items: list[dict[str, Any]] = []
    for media in source:
        if not isinstance(media, dict):
            continue
        href = media.get("media_url_https") or media.get("media_url")
        kind = media.get("type")
        alt = media.get("ext_alt_text") or media.get("alt_text")
        video = _best_video_url(media)
        if not href and not video:
            continue
        record: dict[str, Any] = {"type": kind, "url": href, "alt": alt}
        if video:
            record["video_url"] = video
        items.append(record)
    return items


def _view_count(tweet: dict[str, Any]) -> int | None:
    views = tweet.get("views")
    if not isinstance(views, dict):
        return None
    count = views.get("count")
    if count is None:
        return None
    try:
        return int(count)
    except (TypeError, ValueError):
        return None


def _in_reply_to(legacy: dict[str, Any]) -> dict[str, Any] | None:
    status_id = legacy.get("in_reply_to_status_id_str")
    username = legacy.get("in_reply_to_screen_name")
    if not status_id and not username:
        return None
    return {"id": status_id, "username": username}


def _retweet_source(tweet: dict[str, Any], legacy: dict[str, Any]) -> Any:
    for bag in (tweet, legacy):
        if not isinstance(bag, dict):
            continue
        wrapped = bag.get("retweeted_status_result")
        if isinstance(wrapped, dict) and "result" in wrapped:
            return wrapped.get("result")
        nested = bag.get("retweeted_status")
        if isinstance(nested, dict):
            return nested
    return None


def _unwrap_tweet(result: Any) -> dict[str, Any] | None:
    if not isinstance(result, dict):
        return None
    typename = result.get("__typename")
    if typename == "TweetWithVisibilityResults":
        return _unwrap_tweet(result.get("tweet"))
    if typename in {"TweetUnavailable", "User", "UserUnavailable"}:
        return None
    if typename == "Tweet":
        return result
    legacy = result.get("legacy")
    if isinstance(legacy, dict) and (legacy.get("full_text") or legacy.get("id_str")):
        return result
    return None


def _tweet_record(result: Any) -> dict[str, Any] | None:
    tweet = _unwrap_tweet(result)
    if tweet is None:
        return None
    legacy = tweet.get("legacy") if isinstance(tweet.get("legacy"), dict) else {}
    rest_id = tweet.get("rest_id") or legacy.get("id_str")
    if not isinstance(rest_id, str) or not rest_id:
        return None
    user = _user_core(tweet)
    username = user.get("username")
    url = f"https://x.com/{username}/status/{rest_id}" if username else (
        f"https://x.com/i/web/status/{rest_id}"
    )
    record: dict[str, Any] = {
        "type": "tweet",
        "id": rest_id,
        "url": url,
        "text": _tweet_text(tweet, legacy),
        "created_at": legacy.get("created_at"),
        "lang": legacy.get("lang"),
        "likes": legacy.get("favorite_count"),
        "reposts": legacy.get("retweet_count"),
        "replies": legacy.get("reply_count"),
        "quotes": legacy.get("quote_count"),
        "bookmarks": legacy.get("bookmark_count"),
        "user": user or None,
    }
    urls = _expanded_urls(legacy)
    if urls:
        record["urls"] = urls
    media = _media_items(tweet, legacy)
    if media:
        record["media"] = media
    views = _view_count(tweet)
    if views is not None:
        record["views"] = views
    reply = _in_reply_to(legacy)
    if reply:
        record["in_reply_to"] = reply
    retweeted = _retweet_source(tweet, legacy)
    if retweeted is not None:
        nested_rt = _tweet_record(retweeted)
        if nested_rt:
            record["retweet"] = nested_rt
    quoted = tweet.get("quoted_status_result")
    if isinstance(quoted, dict):
        nested = _tweet_record(quoted.get("result"))
        if nested:
            record["quoted"] = nested
    return record


def _user_record(result: Any) -> dict[str, Any] | None:
    if not isinstance(result, dict):
        return None
    if result.get("__typename") in {"UserUnavailable"}:
        return None
    core = result.get("core") if isinstance(result.get("core"), dict) else {}
    legacy = result.get("legacy") if isinstance(result.get("legacy"), dict) else {}
    username = core.get("screen_name") or legacy.get("screen_name")
    rest_id = result.get("rest_id") or legacy.get("id_str")
    if not isinstance(username, str) or not username:
        return None
    bio = None
    profile_bio = result.get("profile_bio")
    if isinstance(profile_bio, dict) and isinstance(profile_bio.get("description"), str):
        bio = profile_bio["description"]
    elif isinstance(legacy.get("description"), str):
        bio = legacy["description"]
    counts = result.get("relationship_counts")
    followers = counts.get("followers") if isinstance(counts, dict) else legacy.get(
        "followers_count"
    )
    return {
        "type": "user",
        "id": rest_id,
        "url": f"https://x.com/{username}",
        "name": core.get("name") or legacy.get("name"),
        "username": username,
        "bio": bio,
        "followers": followers,
        "verified": bool(result.get("is_blue_verified") or legacy.get("verified")),
    }


def _public_user(user: Any) -> bool:
    if not isinstance(user, dict) or user.get("__typename", "User") != "User":
        return False
    # GraphQL has returned both legacy.protected and privacy.protected. A
    # missing flag, a non-boolean value or disagreeing versions are not public.
    flags = [
        obj["protected"]
        for obj in (user, user.get("legacy"), user.get("privacy"), user.get("core"))
        if isinstance(obj, dict) and "protected" in obj
    ]
    return bool(flags) and all(flag is False for flag in flags)


def _public_tweet(tweet: Any) -> bool:
    # Do not unwrap visibility gates. The authenticated timeline can include
    # restricted posts even when the author has a public profile.
    if not isinstance(tweet, dict) or tweet.get("__typename", "Tweet") != "Tweet":
        return False
    core, legacy = tweet.get("core"), tweet.get("legacy", {})
    if not isinstance(core, dict) or not isinstance(legacy, dict):
        return False
    users = core.get("user_results")
    if not isinstance(users, dict) or not _public_user(users.get("result")):
        return False
    if any(obj.get("protected", False) is not False for obj in (tweet, legacy)):
        return False
    if any(tweet.get(key) for key in (
        "trusted_friends_info_result", "exclusive_tweet_author_results", "limitedActionResults",
    )):
        return False
    # A retweet can repeat the original in full_text. Reject the entire item
    # rather than stripping the nested object after normalization/projection.
    for kind in ("quoted_status", "retweeted_status"):
        nested = []
        for obj in (tweet, legacy):
            if kind in obj:
                nested.append(obj[kind])
            if kind + "_result" in obj:
                wrapper = obj[kind + "_result"]
                nested.append(wrapper.get("result") if isinstance(wrapper, dict) else None)
        if not nested and (legacy.get(kind + "_id_str") or (
            kind == "quoted_status" and legacy.get("is_quote_status")
        )):
            return False
        if not all(_public_tweet(item) for item in nested):
            return False
    return True


def _walk_entries(
    node: Any, tweets: list[dict[str, Any]], cursors: dict[str, str], public_only: bool = False,
) -> None:
    if isinstance(node, list):
        for item in node:
            _walk_entries(item, tweets, cursors, public_only)
        return
    if not isinstance(node, dict):
        return
    cursor_type = node.get("cursorType")
    if cursor_type and isinstance(node.get("value"), str):
        cursors[str(cursor_type)] = node["value"]
    tweet_results = node.get("tweet_results")
    if isinstance(tweet_results, dict) and "result" in tweet_results:
        tweet = tweet_results["result"]
        record = _tweet_record(tweet) if not public_only or _public_tweet(tweet) else None
        if record and all(item.get("id") != record["id"] for item in tweets):
            tweets.append(record)
    if node.get("itemType") == "TimelineUser":
        users = node.get("user_results")
        user = users.get("result") if isinstance(users, dict) else None
        record = _user_record(user) if not public_only or _public_user(user) else None
        if record and all(item.get("id") != record["id"] for item in tweets):
            tweets.append(record)
    for key, value in node.items():
        if key in {"tweet_results", "user_results"}:
            continue
        if isinstance(value, (dict, list)):
            _walk_entries(value, tweets, cursors, public_only)


def _timeline_root(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return payload
    data = payload.get("data") if isinstance(payload.get("data"), dict) else payload
    search = (
        ((data.get("search_by_raw_query") or {}).get("search_timeline") or {}).get(
            "timeline"
        )
    )
    if search:
        return search
    detail = data.get("threaded_conversation_with_injections_v2")
    if isinstance(detail, dict):
        return detail.get("timeline") or detail
    return data


def parse_timeline(payload: Any, *, public_only: bool = False) -> tuple[list[dict[str, Any]], dict[str, str]]:
    tweets: list[dict[str, Any]] = []
    cursors: dict[str, str] = {}
    _walk_entries(_timeline_root(payload), tweets, cursors, public_only)
    return tweets, cursors


def _project_record(record: Any, fields: list[str]) -> Any:
    if not isinstance(record, dict) or not fields:
        return record
    keep = set(fields)
    out = {key: value for key, value in record.items() if key in keep}
    for nested in ("quoted", "retweet"):
        if nested in out:
            out[nested] = _project_record(out[nested], fields)
    return out


def project_payload(payload: dict[str, Any], fields: list[str] | None) -> dict[str, Any]:
    if not fields:
        return payload
    names = [item.strip() for item in fields if item and item.strip()]
    if not names:
        return payload
    out = dict(payload)
    if isinstance(out.get("results"), list):
        out["results"] = [_project_record(item, names) for item in out["results"]]
    if isinstance(out.get("tweet"), dict):
        out["tweet"] = _project_record(out["tweet"], names)
    if isinstance(out.get("thread"), list):
        out["thread"] = [_project_record(item, names) for item in out["thread"]]
    if isinstance(out.get("replies"), list):
        out["replies"] = [_project_record(item, names) for item in out["replies"]]
    return out


def parse_search_response(payload: Any, *, public_only: bool = False) -> dict[str, Any]:
    tweets, cursors = parse_timeline(payload, public_only=public_only)
    return {
        "provider": "x",
        "operation": "search",
        "results": tweets,
        "cursor": cursors.get("Bottom") or cursors.get("ShowMore"),
        "cursors": cursors or None,
    }


def build_fxtwitter_thread_request(
    tweet_id: str,
    *,
    cursor: str | None = None,
    origin: str = FXTWITTER_ORIGIN,
) -> HttpRequest:
    return HttpRequest(
        method="GET",
        url=with_query(
            join_url(origin, f"/2/conversation/{tweet_id}"),
            {"cursor": cursor},
        ),
        headers={
            "Accept": "application/json",
            "User-Agent": BROWSER_UA,
        },
        body=None,
    )


def _fx_urls(status: dict[str, Any]) -> list[dict[str, Any]]:
    raw = status.get("raw_text")
    if not isinstance(raw, dict):
        return []
    facets = raw.get("facets")
    if not isinstance(facets, list):
        return []
    urls: list[dict[str, Any]] = []
    for facet in facets:
        if not isinstance(facet, dict) or facet.get("type") != "url":
            continue
        original = facet.get("original")
        expanded = facet.get("replacement")
        if not original and not expanded:
            continue
        urls.append(
            {
                "url": original,
                "expanded_url": expanded,
                "display_url": facet.get("display"),
            }
        )
    return urls


def _fx_best_video_url(item: dict[str, Any]) -> str | None:
    formats = item.get("formats")
    best: str | None = None
    best_br = -1
    if isinstance(formats, list):
        for variant in formats:
            if not isinstance(variant, dict):
                continue
            href = variant.get("url")
            if not isinstance(href, str) or not href:
                continue
            container = str(variant.get("container") or "")
            if container and container != "mp4" and not href.endswith(".mp4"):
                continue
            try:
                bitrate = int(variant.get("bitrate") or 0)
            except (TypeError, ValueError):
                bitrate = 0
            if best is None or bitrate >= best_br:
                best = href
                best_br = bitrate
    if best:
        return best
    transcode = item.get("transcode_url")
    if isinstance(transcode, str) and transcode:
        return transcode
    return None


def _fx_media_item(
    item: dict[str, Any], *, external: bool = False
) -> dict[str, Any] | None:
    kind = "video" if external else item.get("type")
    if not isinstance(kind, str) or not kind:
        kind = "unknown"
    alt = item.get("altText") or item.get("alt_text")
    if external:
        url = item.get("thumbnail_url") or item.get("url")
        video = item.get("url")
    else:
        url = item.get("url")
        video = None
        if kind in {"video", "gif"}:
            video = _fx_best_video_url(item)
            if not video:
                raw_url = item.get("url")
                if isinstance(raw_url, str) and raw_url.endswith(".mp4"):
                    video = raw_url
            thumb = item.get("thumbnail_url")
            if isinstance(thumb, str) and thumb:
                url = thumb
    if not url and not video:
        return None
    record: dict[str, Any] = {"type": kind, "url": url, "alt": alt}
    if video:
        record["video_url"] = video
    return record


def _fx_media_items(media: Any) -> list[dict[str, Any]]:
    if not isinstance(media, dict):
        return []
    items: list[dict[str, Any]] = []
    raw_all = media.get("all")
    if isinstance(raw_all, list) and raw_all:
        for raw in raw_all:
            if isinstance(raw, dict):
                record = _fx_media_item(raw)
                if record:
                    items.append(record)
        return items
    for key in ("photos", "videos"):
        raw_list = media.get(key)
        if not isinstance(raw_list, list):
            continue
        for raw in raw_list:
            if isinstance(raw, dict):
                record = _fx_media_item(raw)
                if record:
                    items.append(record)
    external = media.get("external")
    if isinstance(external, dict):
        record = _fx_media_item(external, external=True)
        if record:
            items.append(record)
    return items


def _fx_status_record(status: Any) -> dict[str, Any] | None:
    if not isinstance(status, dict):
        return None
    if status.get("type") not in {None, "status"}:
        return None
    tweet_id = status.get("id")
    if not isinstance(tweet_id, str) or not tweet_id:
        return None
    raw_author = status.get("author")
    author = raw_author if isinstance(raw_author, dict) else {}
    user = None
    if author:
        user = {
            "id": author.get("id"),
            "name": author.get("name"),
            "username": author.get("screen_name"),
        }
    url = status.get("url")
    if not isinstance(url, str) or not url:
        username = user.get("username") if user else None
        url = (
            f"https://x.com/{username}/status/{tweet_id}"
            if username
            else f"https://x.com/i/web/status/{tweet_id}"
        )
    record: dict[str, Any] = {
        "type": "tweet",
        "id": tweet_id,
        "url": url,
        "text": status.get("text"),
        "created_at": status.get("created_at"),
        "lang": status.get("lang"),
        "likes": status.get("likes"),
        "reposts": status.get("reposts"),
        "replies": status.get("replies"),
        "quotes": status.get("quotes"),
        "bookmarks": status.get("bookmarks"),
        "user": user,
    }
    urls = _fx_urls(status)
    if urls:
        record["urls"] = urls
    media = _fx_media_items(status.get("media"))
    if media:
        record["media"] = media
    views = status.get("views")
    if views is not None and not isinstance(views, bool):
        try:
            record["views"] = int(views)
        except (TypeError, ValueError):
            pass
    replying_to = status.get("replying_to")
    if isinstance(replying_to, dict):
        parent_id = replying_to.get("status")
        parent_user = replying_to.get("screen_name")
        if parent_id or parent_user:
            record["in_reply_to"] = {"id": parent_id, "username": parent_user}
    quote = status.get("quote")
    if isinstance(quote, dict):
        nested = _fx_status_record(quote)
        if nested:
            record["quoted"] = nested
    return record


def parse_fxtwitter_thread_response(payload: Any, tweet_id: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ProviderHttpError("x", 0, "unexpected FxTwitter response")
    code = payload.get("code")
    if code is not None:
        try:
            code_int = int(code)
        except (TypeError, ValueError):
            code_int = 0
        if code_int != 200:
            raise ProviderHttpError(
                "x",
                code_int,
                str(payload.get("message") or "FxTwitter request failed"),
            )
    raw_status = payload.get("status")
    focal = _fx_status_record(raw_status)
    if focal is None:
        if isinstance(raw_status, dict) and raw_status.get("type") == "tombstone":
            reason = (
                raw_status.get("message")
                or raw_status.get("reason")
                or "unavailable"
            )
            raise ProviderHttpError("x", 404, f"tweet unavailable: {reason}")
        raise ProviderHttpError("x", 404, f"tweet {tweet_id} not found")
    thread: list[dict[str, Any]] = []
    raw_thread = payload.get("thread")
    if isinstance(raw_thread, list):
        for raw in raw_thread:
            record = _fx_status_record(raw)
            if record and all(item.get("id") != record["id"] for item in thread):
                thread.append(record)
    replies: list[dict[str, Any]] = []
    raw_replies = payload.get("replies")
    if isinstance(raw_replies, list):
        for raw in raw_replies:
            record = _fx_status_record(raw)
            if (
                record
                and record["id"] != tweet_id
                and all(item.get("id") != record["id"] for item in replies)
            ):
                replies.append(record)
    bottom = None
    raw_cursor = payload.get("cursor")
    if isinstance(raw_cursor, dict):
        value = raw_cursor.get("bottom")
        if isinstance(value, str) and value:
            bottom = value
    return {
        "provider": "x",
        "operation": "thread",
        "id": tweet_id,
        "url": focal.get("url") or f"https://x.com/i/web/status/{tweet_id}",
        "tweet": focal,
        "thread": thread,
        "replies": replies,
        "cursor": bottom,
        "cursors": {"Bottom": bottom} if bottom else None,
    }


def search(
    query: str,
    *,
    auth_token: str,
    ct0: str,
    count: int = 20,
    product: str = "latest",
    cursor: str | None = None,
    fields: list[str] | None = None,
    public_only: bool = False,
    origin: str = DEFAULT_ORIGIN,
    transport: Transport | None = None,
    timeout: float = 60.0,
    client: XClient | None = None,
    clock: Callable[[], float] | None = None,
    cache: dict[str, tuple[float, XClient]] | None = None,
    environ: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    needle = (query or "").strip()
    if not needle:
        raise ProviderHttpError("x", 0, "missing search query")
    session = client or bootstrap(
        auth_token=auth_token,
        ct0=ct0,
        origin=origin,
        transport=transport,
        timeout=timeout,
        clock=clock,
        cache=cache,
        environ=environ,
    )
    op_name = "SearchTimeline"
    query_id = _query_id(session.ops, op_name)
    path = f"/i/api/graphql/{query_id}/SearchTimeline"
    tid = session.tx.generate_transaction_id("GET", path)
    request = build_search_request(
        needle,
        auth_token=auth_token,
        ct0=ct0,
        query_id=query_id,
        tid=tid,
        count=count,
        product=_product_name(product),
        cursor=cursor,
        features=_features_for(session.ops.get(op_name)),
        origin=origin,
    )
    payload = _graphql_json(request, transport=transport, timeout=timeout)
    out = parse_search_response(payload, public_only=public_only)
    out["query"] = needle
    out["product"] = _product_name(product)
    return project_payload(out, fields)


def thread(
    target: str,
    *,
    cursor: str | None = None,
    fields: list[str] | None = None,
    origin: str = FXTWITTER_ORIGIN,
    transport: Transport | None = None,
    timeout: float = 60.0,
) -> dict[str, Any]:
    tweet_id = parse_tweet_ref(target)
    request = build_fxtwitter_thread_request(
        tweet_id, cursor=cursor, origin=origin
    )
    payload = execute_json(
        request,
        provider="x",
        transport=transport,
        timeout=timeout,
    )
    return project_payload(
        parse_fxtwitter_thread_response(payload, tweet_id),
        fields,
    )
