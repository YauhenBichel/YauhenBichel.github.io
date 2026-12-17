"""Check that every link in data/projects.yml answers with HTTP 200.

    uv run tools/check_links.py

Exits 1 when a link is dead, so CI fails. Some sites refuse automated
requests; list their hosts in SKIP_HOSTS rather than deleting the check.
"""

from __future__ import annotations

import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import load  # noqa: E402

USER_AGENT = "portfolio-link-check/1.0 (+https://github.com/YauhenBichel/YauhenBichel.github.io)"
TIMEOUT = 20
SKIP_HOSTS: set[str] = set()


def collect_urls(data: dict) -> list[str]:
    urls = {link["url"] for p in data["projects"] for link in p["links"]}
    urls.add(f"https://github.com/{data['owner']['github']}")
    if data["owner"].get("huggingface"):
        urls.add(data["owner"]["huggingface"])
    return sorted(urls)


def status_of(url: str) -> int | str:
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.status
        except urllib.error.HTTPError as err:
            # Some hosts reject HEAD; try GET before giving up.
            if method == "HEAD" and err.code in (403, 405, 429, 501):
                continue
            return err.code
        except (urllib.error.URLError, TimeoutError, OSError) as err:
            if method == "HEAD":
                continue
            return f"error: {getattr(err, 'reason', err)}"
    return "error: no answer"


def check(urls: list[str]) -> list[tuple[str, int | str]]:
    todo = [u for u in urls if urlparse(u).hostname not in SKIP_HOSTS]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(zip(todo, pool.map(status_of, todo), strict=True))
    return [(u, s) for u, s in results if s != 200]


def main() -> int:
    urls = collect_urls(load())
    bad = check(urls)
    for url, status in bad:
        print(f"{status}  {url}")
    print(f"checked {len(urls)} links, {len(bad)} not OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
