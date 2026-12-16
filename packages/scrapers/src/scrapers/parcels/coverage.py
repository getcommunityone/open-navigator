"""
The parcel publish coverage table (#2854): which states and counties we may publish, and what is published.

``seeds/parcel_publish_status.csv`` has one row per (``state_code``, ``county_fips``); a blank ``county_fips`` is the
statewide layer. Its statewide rows are generated from ``seeds/state_parcel_sources.csv`` (source, licence and
republish status). The columns a person fills in later (``arcgis_item_id``, ``published_at``, ``blocked_reason``) and
any county rows added by hand are kept when the file is regenerated.

``--doc`` writes the same rows as a Markdown table into ``parcel-boundaries-and-tiles.md`` between the
``{/* parcel-coverage:start */}`` and ``{/* parcel-coverage:end */}`` markers. ``--check`` fails when either file is
out of date (the test suite runs it), so the published table always matches the seed.

Nothing here fetches anything or publishes anything.

Usage:
    python -m scrapers.parcels.coverage --write --doc
    python -m scrapers.parcels.coverage --check
"""

from __future__ import annotations

import argparse
import csv
import io
import re
from collections import Counter
from pathlib import Path

from loguru import logger

SEEDS = Path(__file__).resolve().parent / "seeds"
STATE_SOURCES = SEEDS / "state_parcel_sources.csv"
PUBLISH_STATUS = SEEDS / "parcel_publish_status.csv"
DOC = (
    Path(__file__).resolve().parents[5] / "web_docs" / "docs" / "development" / "parcel-boundaries-and-tiles.md"
)

COLUMNS = (
    "state_code",
    "state",
    "county_fips",
    "source_url",
    "license_url",
    "republish_allowed",
    "arcgis_item_id",
    "published_at",
    "blocked_reason",
)
# Filled in by a person (or the publish step); never overwritten by a regenerate.
KEPT_COLUMNS = ("arcgis_item_id", "published_at", "blocked_reason")
REPUBLISH_VALUES = ("yes", "no", "unknown")

DOC_START = "{/* parcel-coverage:start */}"
DOC_END = "{/* parcel-coverage:end */}"

NO_STATEWIDE = "no statewide layer; county by county"
NOT_ALLOWED = "the source's licence does not allow republishing"
NOT_CHECKED = "licence not checked yet"


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(fh)]


def _republish(value: str) -> str:
    v = (value or "").strip().lower()
    return v if v in REPUBLISH_VALUES else "unknown"


def default_blocked_reason(statewide_status: str, republish_allowed: str, statewide_url: str) -> str:
    """Why a statewide layer isn't published, from its source row; "" when nothing blocks it."""
    if (statewide_status or "").strip().lower() == "no" or not (statewide_url or "").strip():
        return NO_STATEWIDE
    if republish_allowed == "no":
        return NOT_ALLOWED
    if republish_allowed == "unknown":
        return NOT_CHECKED
    return ""


def build_rows(
    state_rows: list[dict[str, str]], existing: list[dict[str, str]] | None = None
) -> list[dict[str, str]]:
    """Statewide rows from the state source list, merged with what the existing seed already records.

    A kept column that a person filled in wins over the default, except that a ``blocked_reason`` this module
    generated is refreshed when the source row changes. County rows in ``existing`` are carried over as they are.
    """
    previous = {(r.get("state_code", ""), r.get("county_fips", "")): r for r in (existing or [])}
    generated_reasons = {NO_STATEWIDE, NOT_ALLOWED, NOT_CHECKED}
    out: list[dict[str, str]] = []
    for src in state_rows:
        code = src.get("state_code", "").upper()
        if not code:
            continue
        republish = _republish(src.get("republish_allowed", ""))
        row = {
            "state_code": code,
            "state": src.get("state", ""),
            "county_fips": "",
            "source_url": src.get("statewide_url", ""),
            "license_url": src.get("license_url", ""),
            "republish_allowed": republish,
            "arcgis_item_id": "",
            "published_at": "",
            "blocked_reason": default_blocked_reason(
                src.get("statewide_status", ""), republish, src.get("statewide_url", "")
            ),
        }
        prev = previous.get((code, ""))
        if prev:
            for col in KEPT_COLUMNS:
                value = prev.get(col, "")
                if col == "blocked_reason" and value in generated_reasons:
                    continue
                if value:
                    row[col] = value
        if row["arcgis_item_id"]:
            row["blocked_reason"] = ""
        out.append(row)
    statewide = {r["state_code"] for r in out}
    for key, prev in previous.items():
        if key[1] and key[0] in statewide:
            out.append({col: prev.get(col, "") for col in COLUMNS})
    out.sort(key=lambda r: (r["state_code"], r["county_fips"]))
    return out


def to_csv(rows: list[dict[str, str]]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({col: row.get(col, "") for col in COLUMNS})
    return buf.getvalue()


def _link(url: str, text: str) -> str:
    return f"[{text}]({url})" if url else "—"


def to_markdown(rows: list[dict[str, str]]) -> str:
    """The coverage table for the parcel doc, with a one-line count above it."""
    published = sum(1 for r in rows if r.get("arcgis_item_id"))
    counts = Counter(r.get("republish_allowed", "unknown") for r in rows)
    summary = (
        f"{len(rows)} rows: {published} published on ArcGIS Online; republishing allowed {counts.get('yes', 0)}, "
        f"not allowed {counts.get('no', 0)}, not checked {counts.get('unknown', 0)}. Generated from "
        "`seeds/parcel_publish_status.csv` by `python -m scrapers.parcels.coverage --write --doc`."
    )
    lines = [
        summary,
        "",
        "| State | County | Source | Licence | Republish | Published | Blocked because |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        published_cell = r.get("published_at") or ("yes" if r.get("arcgis_item_id") else "no")
        lines.append(
            "| {state} ({code}) | {county} | {source} | {licence} | {rep} | {pub} | {why} |".format(
                state=r.get("state", ""),
                code=r.get("state_code", ""),
                county=r.get("county_fips") or "statewide",
                source=_link(r.get("source_url", ""), "layer"),
                licence=_link(r.get("license_url", ""), "terms"),
                rep=r.get("republish_allowed", "unknown"),
                pub=published_cell,
                why=(r.get("blocked_reason") or "—").replace("|", "/"),
            )
        )
    return "\n".join(lines) + "\n"


def splice_doc(doc_text: str, table_md: str) -> str:
    """Replace the text between the coverage markers with ``table_md``."""
    pattern = re.compile(re.escape(DOC_START) + r".*?" + re.escape(DOC_END), re.DOTALL)
    if not pattern.search(doc_text):
        raise ValueError(f"the doc has no {DOC_START} … {DOC_END} markers")
    return pattern.sub(lambda _m: f"{DOC_START}\n\n{table_md}\n{DOC_END}", doc_text, count=1)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="Regenerate parcel_publish_status.csv")
    parser.add_argument("--doc", action="store_true", help="Write the coverage table into the parcel doc")
    parser.add_argument("--check", action="store_true", help="Fail if the seed or the doc table is out of date")
    args = parser.parse_args(argv)

    rows = build_rows(_read_csv(STATE_SOURCES), _read_csv(PUBLISH_STATUS))
    seed_text = to_csv(rows)
    table = to_markdown(rows)
    if args.check:
        stale: list[str] = []
        current_seed = PUBLISH_STATUS.read_text(encoding="utf-8") if PUBLISH_STATUS.is_file() else ""
        if current_seed != seed_text:
            stale.append(str(PUBLISH_STATUS.name))
        if DOC.is_file():
            doc_text = DOC.read_text(encoding="utf-8")
            if splice_doc(doc_text, table) != doc_text:
                stale.append(DOC.name)
        if stale:
            logger.error("Out of date: {}. Run python -m scrapers.parcels.coverage --write --doc", ", ".join(stale))
            return 1
        logger.success("Parcel coverage table is current ({} rows)", len(rows))
        return 0
    if args.write:
        PUBLISH_STATUS.write_text(seed_text, encoding="utf-8")
        logger.success("Wrote {} rows to {}", len(rows), PUBLISH_STATUS)
    if args.doc:
        DOC.write_text(splice_doc(DOC.read_text(encoding="utf-8"), table), encoding="utf-8")
        logger.success("Wrote the coverage table into {}", DOC)
    if not (args.write or args.doc):
        print(table)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
