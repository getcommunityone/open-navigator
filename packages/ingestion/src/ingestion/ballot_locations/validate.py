"""Known-answer validation of ballot-measure candidate pages (#2110).

Reads the candidate pages ``find`` saved for a scope, fetches each one through the polite fetcher, and checks them
against past measures (the known answers). The page that names the most cases is the scope's chosen location. If its
recall is at least the 90% statewide bar (``matching.passes_bar``) the location is reported; below the bar the scope's
location is "not found", never guessed.

Usage::

    python -m ingestion.ballot_locations.validate --scope state:AL --cases-file cases.json
    python -m ingestion.ballot_locations.validate --scope state:AL --from-warehouse --dry-run

``cases.json`` is a list of ``{"title": ..., "year": 2024, "label": "Amendment 1" (optional), "key": ... (optional)}``.
``--from-warehouse`` reads NCSL measures from ``staging.stg_powerbi__ballot_measure`` using ``DATABASE_URL``.
Writes ``data/cache/ballot_locations/validation/<scope>.json``. Docs: ``web_docs/docs/development/ballot-measure-locations.md``.
"""

from __future__ import annotations

import argparse
import json
import os
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.ballot_locations.find import (
    OUT_DIR as CANDIDATES_DIR,
)
from ingestion.ballot_locations.find import (
    Disallowed,
    Fetch,
    HostBlocked,
    PoliteFetcher,
    _bases_of,
    page_content,
)
from ingestion.ballot_locations.matching import (
    STATEWIDE_BAR,
    MeasureCase,
    match_case,
    passes_bar,
    score,
)

VALIDATION_DIR = Path("data/cache/ballot_locations/validation")


def scope_filename(scope: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", scope).strip("_") + ".json"


def load_candidates(
    scope: str, candidates_dir: Path = CANDIDATES_DIR
) -> list[dict[str, Any]]:
    path = candidates_dir / scope_filename(scope)
    if not path.exists():
        raise FileNotFoundError(
            f"no candidates for {scope}: run ingestion.ballot_locations.find first ({path})"
        )
    return sorted(
        json.loads(path.read_text(encoding="utf-8")), key=lambda c: c.get("rank", 0)
    )


def case_from_dict(d: Mapping[str, Any], index: int = 0) -> MeasureCase:
    title = str(d.get("title") or "").strip()
    year = int(str(d["year"]).strip()[:4])
    label = str(d.get("label") or "").strip() or None
    key = str(d.get("key") or f"case-{index}-{year}")
    return MeasureCase(key=key, title=title, year=year, label=label)


def load_cases_file(path: Path) -> list[MeasureCase]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [case_from_dict(d, i) for i, d in enumerate(data)]


def row_to_case(row: Mapping[str, Any]) -> MeasureCase | None:
    """One ``stg_powerbi__ballot_measure`` row -> a case. None when it has no usable year or no title or label.

    NCSL's ``ballot_label`` ("Proposition 319") is the label; ``measure_title`` the title. The state comes from
    ``state_code`` only: the raw ``state`` text is not trusted (the StateName bug, #2105).
    """
    year_raw = str(row.get("election_year") or "").strip()
    if not re.fullmatch(r"(?:19|20)\d{2}", year_raw):
        return None
    title = str(row.get("measure_title") or "").strip()
    label = str(row.get("ballot_label") or "").strip() or None
    if not title and not label:
        return None
    key = f"{row.get('state_code') or 'xx'}-{year_raw}-{row.get('bronze_id') or row.get('measure_id') or label or title[:24]}"
    return MeasureCase(key=str(key), title=title, year=int(year_raw), label=label)


def load_cases_from_warehouse(
    state_code: str, database_url: str | None = None, min_year: int = 2010
) -> list[MeasureCase]:
    """Statewide NCSL cases for one state. Thin: needs the warehouse; the row mapping is ``row_to_case``."""
    import sqlalchemy as sa

    url = database_url or os.environ["DATABASE_URL"]
    engine = sa.create_engine(url)
    sql = sa.text(
        "select bronze_id, measure_id, measure_title, ballot_label, election_year, state_code "
        "from staging.stg_powerbi__ballot_measure "
        "where state_code = :sc and election_year::int >= :y order by election_year, bronze_id"
    )
    with engine.connect() as conn:
        rows = [
            dict(r._mapping)
            for r in conn.execute(sql, {"sc": state_code, "y": min_year})
        ]
    return [c for c in (row_to_case(r) for r in rows) if c]


def fetch_texts(urls: Sequence[str], fetch: Fetch) -> dict[str, str]:
    """Visible text per URL; a page that fails, is blocked or isn't a 200 maps to ''."""
    texts: dict[str, str] = {}
    for url in urls:
        try:
            page = fetch(url)
        except (Disallowed, HostBlocked) as exc:
            logger.warning("{}: {}", url, exc)
            texts[url] = ""
            continue
        # A PDF measure list arrives as extracted text (find.page_content), an HTML page as markup.
        texts[url] = page_content(page, url)[1] if page.status == 200 else ""
    return texts


def validate_scope(
    scope: str,
    cases: Sequence[MeasureCase],
    candidates: Sequence[Mapping[str, Any]],
    fetch: Fetch,
    bar: float = STATEWIDE_BAR,
) -> dict[str, Any]:
    urls = [c["url"] for c in candidates]
    texts = fetch_texts(urls, fetch)
    pages = list(texts.items())
    chosen = ""
    best = -1
    for url in urls:  # ranked order; the first best page wins ties
        n = sum(match_case(c, texts[url], url).matched for c in cases)
        if n > best:
            best, chosen = n, url
    s, matches = score(cases, pages, chosen) if urls else score(cases, [], "")
    ok = passes_bar(s, bar)
    return {
        "scope": scope,
        "validated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "bar": bar,
        "passes_bar": ok,
        "location": chosen if ok else None,
        "status": "found" if ok else "not found",
        "best_page": chosen or None,
        "cases": s.cases,
        "matched": s.matched,
        "recall": round(s.recall, 4),
        "pages": s.pages,
        "pages_listing_any": s.pages_listing_any,
        "precision": round(s.precision, 4),
        "results": [
            {
                "key": m.key,
                "title": c.title,
                "label": c.label,
                "year": c.year,
                "matched": m.matched,
                "url": m.url if m.matched else None,
                "how": m.how,
                "passage": m.passage,
            }
            for c, m in zip(cases, matches, strict=False)
        ],
        "pages_checked": [
            {
                "url": u,
                "fetched": bool(texts[u]),
                "cases_matched": sum(match_case(c, texts[u], u).matched for c in cases),
            }
            for u in urls
        ],
    }


def write_validation(result: Mapping[str, Any], out_dir: Path = VALIDATION_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / scope_filename(str(result["scope"]))
    path.write_text(json.dumps(result, indent=1), encoding="utf-8")
    return path


def main(
    argv: Sequence[str] | None = None,
    fetcher_factory: Callable[[Sequence[str]], Fetch] | None = None,
) -> int:
    ap = argparse.ArgumentParser(
        description="Known-answer check of ballot-measure candidate pages (#2110)"
    )
    ap.add_argument("--scope", required=True, help="state:AL or county:AL:Jefferson")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--cases-file", type=Path, help="JSON list of cases")
    src.add_argument(
        "--from-warehouse",
        action="store_true",
        help="NCSL cases from Postgres (DATABASE_URL)",
    )
    ap.add_argument("--min-year", type=int, default=2010)
    ap.add_argument("--candidates-dir", type=Path, default=CANDIDATES_DIR)
    ap.add_argument("--out-dir", type=Path, default=VALIDATION_DIR)
    ap.add_argument(
        "--dry-run", action="store_true", help="list cases and pages, fetch nothing"
    )
    a = ap.parse_args(argv)
    if not re.fullmatch(r"(?:state:[A-Z]{2}|county:[A-Z]{2}:.+)", a.scope):
        ap.error("--scope must be state:XX or county:XX:<name>")
    if a.from_warehouse:
        cases = load_cases_from_warehouse(a.scope.split(":")[1], min_year=a.min_year)
    else:
        cases = load_cases_file(a.cases_file)
    candidates = load_candidates(a.scope, a.candidates_dir)
    if a.dry_run:
        for c in cases:
            logger.info("case {}: {} | {} | {}", c.key, c.year, c.label, c.title)
        for c in candidates:
            logger.info("page #{}: {}", c.get("rank"), c["url"])
        logger.info(
            "dry run: {} cases, {} pages, nothing fetched", len(cases), len(candidates)
        )
        return 0
    urls = [c["url"] for c in candidates]
    fetch = (fetcher_factory or (lambda u: PoliteFetcher(_bases_of(u))))(urls)
    result = validate_scope(a.scope, cases, candidates, fetch)
    path = write_validation(result, a.out_dir)
    logger.success(
        "{}: {} (recall {:.0%} of {} cases, precision {:.0%}) -> {}",
        a.scope,
        result["status"],
        result["recall"],
        result["cases"],
        result["precision"],
        path,
    )
    return 0 if result["passes_bar"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
