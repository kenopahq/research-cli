"""Opt-in functional canary. Each requested provider may consume real quota."""

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CLIENT = Path(__file__).resolve().parents[1] / "skills" / "research-api" / "research_cli.py"
CHECKS = {"brave": ("--count", "1"), "exa": ("--num-results", "1"), "telegram": ("--limit", "1")}


def check(provider: str) -> bool:
    env = {k: os.environ[k] for k in ("RESEARCH_API_URL", "RESEARCH_API_AUTH", "RESEARCH_API_TOKEN")
           if k in os.environ}
    try:
        run = subprocess.run([sys.executable, "-I", "-S", CLIENT, provider, "search", "weather",
                              *CHECKS[provider]], env=env, capture_output=True, timeout=160, check=True)
        result = json.loads(run.stdout)
        expected = "tgstat" if provider == "telegram" else provider
        if not (isinstance(result, dict) and result.get("provider") == expected
                and result.get("operation") == "search" and isinstance(result.get("results"), list)
                and result["results"]):
            return False
        # TGStat reports the size of the whole index, even for --limit 1. Its
        # cap is not a failed page when we received the one requested public hit.
        if provider == "telegram" and result.get("truncated") is True:
            total, cap = result.get("total_count"), result.get("cap")
            return (type(total) is int and type(cap) is int and total > cap > 0
                    and len(result["results"]) == 1 and run.stderr.startswith(b"Warning: partial results;"))
        return not run.stderr and not result.get("truncated")
    except (OSError, ValueError, RecursionError, subprocess.SubprocessError):
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("providers", nargs="+", choices=CHECKS)
    providers = list(dict.fromkeys(parser.parse_args().providers))
    with ThreadPoolExecutor(max_workers=3) as pool:
        statuses = dict(zip(providers, pool.map(check, providers)))
    print(json.dumps(statuses))  # never report queries, provider output, identities or child errors
    sys.exit(0 if all(statuses.values()) else 1)
