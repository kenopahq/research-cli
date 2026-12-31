"""Start the private backend with a caller registry or explicit network-only access."""

import argparse
import signal
from pathlib import Path

from .config import load_callers, load_providers
from .server import Server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    listener = parser.add_mutually_exclusive_group()
    listener.add_argument("--bind", default="127.0.0.1", help="private interface (default: loopback)")
    listener.add_argument("--tailscale-socket", type=Path, help="private Unix socket for a trusted identity proxy")
    parser.add_argument("--port", type=int, default=8080)
    access = parser.add_mutually_exclusive_group(required=True)
    access.add_argument("--config", type=Path, help="mounted JSON caller registry")
    access.add_argument("--tailnet", action="store_true", help="trusted private network only; publish on host "
                        "loopback; optional service-level provider settings via --providers")
    parser.add_argument("--providers", type=Path, help="mounted JSON provider settings (requires --tailnet)")
    args = parser.parse_args()
    if args.tailnet and args.tailscale_socket is not None:
        parser.error("--tailscale-socket requires --config, not --tailnet")
    if args.providers is not None and not args.tailnet:
        parser.error("--providers requires --tailnet")
    callers = None
    if args.config is not None:
        try:
            callers = load_callers(args.config, trusted_ingress=args.tailscale_socket is not None)
        except (OSError, ValueError, RecursionError):
            parser.error("cannot load caller registry; check file permissions, uniqueness and JSON schema")
    providers = None
    if args.providers is not None:
        try:
            providers = load_providers(args.providers)
        except (OSError, ValueError, RecursionError):
            parser.error("cannot load provider settings; check file permissions, uniqueness and JSON schema")
    options = {"tailnet": args.tailnet}
    if providers is not None:
        options["providers"] = providers
    with Server(args.tailscale_socket or (args.bind, args.port), callers, **options) as server:
        signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
