"""Tell search engines that the site changed, through IndexNow.

    uv run tools/indexnow.py

IndexNow (https://www.indexnow.org) is shared by Bing, Yandex, Seznam, Naver
and others; Bing's index also feeds ChatGPT search and Copilot. No account is
needed: the site serves the key file written by `tools/build.py --out`, and
this script sends the page URLs with that key. The Pages workflow runs it after
each deploy. Google does not take IndexNow; submit the sitemap in Search
Console for Google.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import INDEXNOW_KEY, load  # noqa: E402

ENDPOINT = "https://api.indexnow.org/indexnow"
TIMEOUT = 30


def payload(site_url: str) -> dict:
    return {
        "host": urlparse(site_url).hostname,
        "key": INDEXNOW_KEY,
        "keyLocation": f"{site_url}{INDEXNOW_KEY}.txt",
        "urlList": [site_url, f"{site_url}llms.txt"],
    }


def main() -> int:
    body = json.dumps(payload(load()["owner"]["site_url"])).encode()
    req = urllib.request.Request(
        ENDPOINT,
        data=body,
        method="POST",
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            print(f"IndexNow answered {resp.status}")
            return 0
    except urllib.error.HTTPError as err:
        # 200 and 202 (accepted, key still being checked) arrive above; 4xx are errors.
        print(f"IndexNow answered {err.code}: {err.read(300).decode(errors='replace')}")
        return 1
    except (urllib.error.URLError, TimeoutError, OSError) as err:
        print(f"could not reach IndexNow: {err}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
