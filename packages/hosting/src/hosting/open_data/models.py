"""The tables of an open data release: one Pydantic model per table, with its keys (#5964).

The models are the single source for the CSV columns, the Parquet types and the JSON Schema files. A column that isn't
here can't be released, which is what keeps transcript text and personal details out.
"""

from __future__ import annotations

import re
import types
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal, Union, get_args, get_origin

import pyarrow as pa
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

VERSION = re.compile(r"^v\d{4}\.(0[1-9]|1[0-2])(\.\d+)?$")
DATA_LICENSE = "CC-BY-4.0"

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

Id = Annotated[str, StringConstraints(min_length=1, max_length=MAX_TEXT)]
Label = Annotated[str, StringConstraints(min_length=1, max_length=MAX_TEXT)]
Url = Annotated[str, StringConstraints(pattern=r"^https?://[^\s/]+\.[^\s]+$", max_length=MAX_URL)]
Email = Annotated[str, StringConstraints(pattern=r"^[^@\s]+@[^@\s]+\.[a-z]+$", max_length=MAX_TEXT)]
StateCode = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
CountyFips = Annotated[str, StringConstraints(pattern=r"^\d{5}$")]
Geoid = Annotated[str, StringConstraints(pattern=r"^(\d{2}|\d{5}|\d{7}|\d{10})$")]
OcdId = Annotated[
    str,
    StringConstraints(
        pattern=r"^ocd-division/country:us/(state|district|territory):[a-z]{2}(/[a-z_]+:[\w.~:-]+)*$",
        max_length=MAX_TEXT,
    ),
]
Year = Annotated[int, Field(ge=1900, le=2100)]
Usd = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]

JurisdictionType = Literal["state", "county", "city", "town", "school_district"]
BodyType = Literal[
    "city_council",
    "town_board",
    "county_commission",
    "school_board",
    "planning_commission",
    "zoning_board",
    "board_of_health",
    "utility_board",
    "hospital_or_ems_board",
    "other",
]
# What the record says happened to the item. "not_recorded" is an answer: never guess one.
Outcome = Literal[
    "approved",
    "denied",
    "tabled",
    "continued",
    "referred",
    "withdrawn",
    "no_action",
    "pending",
    "not_recorded",
]
SourceType = Literal["agenda", "minutes", "ordinance_or_resolution", "contract", "staff_report", "notice", "video"]


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PlaceKeys(Row):
    """The place columns every table carries, so each file can be mapped by itself."""

    jurisdiction_id: Id = Field(description="The government. Use this column to join the tables.")
    ocd_id: OcdId | None = Field(None, description="Open Civic Data division ID; empty when we found no match.")
    geoid: Geoid = Field(
        description="Census GEOID as text. Not unique by itself: a place and a school district can share one."
    )
    fips: CountyFips | None = Field(
        None, description="5-digit county FIPS: the county itself, or the county the place is filed under."
    )
    state_code: StateCode = Field(description="2-letter state code.")
    state: Label = Field(description="Full state name.")

    @model_validator(mode="after")
    def _codes_agree(self) -> PlaceKeys:
        prefix = STATE_FIPS.get(self.state_code)
        if prefix is None:
            raise ValueError("state_code is not a U.S. state or territory")
        if not self.geoid.startswith(prefix):
            raise ValueError("geoid is not in state_code")
        if self.fips and not self.fips.startswith(prefix):
            raise ValueError("fips is not in state_code")
        if self.ocd_id and self.ocd_id.split("/")[2].split(":")[1] != self.state_code.lower():
            raise ValueError("ocd_id is not in state_code")
        return self


class Jurisdiction(PlaceKeys):
    """One row per local or state government."""

    jurisdiction_name: Label = Field(description="Name of the government's place.")
    jurisdiction_type: JurisdictionType = Field(description="Kind of government.")
    website_url: Url | None = Field(None, description="The government's main website.")
    agenda_portal_url: Url | None = Field(None, description="Where agendas and minutes are posted.")
    video_archive_url: Url | None = Field(None, description="Where meeting recordings are posted.")
    portal_vendor: Label | None = Field(None, description="Vendor of the agenda portal, for example legistar.")
    verified_date: date = Field(description="Day the links in this row were last checked.")

    @model_validator(mode="after")
    def _geoid_fits_type(self) -> Jurisdiction:
        if len(self.geoid) not in GEOID_LENGTHS[self.jurisdiction_type]:
            raise ValueError("geoid has the wrong length for jurisdiction_type")
        if self.jurisdiction_type == "county" and self.fips != self.geoid:
            raise ValueError("a county's fips must equal its geoid")
        return self


class GoverningBody(PlaceKeys):
    """One row per council, commission or board."""

    body_id: Id = Field(description="The body.")
    body_name: Label = Field(description="Name of the body.")
    governing_body_type: BodyType = Field(description="Kind of body.")
    official_source_url: Url = Field(description="Government page that names the body.")
    verified_date: date = Field(description="Day the source was last checked.")


class Official(PlaceKeys):
    """One row per official, seat and term. Public-office details only."""

    official_term_id: Id = Field(description="This official in this seat for this term.")
    body_id: Id = Field(description="The body the seat belongs to.")
    governing_body_type: BodyType = Field(description="Kind of body, copied from the bodies table.")
    official_name: Label = Field(description="Name as the government publishes it.")
    role_title: Label = Field(description="Title of the office.")
    district_or_seat: Label | None = Field(None, description="District or seat, when there is one.")
    term_start: date | None = Field(None, description="First day of the term, only when the source gives the day.")
    term_start_year: Year | None = Field(None, description="Year the term starts.")
    term_end: date | None = Field(None, description="Last day of the term, only when the source gives the day.")
    term_end_year: Year | None = Field(None, description="Year the term ends.")
    official_profile_url: Url = Field(description="Government page that lists the official.")
    office_email: Email | None = Field(None, description="Office email on a government domain.")
    as_of_date: date = Field(description="Day the page was last checked.")

    @model_validator(mode="after")
    def _term_runs_forward(self) -> Official:
        if self.term_start and self.term_end and self.term_end < self.term_start:
            raise ValueError("term_end is before term_start")
        for day, year in ((self.term_start, self.term_start_year), (self.term_end, self.term_end_year)):
            if day and year != day.year:
                raise ValueError("a term's year column must match its date")
        return self


class Action(PlaceKeys):
    """What the three topic tables share: one row per action a body took on an item."""

    action_id: Id = Field(description="The action.")
    body_id: Id | None = Field(None, description="The body that acted, when it is in the bodies table.")
    record_number: Label | None = Field(None, description="Ordinance, resolution or contract number on the record.")
    outcome: Outcome = Field(description="What the record says happened. not_recorded when it doesn't say.")
    meeting_date: date = Field(description="Day of the meeting.")
    official_source_url: Url = Field(description="The government's own record of the action.")
    source_type: SourceType = Field(description="What kind of record the link opens.")
    verified_date: date = Field(description="Day a person or program last checked the source.")

    @model_validator(mode="after")
    def _checked_after_meeting(self) -> Action:
        if self.meeting_date > self.verified_date and self.outcome != "pending":
            raise ValueError("a meeting after verified_date can only be pending")
        return self


class AlprAction(Action):
    """Decisions on license plate readers and other public cameras."""

    action_stage: Literal[
        "study",
        "first_reading",
        "ordinance",
        "policy",
        "grant_application",
        "contract_new",
        "contract_renewal",
        "contract_amendment",
        "contract_termination",
        "moratorium",
    ] = Field(description="What kind of step this was.")
    technology_tag: Literal["license_plate_reader", "fixed_camera", "other_camera"] = Field(
        description="What the item is about."
    )
    vendor_tag: Literal["flock_safety", "motorola_vigilant", "axon", "genetec", "leonardo_elsag", "other"] | None = (
        Field(None, description="Vendor the record names; empty when it names none.")
    )
    camera_count: Annotated[int, Field(ge=0)] | None = Field(
        None, description="Cameras, only when the linked record states the number."
    )
    contract_amount_usd: Usd | None = Field(None, description="Dollars, only when the linked record states the amount.")


class DataCenterAction(Action):
    """Decisions on data centers."""

    action_stage: Literal[
        "study", "first_reading", "moratorium", "extension", "ban", "ordinance", "approved", "denied"
    ] = Field(
        description="What kind of step this was. approved and denied are for one project's application, such as a "
        "rezoning or permit; every other stage is about the rules."
    )
    effective_date: date | None = Field(None, description="Day the action takes effect.")
    expiration_date: date | None = Field(None, description="Day a moratorium or extension ends.")

    @model_validator(mode="after")
    def _stage_and_dates(self) -> DataCenterAction:
        if self.action_stage in ("approved", "denied") and self.outcome != self.action_stage:
            raise ValueError("a project approved or denied must have the same outcome")
        if self.effective_date and self.expiration_date and self.expiration_date < self.effective_date:
            raise ValueError("expiration_date is before effective_date")
        return self


class HealthAction(Action):
    """Decisions on public health."""

    health_topic: Literal["water_fluoridation", "health_board_order", "ems", "hospital", "clinic"] = Field(
        description="What the item is about."
    )
    action_stage: Literal["study", "first_reading", "ordinance", "policy", "board_order", "funding", "contract"] = (
        Field(description="What kind of step this was.")
    )
    amount_usd: Usd | None = Field(None, description="Dollars, only when the linked record states the amount.")


@dataclass(frozen=True)
class Table:
    name: str
    model: type[Row]
    primary_key: str
    source_column: str
    checked_column: str
    # column here -> (table, column) it must exist in
    foreign_keys: Mapping[str, tuple[str, str]]

    @property
    def columns(self) -> list[str]:
        """Primary key first, then the model's order (Pydantic puts a parent class's fields first)."""
        rest = [c for c in self.model.model_fields if c != self.primary_key]
        return [self.primary_key, *rest]


JURISDICTIONS = "us_local_jurisdictions_portals"
BODIES = "us_local_governing_bodies"
OFFICIALS = "us_local_officials_roster"
_PLACE = {"jurisdiction_id": (JURISDICTIONS, "jurisdiction_id")}
_PLACE_AND_BODY = {**_PLACE, "body_id": (BODIES, "body_id")}

# Parents first, so a foreign key always points at a table already read.
TABLES: dict[str, Table] = {
    t.name: t
    for t in (
        Table(JURISDICTIONS, Jurisdiction, "jurisdiction_id", "website_url", "verified_date", {}),
        Table(BODIES, GoverningBody, "body_id", "official_source_url", "verified_date", _PLACE),
        Table(OFFICIALS, Official, "official_term_id", "official_profile_url", "as_of_date", _PLACE_AND_BODY),
        *(
            Table(name, model, "action_id", "official_source_url", "verified_date", _PLACE_AND_BODY)
            for name, model in (
                ("local_action_index_flock_alpr", AlprAction),
                ("local_action_index_data_centers", DataCenterAction),
                ("local_action_index_health", HealthAction),
            )
        ),
    )
}


def _base_type(annotation: Any) -> type:
    """The plain Python type under Optional, Annotated and Literal."""
    origin = get_origin(annotation)
    if origin is Annotated:
        return _base_type(get_args(annotation)[0])
    if origin in (Union, types.UnionType):
        return _base_type(next(a for a in get_args(annotation) if a is not type(None)))
    return str if origin is Literal else annotation


def arrow_schema(table: Table) -> pa.Schema:
    """Parquet types for a table: codes stay text, dates are dates and money is exact."""
    kinds = {str: pa.string(), int: pa.int64(), date: pa.date32(), Decimal: pa.decimal128(14, 2)}
    fields = table.model.model_fields
    return pa.schema(
        [pa.field(c, kinds[_base_type(fields[c].annotation)], nullable=not fields[c].is_required()) for c in table.columns]
    )


def json_schema(table: Table) -> dict[str, Any]:
    """JSON Schema for one row, with the keys JSON Schema has no word for."""
    schema = table.model.model_json_schema()
    schema["title"] = table.name
    schema["x-primary-key"] = table.primary_key
    schema["x-foreign-keys"] = {c: f"{t}.{k}" for c, (t, k) in table.foreign_keys.items()}
    return schema
