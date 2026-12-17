from __future__ import annotations

import copy
import html
import json
import re
import sys
from pathlib import Path

import jsonschema
import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import build  # noqa: E402
import indexnow  # noqa: E402
import refresh  # noqa: E402

HYPE = re.compile(
    r"\b(blazing|revolutionary|game[- ]chang\w*|cutting[- ]edge|world[- ]class)\b", re.I
)


@pytest.fixture(scope="module")
def raw() -> dict:
    return yaml.safe_load((ROOT / "data" / "projects.yml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def page(raw) -> str:
    return build.render(raw)


def test_yaml_matches_schema(raw):
    schema = json.loads((ROOT / "data" / "schema.json").read_text(encoding="utf-8"))
    jsonschema.validate(raw, schema)


def test_load_accepts_the_real_file():
    assert build.load()["projects"]


def test_every_project_has_summary_and_why(raw):
    for p in raw["projects"]:
        assert p["summary"].strip(), p["name"]
        assert p["why"].strip(), p["name"]


def test_no_duplicate_names(raw):
    names = [p["name"].lower() for p in raw["projects"]]
    assert len(names) == len(set(names))


def test_duplicate_name_is_rejected(raw):
    bad = copy.deepcopy(raw)
    bad["projects"].append(copy.deepcopy(bad["projects"][0]))
    with pytest.raises(build.DataError, match="duplicate"):
        build.check_rules(bad)


def test_unknown_theme_is_rejected(raw):
    bad = copy.deepcopy(raw)
    bad["projects"][0]["theme"] = "nope"
    with pytest.raises(build.DataError, match="unknown theme"):
        build.check_rules(bad)


def test_missing_summary_fails_schema(raw):
    bad = copy.deepcopy(raw)
    del bad["projects"][0]["summary"]
    schema = json.loads((ROOT / "data" / "schema.json").read_text(encoding="utf-8"))
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(bad, schema)


def test_featured_count_and_theme_count(raw):
    featured = [p for p in raw["projects"] if p.get("featured")]
    assert 4 <= len(featured) <= 6
    main_themes = [t for t in raw["themes"] if t["id"] != "other"]
    assert len(main_themes) <= 7


def test_every_project_has_a_code_link(raw):
    for p in raw["projects"]:
        assert any(link["kind"] == "code" for link in p["links"]), p["name"]


def test_build_contains_every_project(raw, page):
    text = html.unescape(page)
    for p in raw["projects"]:
        assert f'class="card-title">{p["name"]}<' in text, p["name"]
        assert " ".join(p["summary"].split()) in text, p["name"]


def test_build_contains_every_link(raw, page):
    for p in raw["projects"]:
        for link in p["links"]:
            assert f'href="{html.escape(link["url"])}"' in page, link["url"]


def test_page_basics(page):
    assert '<html lang="en">' in page
    assert 'class="skip-link" href="#main"' in page
    assert 'id="main"' in page
    assert "<img" not in page or all("alt=" in tag for tag in re.findall(r"<img[^>]*>", page))
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids)), "duplicate id attributes"


def test_no_hype_words(raw):
    for p in raw["projects"]:
        for field in ("summary", "why"):
            assert not HYPE.search(p[field]), (p["name"], field)


def test_no_personal_data_in_page(page):
    for pattern in (
        r"/Users/",
        r"/home/",
        r"@gmail",
        r"\b192\.168\.",
        r"\b10\.\d+\.\d+\.\d+",
        r"\b100\.\d+\.\d+\.\d+",
    ):
        assert not re.search(pattern, page), pattern


def test_committed_index_is_up_to_date(page):
    committed = (ROOT / "index.html").read_text(encoding="utf-8")
    assert committed == page, "index.html is stale: run `uv run tools/build.py`"


def test_refresh_compare_reports_missing_and_gone():
    missing, gone = refresh.compare(["alpha", "Beta", "homebrew-tap"], ["beta", "old-project"])
    assert missing == ["alpha"]
    assert gone == ["old-project"]


def test_build_to_folder(tmp_path):
    assert build.main(["--out", str(tmp_path / "site")]) == 0
    assert (tmp_path / "site" / "index.html").is_file()
    assert (tmp_path / "site" / "assets" / "style.css").is_file()


def test_structured_data_lists_every_project(raw, page):
    block = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)
    assert block, "JSON-LD missing"
    doc = json.loads(block.group(1))
    graph = {node["@type"]: node for node in doc["@graph"]}
    assert graph["Person"]["name"] == raw["owner"]["name"]
    names = [i["item"]["name"] for i in graph["ItemList"]["itemListElement"]]
    assert sorted(names) == sorted(p["name"] for p in raw["projects"])
    for item in graph["ItemList"]["itemListElement"]:
        assert item["item"]["codeRepository"].startswith("https://")


def test_head_has_search_and_social_tags(raw, page):
    site = raw["owner"]["site_url"]
    assert f'<link rel="canonical" href="{site}">' in page
    assert f'<meta property="og:image" content="{site}assets/og.jpg">' in page
    assert 'name="twitter:card" content="summary_large_image"' in page
    assert (ROOT / "assets" / "og.jpg").is_file()


def test_llms_txt_has_every_project_and_link(raw):
    text = build.llms_txt(raw)
    assert text.startswith(f"# {raw['owner']['name']}")
    for p in raw["projects"]:
        assert f"### {p['name']}" in text
        for link in p["links"]:
            assert f"({link['url']})" in text


def test_crawler_files(tmp_path, raw):
    build.main(["--out", str(tmp_path / "site")])
    site = tmp_path / "site"
    robots = (site / "robots.txt").read_text()
    assert f"Sitemap: {raw['owner']['site_url']}sitemap.xml" in robots
    assert "Disallow" not in robots
    for bot in ("GPTBot", "ClaudeBot", "PerplexityBot", "Googlebot"):
        assert f"User-agent: {bot}" in robots
    assert raw["owner"]["site_url"] in (site / "sitemap.xml").read_text()
    assert (site / "llms.txt").read_text() == build.llms_txt(raw)


def test_no_personal_data_in_llms_txt(raw):
    text = build.llms_txt(raw)
    for pattern in (r"/Users/", r"/home/", r"@gmail", r"\b192\.168\."):
        assert not re.search(pattern, text), pattern


def test_indexnow_key_file_and_payload(tmp_path, raw):
    build.main(["--out", str(tmp_path / "site")])
    key = build.INDEXNOW_KEY
    assert (tmp_path / "site" / f"{key}.txt").read_text() == key
    body = indexnow.payload(raw["owner"]["site_url"])
    assert body["host"] == "yauhenbichel.github.io"
    assert body["keyLocation"] == f"{raw['owner']['site_url']}{key}.txt"
    assert raw["owner"]["site_url"] in body["urlList"]
