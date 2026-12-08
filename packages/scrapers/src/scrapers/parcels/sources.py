"""
Which states publish a whole-state parcel layer, and which are county by county (#2612).

The list lives in ``seeds/state_parcel_sources.csv``: one row per state plus DC.
``statewide_status`` is ``yes`` (every county public), ``partial`` (some counties),
``no`` (no public statewide layer) or ``unknown`` (no current source says).
Status comes from the NSGIC 2025 Geospatial Maturity Assessment as summarised by
MMCG Analytics; URLs come from the same summary or a 2023 community list (the
``status_source_url`` column says which). Licence columns start as ``unknown``:
fill them in from each source's own terms before publishing anything.

Usage:
    python -m scrapers.parcels.sources                  # all states
    python -m scrapers.parcels.sources --county-only    # states without a full statewide layer
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

SEED_PATH = Path(__file__).resolve().parent / "seeds" / "state_parcel_sources.csv"
STATUSES = ("yes", "partial", "no", "unknown")
REPUBLISH_VALUES = ("yes", "no", "unknown")


def load_state_sources(path: Path = SEED_PATH) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for row in rows:
        if row["statewide_status"] not in STATUSES:
            raise ValueError(
                f"{row['state_code']}: bad statewide_status {row['statewide_status']!r}"
            )
        if row["republish_allowed"] not in REPUBLISH_VALUES:
            raise ValueError(
                f"{row['state_code']}: bad republish_allowed {row['republish_allowed']!r}"
            )
    return rows


def county_by_county_states(
    rows: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    """States where we must go county by county: anything not ``yes``."""
    rows = rows if rows is not None else load_state_sources()
    return [r for r in rows if r["statewide_status"] != "yes"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="List statewide parcel sources by state."
    )
    parser.add_argument(
        "--county-only",
        action="store_true",
        help="Only states without a full statewide layer",
    )
    args = parser.parse_args(argv)
    rows = county_by_county_states() if args.county_only else load_state_sources()
    for r in rows:
        print(f"{r['state_code']}\t{r['statewide_status']:<8}\t{r['access_note']}")
    print(f"\n{len(rows)} states")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
