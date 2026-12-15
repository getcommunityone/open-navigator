"""The public-venue registry: the dbt seed ``public_venue_seed`` is the single source of truth (#3380).

The crawler reads the same CSV that dbt loads, so a venue is added in one place.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SEED_PATH = ROOT / "dbt_project" / "seeds" / "public_venue_seed.csv"
READ_METHODS = ("jsonld", "ics", "page")


@dataclass(frozen=True)
class Venue:
    venue_id: str
    venue_name: str
    name_variants: tuple[str, ...]
    jurisdiction_id: str
    state_code: str
    state: str
    operator: str
    website_url: str
    calendar_url: str
    read_method: str


def parse_pg_text_array(value: str) -> tuple[str, ...]:
    """``{"a","b c"}`` (a Postgres text[] literal as the seed holds it) -> ('a', 'b c')."""
    value = (value or "").strip()
    if not value.startswith("{") or not value.endswith("}"):
        return (value,) if value else ()
    rows = list(csv.reader([value[1:-1]], skipinitialspace=True))
    return tuple(x.strip() for x in (rows[0] if rows else []) if x.strip())


def load_venues(path: Path = SEED_PATH) -> list[Venue]:
    """Every venue in the seed; a row with an unknown ``read_method`` is a mistake and raises."""
    venues: list[Venue] = []
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["read_method"] not in READ_METHODS:
                raise ValueError(
                    f"{row['venue_id']}: read_method must be one of {READ_METHODS}"
                )
            venues.append(
                Venue(
                    venue_id=row["venue_id"],
                    venue_name=row["venue_name"],
                    name_variants=parse_pg_text_array(row["name_variants"]),
                    jurisdiction_id=row["jurisdiction_id"],
                    state_code=row["state_code"],
                    state=row["state"],
                    operator=row["operator"],
                    website_url=row["website_url"],
                    calendar_url=row["calendar_url"],
                    read_method=row["read_method"],
                )
            )
    return venues
