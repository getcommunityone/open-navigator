"""Recheck passing ballot-measure locations for measures we haven't seen (#2110).

A location passes when ``validate`` found at least 90% of a scope's past measures on it (``passes_bar``). This module
fetches each passing location again, through the same polite fetcher, and lists the measures it names that are
**upcoming**: a measure label ("Amendment 3", "Question 1", "Measure A") whose nearest written year is this year or
later, and that isn't one of the scope's known past measures. Each one keeps its source link and the passage
it was read from, so "On the ballot" can show it with the evidence.

Nothing is guessed: a label with no year near it, or a past year nearest it, is not listed. A page that
can't be read (403, 429, a robots rule, an error) leaves the scope's earlier list as it was.

Usage::

    python -m ingestion.ballot_locations.watch                  # every passing scope
    python -m ingestion.ballot_locations.watch --scope state:AL
    python -m ingestion.ballot_locations.watch --dry-run        # list the locations, fetch nothing

Reads ``data/cache/ballot_locations/validation/<scope>.json``; writes ``data/cache/ballot_locations/upcoming/<scope>.json``
(``first_seen`` kept from the previous run, ``new`` true for a measure the previous run didn't list).
Docs: ``web_docs/docs/development/ballot-measure-locations.md``.
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.ballot_locations.find import (
    Disallowed,
    Fetch,
    HostBlocked,
    PoliteFetcher,
    _bases_of,
    page_content,
)
from ingestion.ballot_locations.matching import _LABEL_RE, _passage
from ingestion.ballot_locations.validate import VALIDATION_DIR, scope_filename

UPCOMING_DIR = Path("data/cache/ballot_locations/upcoming")
_YEAR_RE = re.compile(r"\b(20\d\d)\b")
#: How far from a label its election year may be written (characters, either side).
YEAR_WINDOW = 160
_TYPE_NAMES = {
    "prop": "proposition",
    "constitutional amendment": "amendment",
    "ballot question": "question",
    "referred question": "question",
}


def nearest_year(text: str, start: int, end: int) -> int | None:
    """The year written closest to the label at ``text[start:end]``, within ``YEAR_WINDOW`` characters, or None."""
    lo, hi = max(0, start - YEAR_WINDOW), min(len(text), end + YEAR_WINDOW)
    best: tuple[int, int] | None = None
    for y in _YEAR_RE.finditer(text, lo, hi):
        dist = start - y.end() if y.end() <= start else y.start() - end
        if best is None or dist < best[0]:
            best = (dist, int(y.group(1)))
    return best[1] if best else None


def measure_key(measure_type: str, label: str, year: int) -> str:
    """A stable key: ``amendment-3-2026``."""
    return f"{measure_type.replace(' ', '_')}-{label.lower()}-{year}"


def _known_keys(results: Iterable[Mapping[str, Any]]) -> set[str]:
    """Keys of the scope's known past measures (the validation cases that had a label)."""
    keys: set[str] = set()
    for r in results:
        label, year = r.get("label"), r.get("year")
        if not label or not year:
            continue
        m = _LABEL_RE.search(str(label))
        if m:
            t = _TYPE_NAMES.get(m.group("type").lower(), m.group("type").lower())
            keys.add(measure_key(t, m.group("label"), int(year)))
    return keys


def upcoming_measures(
    text: str, url: str, this_year: int, known: set[str] | None = None
) -> list[dict[str, Any]]:
    """The upcoming measures a page's text names, one per key, first mention kept.

    The election year is the year written nearest the label (within ``YEAR_WINDOW`` characters either side); the
    measure is upcoming when that year is ``this_year`` or later. A key in ``known`` (a past measure) is left out.
    """
    known = known or set()
    seen: dict[str, dict[str, Any]] = {}
    for m in _LABEL_RE.finditer(text or ""):
        if text[m.end("type") : m.end("type") + 1].isalpha():
            continue  # "measures", "questions": the plural word, not "Measure S"
        year = nearest_year(text, m.start(), m.end())
        if year is None or year < this_year:
            continue
        passage = _passage(text, m.start(), m.end())
        t = _TYPE_NAMES.get(m.group("type").lower(), m.group("type").lower())
        label = m.group("label")
        key = measure_key(t, label, year)
        if key in known or key in seen:
            continue
        seen[key] = {
            "key": key,
            "measure_type": t,
            "label": f"{t.title()} {label.upper() if label.isalpha() else label}",
            "election_year": year,
            "url": url,
            "passage": passage,
        }
    return list(seen.values())


def passing_scopes(validation_dir: Path = VALIDATION_DIR) -> list[dict[str, Any]]:
    """Validation results whose location passed the bar, sorted by scope."""
    out = []
    for path in sorted(validation_dir.glob("*.json")):
        try:
            r = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            logger.warning("{}: unreadable ({})", path, exc)
            continue
        if r.get("passes_bar") and r.get("location"):
            out.append(r)
    return out


def merge_with_previous(
    found: Sequence[Mapping[str, Any]], previous: Mapping[str, Any] | None, now: str
) -> list[dict[str, Any]]:
    """Keep each measure's ``first_seen`` from the previous run; ``new`` marks one it didn't list."""
    before = {m["key"]: m for m in (previous or {}).get("measures", [])}
    merged = []
    for m in found:
        old = before.get(m["key"])
        merged.append(
            {
                **m,
                "first_seen": old["first_seen"] if old else now,
                "last_seen": now,
                "new": old is None,
            }
        )
    return merged


def watch_scope(
    validation: Mapping[str, Any],
    fetch: Fetch,
    today: date,
    previous: Mapping[str, Any] | None = None,
) -> dict[str, Any] | None:
    """One scope's upcoming list, or None when its location couldn't be read (the earlier list stays)."""
    scope, url = str(validation["scope"]), str(validation["location"])
    try:
        page = fetch(url)
    except (HostBlocked, Disallowed) as exc:
        logger.warning("{}: {} not read ({})", scope, url, exc)
        return None
    if page.status != 200:
        logger.warning("{}: {} answered {}", scope, url, page.status)
        return None
    _, text = page_content(page, url)
    found = upcoming_measures(
        text, url, today.year, _known_keys(validation.get("results", []))
    )
    now = datetime.now(UTC).isoformat(timespec="seconds")
    return {
        "scope": scope,
        "location": url,
        "checked_at": now,
        "measures": merge_with_previous(found, previous, now),
    }


def _read_previous(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def main(
    argv: Sequence[str] | None = None,
    fetcher_factory: Callable[[Sequence[str]], Fetch] | None = None,
) -> int:
    ap = argparse.ArgumentParser(
        description="Recheck passing ballot-measure locations for upcoming measures (#2110)"
    )
    ap.add_argument("--scope", help="only this scope (state:AL or county:AL:Jefferson)")
    ap.add_argument("--validation-dir", type=Path, default=VALIDATION_DIR)
    ap.add_argument("--out-dir", type=Path, default=UPCOMING_DIR)
    ap.add_argument(
        "--today",
        type=date.fromisoformat,
        default=None,
        help="YYYY-MM-DD (tests); default today",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="list the passing locations, fetch nothing",
    )
    a = ap.parse_args(argv)
    today = a.today or datetime.now(UTC).date()
    scopes = [
        r
        for r in passing_scopes(a.validation_dir)
        if not a.scope or r["scope"] == a.scope
    ]
    if not scopes:
        logger.info(
            "no passing locations to check{}", f" for {a.scope}" if a.scope else ""
        )
        return 0
    if a.dry_run:
        for r in scopes:
            logger.info("{}: {}", r["scope"], r["location"])
        logger.info("dry run: {} locations, nothing fetched", len(scopes))
        return 0
    urls = [r["location"] for r in scopes]
    fetch = (fetcher_factory or (lambda u: PoliteFetcher(_bases_of(u))))(urls)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    unread = 0
    for r in scopes:
        path = a.out_dir / scope_filename(r["scope"])
        result = watch_scope(r, fetch, today, _read_previous(path))
        if result is None:
            unread += 1
            continue
        path.write_text(json.dumps(result, indent=1), encoding="utf-8")
        new = sum(m["new"] for m in result["measures"])
        logger.success(
            "{}: {} upcoming ({} new) -> {}",
            r["scope"],
            len(result["measures"]),
            new,
            path,
        )
    return 1 if unread else 0


if __name__ == "__main__":
    raise SystemExit(main())
