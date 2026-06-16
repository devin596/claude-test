#!/usr/bin/env python3
"""Follow Up Boss connection test.

Confirms that your API key can authenticate against the Follow Up Boss REST API.

Usage:
    export FUB_API_KEY="your_api_key_here"   # macOS/Linux
    set FUB_API_KEY=your_api_key_here        # Windows (cmd)
    $env:FUB_API_KEY="your_api_key_here"     # Windows (PowerShell)

    python fub_connection_test.py

The key is read from the FUB_API_KEY environment variable so it is never
hardcoded or committed. Authentication uses HTTP Basic Auth with the API key
as the username and an empty password (per the Follow Up Boss API docs).
"""

import base64
import json
import os
import sys
import urllib.error
import urllib.request

API_BASE = "https://api.followupboss.com/v1"


def get_api_key() -> str:
    key = os.environ.get("FUB_API_KEY")
    if not key:
        sys.exit(
            "ERROR: FUB_API_KEY is not set.\n"
            "Set it first, e.g.:  export FUB_API_KEY='your_key_here'"
        )
    return key


def auth_header(api_key: str) -> str:
    # Basic auth: username = API key, password = empty.
    token = base64.b64encode(f"{api_key}:".encode()).decode()
    return f"Basic {token}"


def request(path: str, api_key: str) -> dict:
    url = f"{API_BASE}{path}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": auth_header(api_key),
            "Accept": "application/json",
            "User-Agent": "fub-connection-test/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode())


def main() -> int:
    api_key = get_api_key()
    print("Testing connection to Follow Up Boss ...")

    try:
        # /people with a tiny limit is a reliable, low-cost authenticated call.
        data = request("/people?limit=1", api_key)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            print("FAILED: 401 Unauthorized — the API key was rejected.")
            print("        Double-check the key (and that it hasn't been rotated).")
        else:
            print(f"FAILED: HTTP {e.code} — {e.reason}")
            print(e.read().decode(errors="replace"))
        return 1
    except urllib.error.URLError as e:
        print(f"FAILED: could not reach {API_BASE} — {e.reason}")
        print("        This environment's network policy may block outbound calls.")
        return 1

    total = data.get("_metadata", {}).get("total")
    print("SUCCESS: authenticated to Follow Up Boss.")
    if total is not None:
        print(f"         Account currently has {total} people in this view.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
