"""Load public government special-district boundary polygons into bronze (#2928).

Implements the contracted ``bronze.bronze_special_district_boundary`` table:
- PK: ``(source, source_feature_id)``
- Columns: ``source``, ``source_feature_id``, ``state_code``, ``district_name``,
  ``source_url``, ``fetched_at``, ``geom`` (``geometry(MultiPolygon, 4269)``)
- Privacy: drops all mailing addresses/contact fields from source DBFs; keeps
  only the district name and polygon geometry.

Currently supported states:
- ``CO``: Colorado Department of Local Affairs (DOLA) *All Special Districts*
  shapefile (``https://storage.googleapis.com/co-publicdata/dlall.zip``, WGS84).
- ``TX``: Texas Water Development Board (TWDB) *Groundwater Conservation Districts*
  (``GCD_Shapefiles.zip``, Nov 2019, NAD83 / EPSG 4269) and *River Authorities and
  Special Law Districts* (``RA_SLD_Shapefile.zip``, NAD83 / EPSG 4269).
- ``WA``: Washington State Department of Revenue (DOR) Nov 2025 property-tax
  district shapefiles (``EPSG:2927``, NAD83(HARN) / Washington South ftUS) for
  pure county-numbered districts only (Fire, Hospital, Cemetery, PUD, Water,
  Port); ambiguous alpha-coded districts are skipped rather than guessed.

Usage::

    python -m ingestion.special_districts.boundaries --state CO           # dry run + match report
    python -m ingestion.special_districts.boundaries --state CO --apply   # upsert into bronze
    python -m ingestion.special_districts.boundaries --state TX --apply   # upsert TX TWDB layers
    python -m ingestion.special_districts.boundaries --state WA --apply   # upsert WA DOR 2025 layers
"""

from __future__ import annotations

import argparse
import os
import re
import tempfile
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
import shapefile
from core_lib.http import USER_AGENT
from loguru import logger
from shapely.geometry import MultiPolygon, Polygon, shape

CO_DOLA_SOURCE = "co_dola"
CO_DOLA_URL = "https://storage.googleapis.com/co-publicdata/dlall.zip"
TX_TWDB_GCD_SOURCE = "tx_twdb_gcd"
TX_TWDB_GCD_URL = "https://www.twdb.texas.gov/mapping/gisdata/doc/GCD_Shapefiles.zip"
TX_TWDB_RA_SLD_SOURCE = "tx_twdb_ra_sld"
TX_TWDB_RA_SLD_URL = "https://www.twdb.texas.gov/mapping/gisdata/doc/RA_SLD_Shapefile.zip"
WA_DOR_SOURCE = "wa_dor"
WA_DOR_BASE_URL = "https://dor.wa.gov/sites/default/files/2025-11"
# (layer_code, zip_filename, deterministic county-numbered name template)
WA_DOR_LAYERS: tuple[tuple[str, str, str], ...] = (
    ("fir", "Fir2025.zip", "{county} County Fire Protection District {num}"),
    ("hsp", "Hsp2025.zip", "{county} County Public Hospital District {num}"),
    ("cem", "Cem2025.zip", "{county} County Cemetery District {num}"),
    ("pud", "Pud2025.zip", "{county} County Public Utility District {num}"),
    ("wat", "Wat2025.zip", "{county} County Water District {num}"),
    ("prt", "Prt2025.zip", "{county} County Port District {num}"),
)
SUPPORTED_STATES = frozenset({"CO", "TX", "WA"})
_WA_PURE_NUM_RE = re.compile(r"^/?(\d+)$")

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_CORP_SUFFIX_RE = re.compile(r"(?:\b(?:no|number)\s*\.?|#)\s*(\d+)\b")
_TYPE_EXPAND = (
    (re.compile(r"\bmetropolitan\b"), "metro"),
    (re.compile(r"\bpark\s+and\s+rec(?:reation)?\b"), "park rec"),
    (re.compile(r"\bwater\s+and\s+san(?:itation)?\b"), "water san"),
    (re.compile(r"\bfire\s+protection\b"), "fire"),
    (re.compile(r"\bunderground\s+water\s+conserv(?:ation|ancy)(?:\s+district)?\b"), "uwcd"),
    (re.compile(r"\bgroundwater\s+conserv(?:ation|ancy)(?:\s+district)?\b"), "gcd"),
    (re.compile(r"\bwater\s+control\s+and\s+improvement(?:\s+district)?\b"), "wcid"),
    (re.compile(r"\bmunicipal\s+water\s+supply(?:\s+district)?\b"), "mwsd"),
    (re.compile(r"\b(?:municipal|mun\.?)\s+water\s+district\b"), "mwd"),
    (re.compile(r"\bmunicipal\s+water\s+authority\b"), "mwa"),
    (re.compile(r"\bwater\s+authority\b"), "wa"),
    (re.compile(r"\bwater\s+district\b"), "wd"),
    (re.compile(r"\bdist\.?\b"), "district"),
)


@dataclass(frozen=True)
class BoundaryFeature:
    """One polygon row shaped for ``bronze.bronze_special_district_boundary``."""

    source: str
    source_feature_id: str
    state_code: str
    district_name: str
    source_url: str
    wkt: str
    source_srid: int = 4326


def normalize_district_name(name: str | None) -> str:
    """Normalize a special-district name for conservative Census matching."""
    if not name:
        return ""
    text = name.lower().strip()
    text = text.replace("&", " and ")
    text = _CORP_SUFFIX_RE.sub(r" \1 ", text)
    for pattern, repl in _TYPE_EXPAND:
        text = pattern.sub(repl, text)
    text = _NON_ALNUM_RE.sub(" ", text)
    return " ".join(text.split())


def _to_multipolygon_wkt(geom_mapping: dict[str, Any]) -> str | None:
    try:
        geom = shape(geom_mapping)
    except (TypeError, ValueError):
        return None
    if geom.is_empty:
        return None
    if isinstance(geom, Polygon):
        geom = MultiPolygon([geom])
    elif not isinstance(geom, MultiPolygon):
        return None
    return geom.wkt


def parse_co_dola_zip(zip_path: Path, *, active_only: bool = True) -> list[BoundaryFeature]:
    """Read CO DOLA ``dlall.zip`` into BoundaryFeature rows (no mailing fields kept)."""
    features: list[BoundaryFeature] = []
    with zipfile.ZipFile(zip_path) as zf:
        names = {Path(n).name.lower(): n for n in zf.namelist()}
        if "dlall.shp" not in names or "dlall.dbf" not in names or "dlall.shx" not in names:
            raise ValueError(f"{zip_path} is missing dlall.shp/.dbf/.shx")
        with (
            zf.open(names["dlall.shp"]) as shp_fh,
            zf.open(names["dlall.dbf"]) as dbf_fh,
            zf.open(names["dlall.shx"]) as shx_fh,
            shapefile.Reader(shp=shp_fh, dbf=dbf_fh, shx=shx_fh) as sf,
        ):
            skipped_geom = 0
            seen_ids: set[str] = set()
            for idx in range(sf.numRecords):
                rec = sf.record(idx).as_dict()
                if active_only and rec.get("lgstatusid") not in (1, 1.0, None):
                    continue
                name = str(rec.get("lgname") or "").strip()
                feat_id = str(rec.get("lgid") or rec.get("gid") or "").strip()
                if not name or not feat_id:
                    continue
                if feat_id in seen_ids:
                    logger.warning("CO DOLA: skipping duplicate source_feature_id {}", feat_id)
                    continue
                try:
                    shp = sf.shape(idx)
                    wkt = _to_multipolygon_wkt(shp.__geo_interface__)
                except (shapefile.ShapefileException, ValueError, TypeError):
                    skipped_geom += 1
                    continue
                if not wkt:
                    skipped_geom += 1
                    continue
                seen_ids.add(feat_id)
                features.append(
                    BoundaryFeature(
                        source=CO_DOLA_SOURCE,
                        source_feature_id=feat_id,
                        state_code="CO",
                        district_name=name,
                        source_url=CO_DOLA_URL,
                        wkt=wkt,
                        source_srid=4326,
                    )
                )
            if skipped_geom:
                logger.warning("CO DOLA: skipped {} record(s) with empty/invalid geometry", skipped_geom)
    return features


def _parse_single_shp_zip(
    zip_path: Path,
    *,
    source: str,
    state_code: str,
    source_url: str,
    source_srid: int,
    name_field: str,
    id_fields: tuple[str, ...],
    active_filter: Any = None,
) -> list[BoundaryFeature]:
    """Read the first shapefile in ``zip_path`` into BoundaryFeature rows (no contact fields kept)."""
    features: list[BoundaryFeature] = []
    with zipfile.ZipFile(zip_path) as zf:
        shps = sorted(n for n in zf.namelist() if n.lower().endswith(".shp"))
        if not shps:
            raise ValueError(f"{zip_path} contains no .shp file")
        stem = shps[0][:-4]
        names_lower = {n.lower(): n for n in zf.namelist()}
        shp_name = shps[0]
        dbf_name = names_lower.get(f"{stem.lower()}.dbf")
        shx_name = names_lower.get(f"{stem.lower()}.shx")
        if not dbf_name or not shx_name:
            raise ValueError(f"{zip_path} is missing matching .dbf/.shx for {shp_name}")
        with (
            zf.open(shp_name) as shp_fh,
            zf.open(dbf_name) as dbf_fh,
            zf.open(shx_name) as shx_fh,
            shapefile.Reader(shp=shp_fh, dbf=dbf_fh, shx=shx_fh) as sf,
        ):
            skipped_geom = 0
            seen_ids: set[str] = set()
            for idx in range(sf.numRecords):
                rec = sf.record(idx).as_dict()
                if active_filter is not None and not active_filter(rec):
                    continue
                name = str(rec.get(name_field) or "").strip()
                feat_id = ""
                for key in id_fields:
                    candidate = str(rec.get(key) or "").strip()
                    if candidate and candidate not in seen_ids:
                        feat_id = candidate
                        break
                if not feat_id:
                    for key in id_fields:
                        candidate = str(rec.get(key) or "").strip()
                        if candidate:
                            feat_id = candidate
                            break
                if not name or not feat_id:
                    continue
                if feat_id in seen_ids:
                    logger.warning("{}: skipping duplicate source_feature_id {}", source, feat_id)
                    continue
                try:
                    shp = sf.shape(idx)
                    wkt = _to_multipolygon_wkt(shp.__geo_interface__)
                except (shapefile.ShapefileException, ValueError, TypeError):
                    skipped_geom += 1
                    continue
                if not wkt:
                    skipped_geom += 1
                    continue
                seen_ids.add(feat_id)
                features.append(
                    BoundaryFeature(
                        source=source,
                        source_feature_id=feat_id,
                        state_code=state_code,
                        district_name=name,
                        source_url=source_url,
                        wkt=wkt,
                        source_srid=source_srid,
                    )
                )
            if skipped_geom:
                logger.warning("{}: skipped {} record(s) with empty/invalid geometry", source, skipped_geom)
    return features


def parse_tx_twdb_gcd_zip(zip_path: Path) -> list[BoundaryFeature]:
    """Read TWDB ``GCD_Shapefiles.zip`` (NAD83 / EPSG 4269) into BoundaryFeature rows."""
    return _parse_single_shp_zip(
        zip_path,
        source=TX_TWDB_GCD_SOURCE,
        state_code="TX",
        source_url=TX_TWDB_GCD_URL,
        source_srid=4269,
        name_field="DISTNAME",
        id_fields=("DIST_NUM", "GWPACODE"),
    )


def parse_wa_dor_layer_zip(
    zip_path: Path,
    *,
    layer_code: str,
    filename: str,
    name_template: str,
) -> list[BoundaryFeature]:
    """Read a WA DOR Nov 2025 shapefile (EPSG 2927) keeping pure county-numbered rows only.

    WA DOR shapefiles leave ``DESCRIPTIO`` blank and store short codes in ``DISTATTRIB``.
    Non-numeric / alpha codes (e.g. ``COL``, ``BREM``, ``/10GO``) are skipped rather than guessed.
    """
    source_url = f"{WA_DOR_BASE_URL}/{filename}"
    features: list[BoundaryFeature] = []
    with zipfile.ZipFile(zip_path) as zf:
        shps = sorted(n for n in zf.namelist() if n.lower().endswith(".shp"))
        if not shps:
            raise ValueError(f"{zip_path} contains no .shp file")
        stem = shps[0][:-4]
        names_lower = {n.lower(): n for n in zf.namelist()}
        dbf_name = names_lower.get(f"{stem.lower()}.dbf")
        shx_name = names_lower.get(f"{stem.lower()}.shx")
        if not dbf_name or not shx_name:
            raise ValueError(f"{zip_path} is missing matching .dbf/.shx for {shps[0]}")
        with (
            zf.open(shps[0]) as shp_fh,
            zf.open(dbf_name) as dbf_fh,
            zf.open(shx_name) as shx_fh,
            shapefile.Reader(shp=shp_fh, dbf=dbf_fh, shx=shx_fh) as sf,
        ):
            skipped_non_numeric = 0
            skipped_geom = 0
            seen_ids: set[str] = set()
            for idx in range(sf.numRecords):
                rec = sf.record(idx).as_dict()
                county_raw = str(rec.get("COUNTYNAME") or "").strip()
                attr = str(rec.get("DISTATTRIB") or "").strip()
                match = _WA_PURE_NUM_RE.match(attr)
                if not county_raw or not match:
                    skipped_non_numeric += 1
                    continue
                county_num_raw = rec.get("COUNTYNUM")
                if county_num_raw is None:
                    county_slug = re.sub(r"[^a-z0-9]+", "_", county_raw.lower()).strip("_")
                else:
                    county_slug = f"{round(float(county_num_raw)):02d}"
                num = int(match.group(1))
                # Deterministic composite key independent of shapefile row order
                feat_id = f"{layer_code}:{county_slug}:{num}"
                if feat_id in seen_ids:
                    logger.warning("WA DOR {}: skipping duplicate source_feature_id {}", layer_code, feat_id)
                    continue
                try:
                    shp = sf.shape(idx)
                    wkt = _to_multipolygon_wkt(shp.__geo_interface__)
                except (shapefile.ShapefileException, ValueError, TypeError):
                    skipped_geom += 1
                    continue
                if not wkt:
                    skipped_geom += 1
                    continue
                seen_ids.add(feat_id)
                features.append(
                    BoundaryFeature(
                        source=WA_DOR_SOURCE,
                        source_feature_id=feat_id,
                        state_code="WA",
                        district_name=name_template.format(county=county_raw.title(), num=num),
                        source_url=source_url,
                        wkt=wkt,
                        source_srid=2927,
                    )
                )
            logger.info(
                "WA DOR {}: kept {} numeric district(s), skipped {} non-numeric/blank and {} bad-geom row(s)",
                layer_code,
                len(features),
                skipped_non_numeric,
                skipped_geom,
            )
    return features


def parse_tx_twdb_ra_sld_zip(zip_path: Path, *, active_only: bool = True) -> list[BoundaryFeature]:
    """Read TWDB ``RA_SLD_Shapefile.zip`` (NAD83 / EPSG 4269) into BoundaryFeature rows."""
    active_fn = (lambda r: str(r.get("STATUS") or "").strip().upper() in ("", "A")) if active_only else None
    return _parse_single_shp_zip(
        zip_path,
        source=TX_TWDB_RA_SLD_SOURCE,
        state_code="TX",
        source_url=TX_TWDB_RA_SLD_URL,
        source_srid=4269,
        name_field="NAME",
        id_fields=("DISTRICT_I", "NAME"),
        active_filter=active_fn,
    )


def download_zip(url: str, dest: Path, *, timeout: float = 120.0) -> Path:
    """Download a public government ZIP file politely with our project User-Agent."""
    if not url.startswith("https://"):
        raise ValueError(f"Refusing non-HTTPS URL: {url}")
    with (
        httpx.Client(follow_redirects=True, timeout=timeout) as client,
        client.stream("GET", url, headers={"User-Agent": USER_AGENT}) as resp,
    ):
        if resp.status_code in (403, 429):
            raise RuntimeError(f"Server returned {resp.status_code} for {url}; stopping.")
        resp.raise_for_status()
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as fh:
            for chunk in resp.iter_bytes():
                fh.write(chunk)
    return dest


def match_rate_against_census(
    features: Iterable[BoundaryFeature],
    census_names: Iterable[str],
) -> tuple[int, int]:
    """Return ``(matched_features, total_features)`` by normalized district name."""
    census_norm = {normalize_district_name(n) for n in census_names if n}
    census_norm.discard("")
    total = 0
    matched = 0
    for feat in features:
        total += 1
        if normalize_district_name(feat.district_name) in census_norm:
            matched += 1
    return matched, total


def _load_census_names(dsn: str, state_code: str) -> list[str]:
    import psycopg2

    conn = psycopg2.connect(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT name FROM gold.special_districts WHERE state_code = %s",
                (state_code,),
            )
            return [r[0] for r in cur.fetchall() if r[0]]
    finally:
        conn.close()


def _upsert_bronze(dsn: str, features: list[BoundaryFeature]) -> None:
    import psycopg2
    from psycopg2.extras import execute_values

    conn = psycopg2.connect(dsn)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS bronze.bronze_special_district_boundary (
                    source text NOT NULL,
                    source_feature_id text NOT NULL,
                    state_code text NOT NULL,
                    district_name text NOT NULL,
                    source_url text NOT NULL,
                    fetched_at timestamptz NOT NULL DEFAULT now(),
                    geom geometry(MultiPolygon, 4269) NOT NULL,
                    PRIMARY KEY (source, source_feature_id)
                )
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS bronze_special_district_boundary_geom_idx
                    ON bronze.bronze_special_district_boundary USING gist (geom)
                """
            )
            sql = """
                INSERT INTO bronze.bronze_special_district_boundary
                    (source, source_feature_id, state_code, district_name, source_url, geom)
                VALUES %s
                ON CONFLICT (source, source_feature_id) DO UPDATE SET
                    state_code = EXCLUDED.state_code,
                    district_name = EXCLUDED.district_name,
                    source_url = EXCLUDED.source_url,
                    fetched_at = now(),
                    geom = EXCLUDED.geom
            """
            template = (
                "(%s, %s, %s, %s, %s, "
                "ST_Multi(ST_CollectionExtract(ST_MakeValid(ST_Transform(ST_SetSRID(ST_GeomFromText(%s), %s), 4269)), 3))::geometry(MultiPolygon, 4269))"
            )
            batch_size = 250
            for i in range(0, len(features), batch_size):
                batch = features[i : i + batch_size]
                execute_values(
                    cur,
                    sql,
                    [
                        (f.source, f.source_feature_id, f.state_code, f.district_name, f.source_url, f.wkt, f.source_srid)
                        for f in batch
                    ],
                    template=template,
                )
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load special-district boundaries into bronze (#2928).")
    parser.add_argument("--state", required=True, help="2-letter state code (supported: CO, TX, WA).")
    parser.add_argument("--zip-path", type=Path, default=None, help="Optional pre-downloaded ZIP path (CO).")
    parser.add_argument("--gcd-zip-path", type=Path, default=None, help="Optional TWDB GCD_Shapefiles.zip path (TX).")
    parser.add_argument(
        "--ra-sld-zip-path", type=Path, default=None, help="Optional TWDB RA_SLD_Shapefile.zip path (TX)."
    )
    parser.add_argument(
        "--wa-zip-dir",
        type=Path,
        default=None,
        help="Optional directory holding pre-downloaded WA DOR 2025 ZIPs (Fir2025.zip, etc.).",
    )
    parser.add_argument("--apply", action="store_true", help="Write polygons to bronze.bronze_special_district_boundary.")
    parser.add_argument("--dsn", default=os.getenv("LOCAL_DATABASE_URL") or os.getenv("OPEN_NAVIGATOR_DATABASE_URL"))
    args = parser.parse_args(argv)

    state = args.state.strip().upper()
    if state not in SUPPORTED_STATES:
        logger.error("State {} not supported yet (supported: {})", state, sorted(SUPPORTED_STATES))
        return 2

    features: list[BoundaryFeature] = []
    if state == "CO":
        if args.zip_path is not None:
            features = parse_co_dola_zip(args.zip_path)
        else:
            with tempfile.TemporaryDirectory(prefix="sd-bound-") as tmp:
                zip_file = download_zip(CO_DOLA_URL, Path(tmp) / "dlall.zip")
                features = parse_co_dola_zip(zip_file)
    elif state == "TX":
        with tempfile.TemporaryDirectory(prefix="sd-bound-tx-") as tmp:
            gcd_zip = args.gcd_zip_path or download_zip(TX_TWDB_GCD_URL, Path(tmp) / "GCD_Shapefiles.zip")
            ra_zip = args.ra_sld_zip_path or download_zip(TX_TWDB_RA_SLD_URL, Path(tmp) / "RA_SLD_Shapefile.zip")
            features = parse_tx_twdb_gcd_zip(gcd_zip) + parse_tx_twdb_ra_sld_zip(ra_zip)
    elif state == "WA":
        with tempfile.TemporaryDirectory(prefix="sd-bound-wa-") as tmp:
            for layer_code, filename, tmpl in WA_DOR_LAYERS:
                local_zip = (args.wa_zip_dir / filename) if args.wa_zip_dir else None
                if local_zip is not None and not local_zip.is_file():
                    continue
                zip_file = local_zip or download_zip(f"{WA_DOR_BASE_URL}/{filename}", Path(tmp) / filename)
                features.extend(
                    parse_wa_dor_layer_zip(
                        zip_file,
                        layer_code=layer_code,
                        filename=filename,
                        name_template=tmpl,
                    )
                )

    logger.info("{}: parsed {} active polygon feature(s)", state, len(features))
    if args.dsn:
        census_names = _load_census_names(args.dsn, state)
        matched, total = match_rate_against_census(features, census_names)
        pct = (100.0 * matched / total) if total else 0.0
        logger.info(
            "{}: exact normalized name match against {} Census special_districts rows: {}/{} ({:.1f}%)",
            state, len(census_names), matched, total, pct,
        )
    if args.apply:
        if not args.dsn:
            logger.error("--apply requires --dsn or LOCAL_DATABASE_URL.")
            return 2
        _upsert_bronze(args.dsn, features)
        logger.success("Upserted {} {} polygon(s) into bronze.bronze_special_district_boundary", len(features), state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
