"""Load HUD's Continuum of Care areas and referral contacts into bronze (#2355).

    python -m ingestion.hud.continuum_of_care
    python -m ingestion.hud.continuum_of_care --dry-run

A Continuum of Care (CoC) is the local planning body for homelessness help. Two public HUD layers are read:

* areas: "Continuum of Care (CoC) Grantee Areas", the current CoC codes, names and polygons. Its contact columns exist but
  are empty.
* contacts: "Local Employment Dynamics (LED) for COC Grantee Areas", the only HUD layer found that still carries each CoC's
  "Homeless Referral Contact". It is older: its YEAR column says which year's list it is, and that year is kept.

Polygons are asked for simplified to about 50 metres, which is finer than the Census 1:500k shapes they are compared with.
The whole read is about ten requests, one at a time.

Rows are upserted on the CoC code and stamped with one ``loaded_at`` per run. A code HUD has retired stays in bronze with its
older stamp; staging reads only the newest run.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Iterator
from typing import Any

import httpx
from core_lib.http import USER_AGENT  # the one open-navigator identity (#3561)
from loguru import logger
from sqlalchemy import text

from ..pgutil import get_engine

_HUD = "https://services.arcgis.com/VTyQ9soqVukalItT/arcgis/rest/services"
AREA_LAYER = f"{_HUD}/Continuum_of_Care_Grantee_Areas/FeatureServer/0"
CONTACT_LAYER = f"{_HUD}/LED_for_COC_Grantee_Areas/FeatureServer/1"
AREA_TABLE = "bronze.bronze_hud_coc_area"
CONTACT_TABLE = "bronze.bronze_hud_coc_contact"

PAGE = 100
DELAY_S = 1.0
SIMPLIFY_DEGREES = 0.0005
# A short answer must never stand in for the full list: HUD lists about 385 CoCs.
MIN_ROWS = 300

_CONTACT_FIELDS = {
    "coc_code": "COCNUM",
    "coc_name": "COCNAME",
    "contact_type": "CONTACT_TYPE",
    "first_name": "FIRST_NAME",
    "last_name": "LAST_NAME",
    "title": "TITLE",
    "phone": "PRIMARY_PHONE",
    "phone_ext": "PRIMARY_PHONE_EXT",
    "email": "EMAIL_ADDRESS",
    "contact_year": "YEAR",
}

_DDL = [
    "CREATE SCHEMA IF NOT EXISTS bronze",
    f"""CREATE TABLE IF NOT EXISTS {AREA_TABLE} (
        coc_code TEXT PRIMARY KEY,
        coc_name TEXT NOT NULL,
        state_name TEXT,
        geom geometry(MultiPolygon, 4326) NOT NULL,
        layer_edited_on DATE,
        source_url TEXT NOT NULL,
        loaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )""",
    f"""CREATE TABLE IF NOT EXISTS {CONTACT_TABLE} (
        {", ".join(f"{c} TEXT" + (" PRIMARY KEY" if c == "coc_code" else "") for c in _CONTACT_FIELDS)},
        source_url TEXT NOT NULL,
        loaded_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )""",
]


def _upsert(table: str, values: dict[str, str]) -> Any:
    """now() is the transaction's start, so every row of one run gets the same loaded_at."""
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in values if c != "coc_code")
    return text(
        f"INSERT INTO {table} ({', '.join(values)}, loaded_at) VALUES ({', '.join(values.values())}, now()) "
        f"ON CONFLICT (coc_code) DO UPDATE SET {updates}, loaded_at = EXCLUDED.loaded_at"
    )


_UPSERT_AREA = _upsert(
    AREA_TABLE,
    {
        "coc_code": ":coc_code",
        "coc_name": ":coc_name",
        "state_name": ":state_name",
        "geom": "ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_SetSRID(ST_GeomFromGeoJSON(:geometry), 4326)), 3))",
        "layer_edited_on": "to_timestamp(:edited_ms / 1000.0)::date",
        "source_url": ":source_url",
    },
)
_UPSERT_CONTACT = _upsert(CONTACT_TABLE, {c: f":{c}" for c in (*_CONTACT_FIELDS, "source_url")})


class SourceRefusedError(RuntimeError):
    """The host said 403 or 429: stop, never retry."""


def _clean(value: Any) -> str | None:
    return " ".join(str(value).split()) or None if value is not None else None


def real_polygons(geometry: dict[str, Any] | None) -> dict[str, Any] | None:
    """The shape without the parts that have no area.

    HUD's file holds slivers whose corners are all one point; PostGIS can't repair a shape that has them (Delaware).
    """
    if not geometry:
        return None
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    kept = []
    for rings in polygons:
        solid = [len({tuple(point) for point in ring}) >= 3 for ring in rings]
        if solid and solid[0]:  # the first ring is the outline, the rest are holes
            kept.append([ring for ring, ok in zip(rings, solid, strict=True) if ok])
    return {"type": "MultiPolygon", "coordinates": kept} if kept else None


def area_record(feature: dict[str, Any], edited_ms: int | None) -> dict[str, Any] | None:
    props = feature.get("properties") or {}
    code, name = _clean(props.get("COCNUM")), _clean(props.get("COCNAME"))
    geometry = real_polygons(feature.get("geometry"))
    if not code or not name or not geometry:
        return None
    return {
        "coc_code": code,
        "coc_name": name,
        "state_name": _clean(props.get("STATE_NAME")),
        "geometry": json.dumps(geometry),
        "edited_ms": edited_ms,
        "source_url": AREA_LAYER,
    }


def contact_record(feature: dict[str, Any]) -> dict[str, Any] | None:
    props = feature.get("properties") or {}
    row = {col: _clean(props.get(field)) for col, field in _CONTACT_FIELDS.items()}
    return {**row, "source_url": CONTACT_LAYER} if row["coc_code"] else None


def get_json(client: httpx.Client, url: str, params: dict[str, Any]) -> dict[str, Any]:
    for attempt in range(3):
        try:
            resp = client.get(url, params=params)
            if resp.status_code in (403, 429):
                raise SourceRefusedError(f"HUD's map service answered {resp.status_code}")
            resp.raise_for_status()
            body = resp.json()
            if "error" in body:  # ArcGIS reports errors with a 200
                if body["error"].get("code") in (403, 429):
                    raise SourceRefusedError(f"HUD's map service answered {body['error']['code']}")
                raise ValueError(body["error"])
            return body
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("{} failed ({}), attempt {}", url, exc, attempt + 1)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"HUD's map service failed three times: {url}")


def iter_features(client: httpx.Client, layer: str, **params: Any) -> Iterator[dict[str, Any]]:
    offset = 0
    while True:
        body = get_json(
            client,
            f"{layer}/query",
            {"where": "1=1", "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": PAGE,
             "f": "geojson", **params},
        )
        features = body.get("features") or []
        yield from features
        if len(features) < PAGE:
            return
        offset += len(features)
        time.sleep(DELAY_S)


def fetch(client: httpx.Client) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    meta = get_json(client, AREA_LAYER, {"f": "json"})
    edited = (meta.get("editingInfo") or {}).get("dataLastEditDate")
    areas = [
        area_record(f, edited)
        for f in iter_features(
            client, AREA_LAYER, outFields="COCNUM,COCNAME,STATE_NAME", outSR=4326, geometryPrecision=5,
            maxAllowableOffset=SIMPLIFY_DEGREES,
        )
    ]
    contacts = [
        contact_record(f)
        for f in iter_features(
            client, CONTACT_LAYER, outFields=",".join(_CONTACT_FIELDS.values()), returnGeometry="false"
        )
    ]
    return [a for a in areas if a], [c for c in contacts if c]


def check_complete(areas: list[Any], contacts: list[Any]) -> None:
    for label, rows in (("areas", areas), ("contacts", contacts)):
        if len(rows) < MIN_ROWS:
            raise RuntimeError(f"only {len(rows)} CoC {label} came back (expected {MIN_ROWS}+); nothing was saved")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load HUD Continuum of Care areas and contacts into bronze")
    parser.add_argument("--dry-run", action="store_true", help="read both layers, save nothing")
    args = parser.parse_args(argv)

    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=90) as client:
        areas, contacts = fetch(client)
    check_complete(areas, contacts)
    logger.info("read {} CoC areas and {} contact rows", len(areas), len(contacts))
    if args.dry_run:
        return 0
    with get_engine().begin() as cx:  # one transaction: readers see the old list or the new one
        for stmt in _DDL:
            cx.execute(text(stmt))
        cx.execute(_UPSERT_AREA, areas)
        cx.execute(_UPSERT_CONTACT, contacts)
    logger.success("Loaded {} CoC areas and {} contact rows", len(areas), len(contacts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
