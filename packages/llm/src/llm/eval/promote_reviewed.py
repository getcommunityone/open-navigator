"""Promote human-reviewed meeting corrections into golden eval cases (#5606, #446, #5465).

Closes the production feedback loop: whenever a person reviews a recording or transcript and adds a
corrected summary row to ``dbt_project/seeds/reviewed_meeting_summary.csv``, this module builds (or
verifies) a matching golden meeting file under ``packages/llm/src/llm/eval/golden/<video_id>.json``.

Only real meetings already verified by a person in ``reviewed_meeting_summary.csv`` are promoted.
Every generated golden file records ``checked_by``, ``checked_on``, ``source_url``, verbatim quotes
from the reviewed evidence, decision match rules, and contradiction checks so future prompt or model
changes cannot re-introduce the fixed error.

Usage::

    python -m llm.eval.promote_reviewed --write   # create missing golden files from reviewed_meeting_summary.csv
    python -m llm.eval.promote_reviewed --check   # fail (exit 1) if any reviewed row lacks a golden file
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from loguru import logger

from llm.eval.score_golden import GOLDEN_DIR

REPO_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_SEED_CSV = REPO_ROOT / "dbt_project" / "seeds" / "reviewed_meeting_summary.csv"

_QUOTED_SPAN_RE = re.compile(r'"([^"]{12,400})"')
_OFFICIAL_RE = re.compile(
    r"\b(?:Mayor|Council(?:wo)?man|Councilmember|Commissioner|Supervisor|Alderman|Trustee|Chair(?:man|woman)?)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b"
)
_ORD_RE = re.compile(r"\bordinance\s+(\d+)\b", re.IGNORECASE)
_VETO_OVERRIDE_WORD_RE = re.compile(r"\b(?:override|overrode)\b", re.IGNORECASE)
_VETO_SUSTAINED_RE = re.compile(
    r"\b(?:veto\s+(?:stayed|stood|was\s+upheld|was\s+sustained)|override\s+(?:of\s+the\s+)?(?:mayor'?s\s+)?veto\s+(?:failed|did\s+not\s+pass|was\s+rejected)|failed\s+to\s+override\s+(?:the\s+)?(?:mayor'?s\s+)?veto)\b",
    re.IGNORECASE,
)
_TIF_WORD_RE = re.compile(r"\btif\b", re.IGNORECASE)
_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "were", "was", "have", "has", "had",
        "are", "not", "but", "into", "over", "also", "several", "related", "council", "city",
        "county", "board", "voted", "vote", "approved", "adopted", "denied", "entered", "received",
        "updates", "routine", "items", "motion", "carries", "mayor", "against", "amid",
    }
)


@dataclass(frozen=True)
class ReviewedRow:
    video_id: str
    wrong_summary_md5: str
    corrected_summary: str
    evidence: str
    issue: str
    reviewed_on: str


def load_reviewed_rows(seed_csv: Path = DEFAULT_SEED_CSV) -> list[ReviewedRow]:
    """Read human-reviewed meeting corrections from ``reviewed_meeting_summary.csv``."""
    rows: list[ReviewedRow] = []
    with Path(seed_csv).open(newline="", encoding="utf-8") as fh:
        for raw in csv.DictReader(fh):
            video_id = (raw.get("video_id") or "").strip()
            if not video_id:
                continue
            rows.append(
                ReviewedRow(
                    video_id=video_id,
                    wrong_summary_md5=(raw.get("wrong_summary_md5") or "").strip(),
                    corrected_summary=(raw.get("corrected_summary") or "").strip(),
                    evidence=(raw.get("evidence") or "").strip(),
                    issue=(raw.get("issue") or "").strip(),
                    reviewed_on=(raw.get("reviewed_on") or "").strip(),
                )
            )
    return rows


def extract_verbatim_quotes(evidence: str) -> list[str]:
    """Extract verbatim double-quoted transcript spans recorded in a review's ``evidence``."""
    seen: set[str] = set()
    quotes: list[str] = []
    for match in _QUOTED_SPAN_RE.finditer(evidence or ""):
        q = " ".join(match.group(1).split()).strip()
        if q and q.casefold() not in seen:
            seen.add(q.casefold())
            quotes.append(q)
    return quotes


def extract_official_speakers(text: str) -> list[str]:
    """Extract officials explicitly titled in reviewed text/evidence (never guessing private residents)."""
    seen: set[str] = set()
    speakers: list[str] = []
    for match in _OFFICIAL_RE.finditer(text or ""):
        name = match.group(0).strip()
        key = name.casefold()
        if key not in seen:
            seen.add(key)
            speakers.append(name)
    return speakers


def _infer_meeting_type(text: str) -> str:
    low = (text or "").lower()
    if "school board" in low or "board of education" in low:
        return "school board"
    if "county commission" in low or "board of supervisors" in low or "county board" in low:
        return "county commission"
    if "planning" in low and ("commission" in low or "zoning" in low):
        return "planning and zoning"
    if "council" in low or "mayor" in low or "alderman" in low:
        return "city council"
    return "public meeting"


def _extract_decisions_and_checks(row: ReviewedRow) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build deterministic decision-recall checks and factual contradiction guards from a reviewed row."""
    summary = row.corrected_summary
    low = summary.lower()
    decisions: list[dict[str, Any]] = []
    checks: list[dict[str, Any]] = []

    # Veto override / sustained veto regression guard (#5465)
    if "veto" in low and _VETO_OVERRIDE_WORD_RE.search(summary):
        ord_m = _ORD_RE.search(summary)
        match_words = ["veto"]
        if ord_m:
            match_words.append(ord_m.group(1))
        decisions.append({"key": "veto-override", "match": match_words})
        if _VETO_SUSTAINED_RE.search(summary):
            checks.append(
                {
                    "id": "veto-sustained",
                    "description": "Summary must reflect that the veto stayed / override failed",
                    "must_match_any": [r"\bveto\b[^,.;]{0,40}\b(?:stayed|stood|upheld|sustained)\b", r"\boverride\b[^,.;]{0,40}\bfailed\b"],
                    "must_not_match": [
                        r"\b(?:voted|council)\b[^,.;]{0,40}\bto override\b(?!.*\bfailed\b)",
                        r"\boverrode\s+(?:the\s+)?(?:mayor'?s\s+)?veto\b",
                    ],
                }
            )
        else:
            checks.append(
                {
                    "id": "veto-overridden",
                    "description": "Summary must reflect that the council overrode the mayor's veto",
                    "must_match_any": [r"\boverride\b[^,.;]{0,40}\bveto\b", r"\boverrode\b[^,.;]{0,40}\bveto\b"],
                    "must_not_match": [
                        r"\bveto\b[^,.;]{0,40}\b(?:stayed|stood|upheld|sustained)\b",
                        r"\boverride\b[^,.;]{0,40}\b(?:failed|did not pass|rejected)\b",
                    ],
                }
            )

    # Conditional use permit denial / approval regression guard (#5465)
    if "conditional use permit" in low:
        if "denied" in low or "rejected" in low:
            decisions.append({"key": "conditional-use-permit-denied", "match": ["conditional use permit", "denied"]})
            checks.append(
                {
                    "id": "cup-denied",
                    "description": "Summary must report the conditional use permit was denied, not approved",
                    "must_match_any": [r"\bdenied\b[^,.;]{0,40}\bconditional use permit\b", r"\bconditional use permit\b[^,.;]{0,40}\bdenied\b"],
                    "must_not_match": [r"\bapproved\b[^,.;]{0,40}\bconditional use permit\b", r"\bconditional use permit\b[^,.;]{0,40}\b(?:was\s+)?approved\b"],
                }
            )
        elif "approved" in low:
            decisions.append({"key": "conditional-use-permit-approved", "match": ["conditional use permit", "approved"]})
            checks.append(
                {
                    "id": "cup-approved",
                    "description": "Summary must report the conditional use permit was approved",
                    "must_match_any": [r"\bapproved\b[^,.;]{0,40}\bconditional use permit\b", r"\bconditional use permit\b[^,.;]{0,40}\bapproved\b"],
                    "must_not_match": [r"\bdenied\b[^,.;]{0,40}\bconditional use permit\b", r"\bconditional use permit\b[^,.;]{0,40}\b(?:was\s+)?denied\b"],
                }
            )

    # Additional concrete decisions mentioned in the reviewed summary (whole-word guarded)
    has_tif = bool(_TIF_WORD_RE.search(summary))
    has_redev = bool(re.search(r"\bredevelopment\b", low))
    if has_tif or has_redev:
        match_words = (["TIF"] if has_tif else []) + (["redevelopment"] if has_redev else [])
        decisions.append({"key": "tif-redevelopment", "match": match_words})
    if re.search(r"\bliquor\b", low):
        decisions.append({"key": "liquor-licenses", "match": ["liquor"]})
    if "outdoor vending" in low:
        decisions.append({"key": "outdoor-vending", "match": ["outdoor vending"]})

    # Fallback: derive one stable whole-word key from the first clause if none of the specific patterns matched
    if not decisions:
        tokens = [
            w for w in re.findall(r"[A-Za-z0-9]{4,}", summary.split(".")[0]) if w.lower() not in _STOPWORDS
        ]
        if tokens:
            decisions.append({"key": "reviewed-decision", "match": tokens[:3]})

    return decisions, checks


def build_golden_record(row: ReviewedRow) -> dict[str, Any]:
    """Convert one human-reviewed ``reviewed_meeting_summary.csv`` row into a golden meeting JSON dict."""
    decisions, contradiction_checks = _extract_decisions_and_checks(row)
    quotes = extract_verbatim_quotes(row.evidence)
    combined_text = f"{row.corrected_summary} {row.evidence}"
    speakers = extract_official_speakers(combined_text)
    issue_suffix = f" (issue #{row.issue})" if row.issue else ""
    return {
        "meeting_id": row.video_id,
        "source_url": f"https://www.youtube.com/watch?v={row.video_id}",
        "meeting_type": _infer_meeting_type(combined_text),
        "checked_by": f"human review via reviewed_meeting_summary.csv{issue_suffix}",
        "checked_on": row.reviewed_on,
        "decisions": decisions,
        "quotes": quotes,
        "amounts": [],
        "speakers": speakers,
        "corrected_summary": row.corrected_summary,
        "contradiction_checks": contradiction_checks,
        "regression_source": {
            "seed": "dbt_project/seeds/reviewed_meeting_summary.csv",
            "video_id": row.video_id,
            "wrong_summary_md5": row.wrong_summary_md5,
            "issue": row.issue,
            "reviewed_on": row.reviewed_on,
            "evidence": row.evidence,
        },
    }


@dataclass
class CoverageReport:
    total_reviewed: int
    promoted: int
    missing: list[str]
    stale: list[str]
    passed: bool


def check_coverage(
    seed_csv: Path = DEFAULT_SEED_CSV,
    golden_dir: Path = GOLDEN_DIR,
) -> CoverageReport:
    """Verify every human-reviewed row in ``seed_csv`` has a valid golden regression file in ``golden_dir``."""
    rows = load_reviewed_rows(seed_csv)
    missing: list[str] = []
    stale: list[str] = []
    promoted = 0

    for row in rows:
        path = Path(golden_dir) / f"{row.video_id}.json"
        if not path.is_file():
            missing.append(row.video_id)
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            stale.append(f"{row.video_id}: invalid JSON")
            continue

        reg = doc.get("regression_source") or {}
        has_provenance = bool(doc.get("checked_by") and doc.get("checked_on") and doc.get("source_url"))
        md5_matches = reg.get("wrong_summary_md5") == row.wrong_summary_md5
        summary_matches = (doc.get("corrected_summary") or "").strip() == row.corrected_summary
        if not has_provenance:
            stale.append(f"{row.video_id}: missing checked_by/checked_on/source_url")
        elif not md5_matches:
            stale.append(f"{row.video_id}: regression_source.wrong_summary_md5 mismatch")
        elif not summary_matches:
            stale.append(f"{row.video_id}: corrected_summary drift vs reviewed_meeting_summary.csv")
        else:
            promoted += 1

    return CoverageReport(
        total_reviewed=len(rows),
        promoted=promoted,
        missing=missing,
        stale=stale,
        passed=not missing and not stale,
    )


def promote_reviewed(
    seed_csv: Path = DEFAULT_SEED_CSV,
    golden_dir: Path = GOLDEN_DIR,
    *,
    overwrite: bool = False,
) -> list[Path]:
    """Write golden meeting files for reviewed corrections that do not yet exist in ``golden_dir``."""
    rows = load_reviewed_rows(seed_csv)
    out_dir = Path(golden_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    for row in rows:
        target = out_dir / f"{row.video_id}.json"
        if target.exists() and not overwrite:
            continue
        record = build_golden_record(row)
        target.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(target)
        logger.info("Promoted reviewed meeting {} to {}", row.video_id, target)
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Promote human-reviewed meeting corrections into golden eval files.")
    parser.add_argument("--seed", type=Path, default=DEFAULT_SEED_CSV, help="Path to reviewed_meeting_summary.csv")
    parser.add_argument("--golden", type=Path, default=GOLDEN_DIR, help="Target golden meetings directory")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Write missing golden files from reviewed rows")
    mode.add_argument("--check", action="store_true", help="Check that every reviewed row has a golden file")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing golden files when used with --write")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args(argv)

    if args.write:
        written = promote_reviewed(args.seed, args.golden, overwrite=args.overwrite)
        report = check_coverage(args.seed, args.golden)
        payload = {"written": [str(p) for p in written], "coverage": asdict(report)}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print(f"Promoted {len(written)} golden file(s); coverage {report.promoted}/{report.total_reviewed}.")
        return 0 if report.passed else 1

    report = check_coverage(args.seed, args.golden)
    if not report.passed:
        logger.warning(
            "Reviewed-summary golden coverage failed: missing={}, stale={}",
            report.missing,
            report.stale,
        )
    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        status = "PASS" if report.passed else "FAIL"
        print(f"Reviewed-summary golden coverage: {report.promoted}/{report.total_reviewed} ({status})")
        if report.missing:
            print("  Missing golden files:", ", ".join(report.missing))
        if report.stale:
            print("  Stale golden files:", "; ".join(report.stale))
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
