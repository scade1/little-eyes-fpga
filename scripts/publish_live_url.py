#!/usr/bin/env python3
"""Publish the current tunnel URL to docs/live.json and push it to GitHub."""

import datetime
import json
import pathlib
import subprocess
import sys

repo = pathlib.Path(__file__).resolve().parent.parent
live = repo / "docs" / "live.json"


def main():
    if len(sys.argv) != 2:
        raise SystemExit("usage: publish_live_url.py https://xxxx.trycloudflare.com")
    url = sys.argv[1].strip().rstrip("/")
    if not url.startswith("https://"):
        raise SystemExit("URL must start with https://")
    data = {
        "live_url": url,
        "updated": datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(timespec="seconds"),
        "status": "live",
    }
    live.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "docs/live.json"], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-m", "docs: update live tunnel URL"], check=False)
    subprocess.run(["git", "-C", str(repo), "push"], check=True)
    print("published:", url)


if __name__ == "__main__":
    main()
