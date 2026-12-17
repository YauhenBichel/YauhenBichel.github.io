"""Report what data/projects.yml is missing. It never edits the file.

    uv run tools/refresh.py              # repositories plus dead links
    uv run tools/refresh.py --no-links   # repositories only

Needs the GitHub CLI (`gh`) signed in. It lists the owner's public
repositories that are not forks and not archived, then prints:

  * repositories that are not in projects.yml (add them by hand, or decide
    to leave them out and add them to IGNORED below);
  * projects in projects.yml that are no longer public repositories;
  * links in projects.yml that do not answer with HTTP 200.

Descriptions are always written by a person; this script only reports.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import load  # noqa: E402
from check_links import check, collect_urls  # noqa: E402

# Public repositories left off the site on purpose (see the README).
IGNORED = {
    "eugenebichel.github.io",
    "yauhenbichel",
    "test-project-booking-api",
    "checkup-support",
    "homebrew-tap",
}


def public_repos(owner: str) -> list[str]:
    cmd = [
        "gh",
        "repo",
        "list",
        owner,
        "--visibility",
        "public",
        "--source",
        "--no-archived",
        "--limit",
        "500",
        "--json",
        "name",
    ]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120).stdout
    return sorted(r["name"] for r in json.loads(out))


def compare(repos: list[str], listed: list[str]) -> tuple[list[str], list[str]]:
    """Return (missing from the YAML, in the YAML but not a public repo)."""
    have = {n.lower() for n in listed}
    public = {r.lower() for r in repos}
    missing = [r for r in repos if r.lower() not in have and r.lower() not in IGNORED]
    gone = [n for n in listed if n.lower() not in public]
    return missing, gone


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Report gaps in data/projects.yml")
    parser.add_argument("--no-links", action="store_true", help="skip the link check")
    args = parser.parse_args(argv)

    data = load()
    listed = [p["name"] for p in data["projects"]]
    try:
        repos = public_repos(data["owner"]["github"])
    except (OSError, subprocess.SubprocessError) as err:
        print(f"could not list repositories with gh: {err}", file=sys.stderr)
        return 2

    missing, gone = compare(repos, listed)
    print(f"{len(repos)} public source repositories, {len(listed)} projects on the site")
    print("\nNot on the site yet:" if missing else "\nEvery repository is on the site or ignored.")
    for name in missing:
        print(f"  - {name}")
    if gone:
        print("\nOn the site but not a public repository any more:")
        for name in gone:
            print(f"  - {name}")

    bad = []
    if not args.no_links:
        bad = check(collect_urls(data))
        print("\nDead links:" if bad else "\nAll links answer 200.")
        for url, status in bad:
            print(f"  {status}  {url}")
    return 1 if (missing or gone or bad) else 0


if __name__ == "__main__":
    sys.exit(main())
