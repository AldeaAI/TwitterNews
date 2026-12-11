"""
Renew the Instagram access token for another 60 days and save it in the repository secret.

Instagram Login tokens last 60 days and can be renewed once they are at least 24 hours old
(GET graph.instagram.com/refresh_access_token). The weekly workflow refresh_instagram_token.yml
runs this; GitHub's own workflow token cannot write secrets, so the gh CLI uses
INSTAGRAM_TOKEN_UPDATER, a fine-grained token limited to this repository with "Secrets: read and
write". The token itself is never printed.
"""
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import requests

URL = "https://graph.instagram.com/refresh_access_token"


def main() -> int:
    token = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
    if not token:
        print("INSTAGRAM_ACCESS_TOKEN not set")
        return 1
    resp = requests.get(URL, params={"grant_type": "ig_refresh_token", "access_token": token}, timeout=30)
    if not resp.ok:
        print(f"[instagram] renewal failed: {resp.status_code} {resp.text}")
        return 1
    data = resp.json()
    new = data["access_token"]
    print(f"::add-mask::{new}")
    until = datetime.now(timezone.utc) + timedelta(seconds=int(data.get("expires_in", 0)))
    result = subprocess.run(["gh", "secret", "set", "INSTAGRAM_ACCESS_TOKEN", "--repo", os.environ["GITHUB_REPOSITORY"]],
                            input=new, text=True, capture_output=True)
    if result.returncode != 0:
        print(f"[instagram] token renewed but NOT saved: {result.stderr.strip()}")
        return 1
    print(f"[instagram] token renewed and saved; valid until {until:%Y-%m-%d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
