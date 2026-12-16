"""Shared helpers for organization extraction from bills and ballot measures (#1090).

No LLM call happens here. The paid extraction is injected by the source modules and only
runs behind ``--apply --yes-paid`` (AGENTS.md, "GPU and paid compute").
"""

from __future__ import annotations

import argparse
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import datetime, timezone

from loguru import logger

_SUFFIXES = {"inc", "llc", "corp", "co", "ltd", "company", "corporation"}
_PUNCT = re.compile(r"[^\w\s]")
_WS = re.compile(r"\s+")

# Rough English heuristic: ~4 characters per token.
CHARS_PER_TOKEN = 4


def normalize_org_name(name: str | None) -> str:
    """Casefold, strip punctuation, drop trailing legal suffixes, collapse whitespace.

    Mirrors ``OrganizationMatcher.normalize_org_name`` (llm.enrichment.entity_resolution)
    but also drops stacked suffixes ("Foo Co., Inc.") and keeps the name if it is only a suffix.
    """
    if not name:
        return ""
    text = _WS.sub(" ", _PUNCT.sub(" ", name.casefold())).strip()
    words = text.split(" ") if text else []
    while len(words) > 1 and words[-1] in _SUFFIXES:
        words.pop()
    return " ".join(words)


@dataclass(frozen=True)
class Candidate:
    """What an extractor returns for one organization mention."""

    org_name: str
    span_text: str
    org_type: str | None = None


@dataclass(frozen=True)
class OrgRow:
    """One row per (source record, organization); the bronze contract columns."""

    source_id: str
    org_name: str
    org_name_normalized: str
    org_type: str | None
    span_text: str
    state_code: str | None
    extracted_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    model_name: str | None = None


Extractor = Callable[[str], list[Candidate]]


def _squash(s: str) -> str:
    return _WS.sub(" ", s).strip()


def verify_spans(text: str, rows: Iterable[Candidate | OrgRow]) -> list:
    """Keep rows whose span appears verbatim in ``text`` and whose org name appears in the span.

    Whitespace runs are compared collapsed (source text may wrap lines); case must match.
    Dropped rows are counted in the log.
    """
    haystack = _squash(text)
    kept, dropped = [], 0
    for row in rows:
        span = _squash(row.span_text or "")
        name = _squash(row.org_name or "")
        if span and name and span in haystack and name.casefold() in span.casefold():
            kept.append(row)
        else:
            dropped += 1
    if dropped:
        logger.warning(
            "verify_spans dropped {} of {} rows (span not verbatim)",
            dropped,
            dropped + len(kept),
        )
    return kept


def build_rows(
    source_id: str,
    text: str,
    state_code: str | None,
    extractor: Extractor,
    model_name: str | None = None,
) -> list[OrgRow]:
    """Run the injected extractor, verify spans, dedupe on normalized name."""
    verified = verify_spans(text, extractor(text))
    seen: dict[str, OrgRow] = {}
    for c in verified:
        norm = normalize_org_name(c.org_name)
        if not norm or norm in seen:
            continue
        seen[norm] = OrgRow(
            source_id=source_id,
            org_name=c.org_name.strip(),
            org_name_normalized=norm,
            org_type=c.org_type,
            span_text=c.span_text.strip(),
            state_code=state_code,
            model_name=model_name,
        )
    return list(seen.values())


def create_table_sql(table: str, key_col: str) -> str:
    """CREATE TABLE IF NOT EXISTS with the composite PK (source key, org_name_normalized)."""
    return (
        f"CREATE TABLE IF NOT EXISTS bronze.{table} (\n"
        f"    {key_col} text NOT NULL,\n"
        "    org_name text NOT NULL,\n"
        "    org_name_normalized text NOT NULL,\n"
        "    org_type text,\n"
        "    span_text text NOT NULL,\n"
        "    state_code text,\n"
        "    extracted_at timestamptz NOT NULL,\n"
        "    model_name text,\n"
        f"    PRIMARY KEY ({key_col}, org_name_normalized)\n"
        ")"
    )


def upsert_sql(table: str, key_col: str) -> str:
    """Idempotent upsert: rerunning replaces the row for the same (source key, normalized name)."""
    return (
        f"INSERT INTO bronze.{table} "
        f"({key_col}, org_name, org_name_normalized, org_type, span_text, state_code, extracted_at, model_name)\n"
        f"VALUES (:{key_col}, :org_name, :org_name_normalized, :org_type, :span_text, :state_code, "
        ":extracted_at, :model_name)\n"
        f"ON CONFLICT ({key_col}, org_name_normalized) DO UPDATE SET\n"
        "    org_name = EXCLUDED.org_name,\n"
        "    org_type = EXCLUDED.org_type,\n"
        "    span_text = EXCLUDED.span_text,\n"
        "    state_code = EXCLUDED.state_code,\n"
        "    extracted_at = EXCLUDED.extracted_at,\n"
        "    model_name = EXCLUDED.model_name"
    )


def row_params(row: OrgRow, key_col: str) -> dict:
    return {
        key_col: row.source_id,
        "org_name": row.org_name,
        "org_name_normalized": row.org_name_normalized,
        "org_type": row.org_type,
        "span_text": row.span_text,
        "state_code": row.state_code,
        "extracted_at": row.extracted_at,
        "model_name": row.model_name,
    }


def estimate_tokens(texts: Iterable[str]) -> int:
    return sum(max(1, len(t) // CHARS_PER_TOKEN) for t in texts)


def add_cli_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--state", help="2-letter state code (default: all in-scope states)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="count in-scope records only (default)"
    )
    parser.add_argument(
        "--apply", action="store_true", help="run the extraction and write bronze"
    )
    parser.add_argument(
        "--yes-paid",
        action="store_true",
        help="owner's explicit yes to paid LLM compute",
    )


def check_paid_gate(args: argparse.Namespace) -> bool:
    """True only when --apply and --yes-paid are both given. Otherwise the run is a dry run."""
    if args.apply and not args.yes_paid:
        raise SystemExit(
            "--apply calls a paid LLM: it also needs --yes-paid (the owner's explicit yes)."
        )
    if args.yes_paid and not args.apply:
        raise SystemExit("--yes-paid has no effect without --apply.")
    if args.apply and args.dry_run:
        raise SystemExit("--apply and --dry-run are mutually exclusive.")
    return bool(args.apply and args.yes_paid)


def default_llm_extractor(_text: str) -> list[Candidate]:
    """Placeholder for the packages/llm structured-output wiring (held for the owner's paid run)."""
    raise NotImplementedError(
        "LLM wiring is not enabled in this slice; inject an extractor. The paid run awaits the owner (#1090)."
    )
