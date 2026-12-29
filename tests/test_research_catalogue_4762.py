"""#4762: the research catalogue seeds hold only works we use, each use pointing at a real public route."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEEDS = ROOT / "dbt_project" / "seeds"


def _rows(name: str) -> list[dict[str, str]]:
    with (SEEDS / f"{name}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _routes() -> set[str]:
    data = json.loads((ROOT / "web_app" / "src" / "data" / "seo" / "routes.json").read_text(encoding="utf-8"))
    return {r["path"] for r in data["routes"] if r.get("sitemap")}


def test_every_work_has_a_use() -> None:
    used = {u["research_work_id"] for u in _rows("research_work_use_seed")}
    missing = [w["research_work_id"] for w in _rows("research_work_seed") if w["research_work_id"] not in used]
    assert missing == [], f"works with no use would be listed for nothing: {missing}"


def test_every_used_on_path_is_a_public_route() -> None:
    routes = _routes()
    bad = [u["used_on_path"] for u in _rows("research_work_use_seed") if u["used_on_path"] and u["used_on_path"] not in routes]
    assert bad == [], f"used_on_path not in routes.json with sitemap: true: {bad}"


def test_every_work_has_an_author_and_every_author_a_work() -> None:
    links = _rows("research_work_author_seed")
    works = {w["research_work_id"] for w in _rows("research_work_seed")}
    authors = {a["research_author_id"] for a in _rows("research_author_seed")}
    assert {link["research_work_id"] for link in links} == works
    assert {link["research_author_id"] for link in links} == authors


def test_dois_and_orcids_are_well_formed() -> None:
    for w in _rows("research_work_seed"):
        if w["doi"]:
            assert re.fullmatch(r"10\.\d{4,9}/\S+", w["doi"]), w["doi"]
            assert w["url"].startswith("https://"), w["url"]
    for a in _rows("research_author_seed"):
        if a["orcid"]:
            assert re.fullmatch(r"\d{4}-\d{4}-\d{4}-\d{3}[\dX]", a["orcid"]), a["orcid"]


def test_research_page_is_a_sitemap_route() -> None:
    assert "/research" in _routes()
