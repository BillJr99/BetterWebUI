#!/usr/bin/env python3
"""Print a fresh sign-in URL for a running BetterWebUI server (contract K).

The browser cannot get in without a session cookie, and no public route hands
out a one-time code. This script asks the running server for a new code with a
POST that carries the service key, which is the only credential, and prints the
URL to open.

  python3 scripts/new_session_url.py                 # http://127.0.0.1:8765
  python3 scripts/new_session_url.py --base-url URL

The code is one use and five minutes old at most. It travels in the URL
fragment (``#code=``), so it stays out of server logs and Referer headers.
"""
from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from services.service_key import KEY_HEADER, ServiceKeyError, load_service_key  # noqa: E402


def new_code(base_url: str) -> str:
    """Ask the running server for a fresh one-time code.

    POST, not GET: minting a code changes server state, and a GET would leave
    the request line (and so the fact that a code was requested) in an access
    log. The key rides in the header, which is the only credential.
    """
    request = urllib.request.Request(
        base_url.rstrip("/") + "/api/session/code",
        data=b"{}",
        method="POST",
        headers={KEY_HEADER: load_service_key(), "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        import json

        return str(json.loads(response.read().decode("utf-8"))["code"])


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base-url", default="http://127.0.0.1:8765", help="the running server's base URL")
    args = parser.parse_args(argv)

    try:
        code = new_code(args.base_url)
    except ServiceKeyError as exc:
        print(f"no service key to authenticate with: {exc}", file=sys.stderr)
        return 2
    except (urllib.error.URLError, OSError) as exc:
        print(f"could not reach {args.base_url}: {exc}", file=sys.stderr)
        return 1
    print(f"{args.base_url.rstrip('/')}/#code={code}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
