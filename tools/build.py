"""Build index.html from data/projects.yml.

Run from the repository root:

    uv run tools/build.py            # writes index.html
    uv run tools/build.py --out _site  # writes _site/index.html plus assets
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import jsonschema
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "projects.yml"
SCHEMA = ROOT / "data" / "schema.json"
TEMPLATES = ROOT / "templates"

LINK_LABELS = {
    "demo": "Demo",
    "benchmarks": "Benchmarks",
    "docs": "Docs",
    "model": "Model",
    "dataset": "Dataset",
    "package": "Package",
    "code": "Code",
}
LINK_ORDER = list(LINK_LABELS)


class DataError(ValueError):
    """The YAML file breaks a rule the schema cannot express."""


def load(path: Path = DATA) -> dict:
    """Read the YAML, check it against the schema and the extra rules, return it."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    jsonschema.validate(data, schema)
    check_rules(data)
    return data


def check_rules(data: dict) -> None:
    theme_ids = [t["id"] for t in data["themes"]]
    if len(set(theme_ids)) != len(theme_ids):
        raise DataError("duplicate theme id")
    names = [p["name"].lower() for p in data["projects"]]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise DataError(f"duplicate project names: {', '.join(dupes)}")
    for p in data["projects"]:
        if p["theme"] not in theme_ids:
            raise DataError(f"{p['name']}: unknown theme {p['theme']!r}")
        urls = [link["url"] for link in p["links"]]
        if len(set(urls)) != len(urls):
            raise DataError(f"{p['name']}: the same link is listed twice")


def prepare(data: dict) -> dict:
    """Turn the raw data into what the template needs."""
    projects = []
    for p in data["projects"]:
        links = sorted(p["links"], key=lambda link: LINK_ORDER.index(link["kind"]))
        projects.append(
            {
                **p,
                "featured": bool(p.get("featured")),
                "facts": p.get("facts", []),
                "links": [
                    {**link, "label": link.get("label") or LINK_LABELS[link["kind"]]}
                    for link in links
                ],
                "slug": p["name"].lower(),
            }
        )
    themes = []
    for t in data["themes"]:
        members = [p for p in projects if p["theme"] == t["id"]]
        if members:
            themes.append({**t, "projects": members})
    tags = sorted({tag for p in projects for tag in p["tags"]})
    return {
        "owner": data["owner"],
        "featured": [p for p in projects if p["featured"]],
        "themes": themes,
        "tags": tags,
        "count": len(projects),
    }


def render(data: dict) -> str:
    env = Environment(
        loader=FileSystemLoader(TEMPLATES),
        autoescape=select_autoescape(["html", "j2"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    return env.get_template("index.html.j2").render(**prepare(data))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="folder for a full site (index.html plus assets); default: write index.html here",
    )
    args = parser.parse_args(argv)
    try:
        data = load()
    except (jsonschema.ValidationError, DataError) as err:
        print(f"projects.yml is not valid: {getattr(err, 'message', err)}", file=sys.stderr)
        return 1
    html = render(data)
    if args.out is None:
        (ROOT / "index.html").write_text(html, encoding="utf-8")
        print(f"wrote index.html ({len(data['projects'])} projects)")
        return 0
    out = args.out if args.out.is_absolute() else ROOT / args.out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "index.html").write_text(html, encoding="utf-8")
    shutil.copytree(ROOT / "assets", out / "assets")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    print(
        f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}/ "
        f"({len(data['projects'])} projects)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
