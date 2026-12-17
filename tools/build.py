"""Build index.html from data/projects.yml.

Run from the repository root:

    uv run tools/build.py            # writes index.html
    uv run tools/build.py --out _site  # writes _site/index.html plus assets

The full site also gets the files search engines and AI crawlers look for:
robots.txt, sitemap.xml, llms.txt (a plain Markdown list of every project)
and the IndexNow key file.
"""

from __future__ import annotations

import argparse
import datetime as dt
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


# Crawlers named in robots.txt. They are allowed anyway ("*"), but naming them
# makes the choice explicit for search engines and AI assistants.
CRAWLERS = [
    "Googlebot",
    "Bingbot",
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "ClaudeBot",
    "Claude-SearchBot",
    "Claude-User",
    "PerplexityBot",
    "Google-Extended",
    "Applebot-Extended",
    "CCBot",
]


# IndexNow (https://www.indexnow.org) key. It is public on purpose: the site
# serves it as <key>.txt to prove that pings from tools/indexnow.py are ours.
INDEXNOW_KEY = "0e18ecccbc43d87195eec15484162de4"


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
        "jsonld": structured_data(data["owner"], themes),
        "featured": [p for p in projects if p["featured"]],
        "themes": themes,
        "tags": tags,
        "count": len(projects),
    }


def profile_urls(owner: dict) -> list[str]:
    urls = [f"https://github.com/{owner['github']}"]
    if owner.get("huggingface"):
        urls.append(owner["huggingface"])
    return urls


def code_url(project: dict) -> str:
    return next(link["url"] for link in project["links"] if link["kind"] == "code")


def structured_data(owner: dict, themes: list[dict]) -> str:
    """schema.org JSON-LD: who the page is about and every project on it."""
    site = owner["site_url"]
    person = {
        "@type": "Person",
        "@id": f"{site}#person",
        "name": owner["name"],
        "url": site,
        "sameAs": profile_urls(owner),
        "knowsAbout": [t["title"] for t in themes],
    }
    items = []
    for theme in themes:
        for p in theme["projects"]:
            item = {
                "@type": "SoftwareSourceCode",
                "name": p["name"],
                "description": " ".join(p["summary"].split()),
                "codeRepository": code_url(p),
                "url": f"{site}#{p['slug']}",
                "keywords": p["tags"],
                "genre": theme["title"],
                "author": {"@id": f"{site}#person"},
            }
            items.append({"@type": "ListItem", "position": len(items) + 1, "item": item})
    doc = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "ProfilePage",
                "@id": site,
                "url": site,
                "name": f"{owner['name']}: projects",
                "mainEntity": {"@id": f"{site}#person"},
            },
            person,
            {
                "@type": "ItemList",
                "name": f"Public projects by {owner['name']}",
                "numberOfItems": len(items),
                "itemListElement": items,
            },
        ],
    }
    # "<" is escaped so the JSON can never close the <script> element early.
    return json.dumps(doc, ensure_ascii=False, indent=1).replace("<", "\\u003c")


def llms_txt(data: dict) -> str:
    """The llms.txt file (https://llmstxt.org): the whole page as Markdown."""
    info = prepare(data)
    owner = info["owner"]
    lines = [
        f"# {owner['name']}: projects",
        "",
        f"> Public projects by {owner['name']}, grouped by theme. Each entry says what the "
        "project is, why it helps, measured results where they exist, and links.",
        "",
        " ".join(owner["intro"].split()),
        "",
        f"- Site: {owner['site_url']}",
        *[f"- Profile: {url}" for url in profile_urls(owner)],
        "",
    ]
    for theme in info["themes"]:
        lines += [f"## {theme['title']}", "", " ".join(theme["blurb"].split()), ""]
        for p in theme["projects"]:
            lines.append(f"### {p['name']}")
            lines.append("")
            lines.append(" ".join(p["summary"].split()))
            lines.append(f"Why it helps: {' '.join(p['why'].split())}")
            for fact in p["facts"]:
                lines.append(f"- {fact}")
            lines.append(f"Tags: {', '.join(p['tags'])}")
            lines.append(
                "Links: " + ", ".join(f"[{lk['label']}]({lk['url']})" for lk in p["links"])
            )
            lines.append("")
    return "\n".join(lines)


def robots_txt(site_url: str) -> str:
    lines = [f"User-agent: {name}\nAllow: /\n" for name in CRAWLERS]
    lines.append("User-agent: *\nAllow: /\n")
    lines.append(f"Sitemap: {site_url}sitemap.xml\n")
    return "\n".join(lines)


def sitemap_xml(site_url: str, today: dt.date) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"  <url><loc>{site_url}</loc><lastmod>{today.isoformat()}</lastmod></url>\n"
        f"  <url><loc>{site_url}llms.txt</loc><lastmod>{today.isoformat()}</lastmod></url>\n"
        "</urlset>\n"
    )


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
    site_url = data["owner"]["site_url"]
    (out / "llms.txt").write_text(llms_txt(data), encoding="utf-8")
    (out / "robots.txt").write_text(robots_txt(site_url), encoding="utf-8")
    (out / "sitemap.xml").write_text(sitemap_xml(site_url, dt.date.today()), encoding="utf-8")
    (out / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    print(
        f"wrote {out.relative_to(ROOT) if out.is_relative_to(ROOT) else out}/ "
        f"({len(data['projects'])} projects)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
