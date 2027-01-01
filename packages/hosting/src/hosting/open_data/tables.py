"""The tables of an open data release, read from the dbt schema (#5964).

``tables.json`` is generated from ``dbt_project/models/marts/_schema_open_data.yml``: names, types, keys, allowed labels
and descriptions are the warehouse's own. This module adds only what a schema.yml can't say: code formats, and the
rules that compare columns of one row. A column that isn't in dbt can't be released, which is what keeps transcript
text and personal details out.

    python -m hosting.open_data.tables --write     # after changing the schema.yml
    python -m hosting.open_data.tables --check     # exit 1 when tables.json is out of date
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any, Literal

import pyarrow as pa
from loguru import logger
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    create_model,
    model_validator,
)

VERSION = re.compile(r"^v\d{4}\.(0[1-9]|1[0-2])(\.\d+)?$")
DATA_LICENSE = "CC-BY-4.0"
TABLES_FILE = Path(__file__).with_name("tables.json")

# Any longer value is prose, not a label. URLs have their own limit.
MAX_TEXT = 200
MAX_URL = 2048

STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09", "DE": "10", "DC": "11",
    "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19", "KS": "20", "KY": "21",
    "LA": "22", "ME": "23", "MD": "24", "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29", "MT": "30",
    "NE": "31", "NV": "32", "NH": "33", "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46", "TN": "47", "TX": "48", "UT": "49",
    "VT": "50", "VA": "51", "WA": "53", "WV": "54", "WI": "55", "WY": "56", "AS": "60", "GU": "66", "MP": "69",
    "PR": "72", "VI": "78",
}  # fmt: skip

# How long a Census GEOID is for each kind of government. "town" is a county subdivision (town or township), as in
# public.jurisdictions; an incorporated town with a place code is a "city" there.
GEOID_LENGTHS: Mapping[str, set[int]] = {
    "state": {2},
    "county": {5},
    "city": {7},
    "town": {10},
    "school_district": {7},
}

Text = Annotated[str, StringConstraints(min_length=1, max_length=MAX_TEXT)]
Url = Annotated[str, StringConstraints(pattern=r"^https?://[^\s/]+\.[^\s]+$", max_length=MAX_URL)]
# Columns whose text has a fixed form. Any column ending in _url is a Url.
FORMATS: Mapping[str, Any] = {
    "state_code": Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")],
    "fips": Annotated[str, StringConstraints(pattern=r"^\d{5}$")],
    "geoid": Annotated[str, StringConstraints(pattern=r"^(\d{2}|\d{5}|\d{7}|\d{10})$")],
    "email": Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[a-z]+$", max_length=MAX_TEXT)],
    "ocd_id": Annotated[
        str,
        StringConstraints(
            pattern=r"^ocd-division/country:us/(state|district|territory):[a-z]{2}(/[a-z_]+:[\w.~:-]+)*$",
            max_length=MAX_TEXT,
        ),
    ],
}
PYTHON_TYPES: Mapping[str, Any] = {
    "integer": Annotated[int, Field(ge=0)],
    "numeric(14,2)": Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)],
    "date": date,
    "boolean": bool,
}
ARROW_TYPES: Mapping[str, pa.DataType] = {
    "text": pa.string(),
    "integer": pa.int64(),
    "numeric(14,2)": pa.decimal128(14, 2),
    "date": pa.date32(),
    "boolean": pa.bool_(),
}


class Row(BaseModel):
    """What must hold between the columns of one row. A rule is skipped when a table lacks its columns."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="after")
    def _codes_agree(self) -> Row:
        prefix = STATE_FIPS.get(self.state_code)
        if prefix is None:
            raise ValueError("state_code is not a U.S. state or territory")
        # Bureau of Indian Education schools have a federal number (59...) in whichever state they stand; no state has 59
        is_indian_education = re.fullmatch(r"59\d{5}", self.geoid) and getattr(self, "jurisdiction_type", "school_district") == "school_district"
        if not self.geoid.startswith(prefix) and not is_indian_education:
            raise ValueError("geoid is not in state_code")
        if self.fips and not self.fips.startswith(prefix):
            raise ValueError("fips is not in state_code")
        if self.ocd_id and self.ocd_id.split("/")[2].split(":")[1] != self.state_code.lower():
            raise ValueError("ocd_id is not in state_code")
        return self

    @model_validator(mode="after")
    def _place(self) -> Row:
        kind = getattr(self, "jurisdiction_type", None)
        if kind is None:
            return self
        if len(self.geoid) not in GEOID_LENGTHS[kind]:
            raise ValueError("geoid has the wrong length for jurisdiction_type")
        if kind == "county" and self.fips != self.geoid:
            raise ValueError("a county's fips must equal its geoid")
        if not (self.website_url or self.agenda_portal_url or self.video_archive_url):
            raise ValueError("a government needs at least one link")
        return self

    @model_validator(mode="after")
    def _dates_and_stage(self) -> Row:
        def value(name: str) -> Any:
            return getattr(self, name, None)

        for first, last in (("start_date", "end_date"), ("effective_date", "expiration_date")):
            if value(first) and value(last) and value(last) < value(first):
                raise ValueError(f"{last} is before {first}")
        if value("meeting_date") and value("meeting_date") > value("verified_date") and value("outcome") != "pending":
            raise ValueError("a meeting after verified_date can only be pending")
        if value("action_stage") in ("approved", "denied") and value("outcome") != value("action_stage"):
            raise ValueError("a project approved or denied must have the same outcome")
        return self


@dataclass(frozen=True)
class Table:
    name: str
    description: str
    primary_key: str
    # column here -> (table, column) it must exist in
    foreign_keys: Mapping[str, tuple[str, str]]
    # name, type, description, required and, for a label, its allowed values
    fields: Mapping[str, Mapping[str, Any]]
    model: type[Row]

    @property
    def columns(self) -> list[str]:
        return list(self.fields)


def _field(name: str, spec: Mapping[str, Any]) -> tuple[Any, Any]:
    if "values" in spec:
        kind = Literal[tuple(spec["values"])]
    elif spec["type"] == "text":
        kind = Url if name.endswith("_url") else FORMATS.get(name, Text)
    else:
        kind = PYTHON_TYPES[spec["type"]]
    if spec["required"]:
        return kind, Field(description=spec["description"])
    return kind | None, Field(None, description=spec["description"])


def _load() -> dict[str, Table]:
    out = {}
    for t in json.loads(TABLES_FILE.read_text())["tables"]:
        model = create_model(t["name"], __base__=Row, **{n: _field(n, s) for n, s in t["columns"].items()})
        keys = {c: tuple(target) for c, target in t["foreign_keys"].items()}
        out[t["name"]] = Table(t["name"], t["description"], t["primary_key"], keys, t["columns"], model)
    return out


JURISDICTIONS = "us_local_jurisdictions_portals"
BODIES = "us_local_governing_bodies"
# Parents first, as in the schema.yml, so a foreign key always points at a table already read.
TABLES: dict[str, Table] = _load() if TABLES_FILE.is_file() else {}


def pick_tables(names: Iterable[str]) -> list[Table]:
    """The named tables, parents first. A table can't be released without the tables its keys point to."""
    names = set(names)
    if not names or names - TABLES.keys():
        raise ValueError(f"not a table of ours: {sorted(names - TABLES.keys()) or 'none named'}")
    picked = [t for name, t in TABLES.items() if name in names]
    for t in picked:
        missing = {parent for parent, _ in t.foreign_keys.values()} - names
        if missing:
            raise ValueError(f"{t.name} needs {sorted(missing)}")
    return picked


def arrow_schema(table: Table) -> pa.Schema:
    """Parquet types for a table: codes stay text, dates are dates and money is exact."""
    return pa.schema([pa.field(c, ARROW_TYPES[s["type"]], nullable=not s["required"]) for c, s in table.fields.items()])


def json_schema(table: Table) -> dict[str, Any]:
    """JSON Schema for one row, with the keys JSON Schema has no word for."""
    schema = table.model.model_json_schema()
    schema["title"], schema["description"] = table.name, table.description
    schema["x-primary-key"] = table.primary_key
    schema["x-foreign-keys"] = {c: f"{t}.{k}" for c, (t, k) in table.foreign_keys.items()}
    return schema


def from_dbt(schema_yml: Path) -> dict[str, Any]:
    """The content of tables.json. Foreign keys to warehouse tables that aren't released are left out."""
    import yaml  # not needed in the public data repository, which only has the generated file

    models = yaml.safe_load(schema_yml.read_text())["models"]
    released = {m["name"] for m in models}
    tables = []
    for m in models:
        columns, primary_key = {}, None
        for c in m["columns"]:
            rules = {r["type"] for r in c.get("constraints", [])}
            primary_key = c["name"] if "primary_key" in rules else primary_key
            columns[c["name"]] = {"type": c["data_type"], "description": c["description"], "required": "not_null" in rules}
            for test in c.get("data_tests", []):
                if isinstance(test, dict) and "accepted_values" in test:
                    columns[c["name"]]["values"] = test["accepted_values"]["arguments"]["values"]
        keys = {}
        for r in m.get("constraints", []):
            parent = re.search(r"ref\('(\w+)'\)", r.get("to", ""))
            if r["type"] == "foreign_key" and parent and parent[1] in released:
                keys[r["columns"][0]] = [parent[1], r["to_columns"][0]]
        tables.append({"name": m["name"], "description": m["description"], "primary_key": primary_key,
                       "foreign_keys": keys, "columns": columns})  # fmt: skip
    return {"generated_from": "dbt_project/models/marts/_schema_open_data.yml", "tables": tables}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Keep tables.json equal to the dbt schema.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true")
    action.add_argument("--check", action="store_true")
    parser.add_argument("--schema", type=Path, default=Path("dbt_project/models/marts/_schema_open_data.yml"))
    args = parser.parse_args(argv)
    text = json.dumps(from_dbt(args.schema), indent=2) + "\n"
    if args.write:
        TABLES_FILE.write_text(text)
        logger.success("Wrote {}", TABLES_FILE)
    elif not TABLES_FILE.is_file() or TABLES_FILE.read_text() != text:
        logger.error("{} is out of date: run --write", TABLES_FILE)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
