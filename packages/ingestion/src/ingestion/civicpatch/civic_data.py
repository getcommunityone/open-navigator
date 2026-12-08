"""Load CivicPatch / CivicMirror Civic-Data (CC0) officeholders into bronze (#2480).

Source: a local clone of https://github.com/CivicMirror/Civic-Data (public domain, CC0), by default
``data/cache/civicpatch_civic_data``. Layout: ``data/us/<st>/<kind>/<tier>/<file>.yaml`` for the kinds
``memberships``, ``people``, ``organizations`` and ``jurisdictions``.

Three bronze tables are (re)loaded, each by upsert on its primary key, so a re-run refreshes rows in place and never
drops or truncates anything:

* ``bronze.bronze_officials_civicpatch_membership`` (PK ``membership_id``): one row per membership file.
* ``bronze.bronze_officials_civicpatch_person`` (PK ``person_id``): name, ``contact``, ``verification``, ``sources``.
* ``bronze.bronze_officials_civicpatch_organization`` (PK ``organization_id``): the body an official sits on, with its
  jurisdiction's OCD division, name, website, tier and state, so staging needs no YAML.

Run::

    python -m ingestion.civicpatch.civic_data --root data/cache/civicpatch_civic_data --dry-run
    python -m ingestion.civicpatch.civic_data --root data/cache/civicpatch_civic_data
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from loguru import logger

try:  # the C loader is ~10x faster on 150k files
    _Loader = yaml.CSafeLoader
except AttributeError:  # pragma: no cover
    _Loader = yaml.SafeLoader

_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_ROOT = _ROOT / "data" / "cache" / "civicpatch_civic_data"
BATCH = 2000

MEMBERSHIP_TABLE = "bronze.bronze_officials_civicpatch_membership"
PERSON_TABLE = "bronze.bronze_officials_civicpatch_person"
ORG_TABLE = "bronze.bronze_officials_civicpatch_organization"

DDL = [
    "create schema if not exists bronze",
    f"""create table if not exists {MEMBERSHIP_TABLE} (
        membership_id text primary key,
        person_id text,
        organization_id text,
        post_id text,
        role text,
        seat text,
        how_seated text,
        start_date text,
        end_date text,
        state_code text,
        tier text,
        sources jsonb,
        raw jsonb,
        file_path text,
        ingestion_date timestamptz not null default now()
    )""",
    f"""create table if not exists {PERSON_TABLE} (
        person_id text primary key,
        name text,
        contact jsonb,
        verification jsonb,
        sources jsonb,
        raw jsonb,
        file_path text,
        ingestion_date timestamptz not null default now()
    )""",
    f"""create table if not exists {ORG_TABLE} (
        organization_id text primary key,
        organization_name text,
        jurisdiction_id text,
        jurisdiction_name text,
        division_id text,
        jurisdiction_website text,
        tier text,
        state_code text,
        sources jsonb,
        file_path text,
        ingestion_date timestamptz not null default now()
    )""",
]

_STATE_RE = re.compile(r"/state:([a-z]{2})(?:/|$)")


def _text(v: Any) -> str | None:
    """YAML parses unquoted years and dates to int/date; keep the source text."""
    if v is None:
        return None
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    s = str(v).strip()
    return s or None


def _read(path: Path) -> dict | None:
    try:
        with path.open(encoding="utf-8") as fh:
            doc = yaml.load(fh, Loader=_Loader)
    except (
        yaml.YAMLError,
        OSError,
        UnicodeDecodeError,
    ) as err:  # malformed volunteer YAML must not stop the load
        logger.warning("Skipping unreadable {}: {}", path, err)
        return None
    return doc if isinstance(doc, dict) else None


def _walk(root: Path, kind: str) -> Iterator[tuple[str, str, Path]]:
    """Yield (state_code, tier, path) for every YAML of a kind under ``data/us``."""
    base = root / "data" / "us"
    for p in sorted(base.glob(f"*/{kind}/*/*.yaml")):
        yield p.parts[-4], p.parts[-2], p


def _json(v: Any) -> str:
    return json.dumps(v, default=str, ensure_ascii=False)


def parse_jurisdictions(root: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for _st, _tier, path in _walk(root, "jurisdictions"):
        d = _read(path)
        if d and d.get("id"):
            out[str(d["id"])] = d
    return out


def parse_organizations(root: Path, jurisdictions: dict[str, dict]) -> list[dict]:
    rows = []
    for st, tier, path in _walk(root, "organizations"):
        d = _read(path)
        if not d or not d.get("id"):
            continue
        jid = _text(d.get("jurisdiction_id"))
        j = jurisdictions.get(jid or "", {})
        m = _STATE_RE.search(jid or "")
        rows.append(
            {
                "organization_id": str(d["id"]),
                "organization_name": _text(d.get("name")),
                "jurisdiction_id": jid,
                "jurisdiction_name": _text(j.get("name")),
                "division_id": _text(j.get("division_id")),
                "jurisdiction_website": _text(j.get("website")),
                "tier": tier,
                "state_code": (m.group(1) if m else st).upper(),
                "sources": _json(d.get("sources") or []),
                "file_path": str(path.relative_to(root)),
            }
        )
    return rows


def parse_memberships(root: Path) -> list[dict]:
    rows = []
    for st, tier, path in _walk(root, "memberships"):
        d = _read(path)
        if not d:
            continue
        mid = _text(d.get("id")) or path.stem
        rows.append(
            {
                "membership_id": mid,
                "person_id": _text(d.get("person_id")),
                "organization_id": _text(d.get("organization_id")),
                "post_id": _text(d.get("post_id")),
                "role": _text(d.get("role")),
                "seat": _text(d.get("seat")),
                "how_seated": _text(d.get("how_seated")),
                "start_date": _text(d.get("start")),
                "end_date": _text(d.get("end")),
                "state_code": st.upper(),
                "tier": tier,
                "sources": _json(d.get("sources") or []),
                "raw": _json(d),
                "file_path": str(path.relative_to(root)),
            }
        )
    return rows


def parse_people(root: Path) -> list[dict]:
    rows = []
    for _st, _tier, path in _walk(root, "people"):
        d = _read(path)
        if not d or not d.get("id"):
            continue
        raw = {
            k: v for k, v in d.items() if k != "candidacies"
        }  # candidacies are large and unused here
        rows.append(
            {
                "person_id": str(d["id"]),
                "name": _text(d.get("name")),
                "contact": _json(d.get("contact") or {}),
                "verification": _json(d.get("verification") or {}),
                "sources": _json(d.get("sources") or []),
                "raw": _json(raw),
                "file_path": str(path.relative_to(root)),
            }
        )
    return rows


def _dedupe(rows: list[dict], key: str) -> list[dict]:
    """A key may appear in several tier folders; the last file wins (an upsert batch cannot repeat a key)."""
    return list({r[key]: r for r in rows}.values())


def upsert(conn, table: str, rows: list[dict], key: str) -> int:
    """Batch ``INSERT ... ON CONFLICT (key) DO UPDATE``; touches only this table."""
    from psycopg2.extras import execute_values

    if not rows:
        return 0
    cols = list(rows[0])
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols if c != key)
    sql = (
        f"insert into {table} ({', '.join(cols)}, ingestion_date) values %s "
        f"on conflict ({key}) do update set {updates}, ingestion_date = now()"
    )
    template = "(" + ", ".join(["%s"] * len(cols)) + ", now())"
    with conn.cursor() as cur:
        for i in range(0, len(rows), BATCH):
            chunk = rows[i : i + BATCH]
            execute_values(
                cur, sql, [tuple(r[c] for c in cols) for r in chunk], template=template
            )
    conn.commit()
    return len(rows)


def run(root: Path, dry_run: bool = False) -> dict[str, int]:
    if not (root / "data" / "us").is_dir():
        raise SystemExit(f"No data/us under {root}")
    jurisdictions = parse_jurisdictions(root)
    orgs = _dedupe(parse_organizations(root, jurisdictions), "organization_id")
    memberships = _dedupe(parse_memberships(root), "membership_id")
    people = _dedupe(parse_people(root), "person_id")
    counts = {
        "jurisdictions": len(jurisdictions),
        "organizations": len(orgs),
        "memberships": len(memberships),
        "people": len(people),
    }
    logger.info("Parsed {}", counts)
    if dry_run:
        logger.success("Dry run: nothing written")
        return counts

    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
        conn.commit()
        upsert(conn, ORG_TABLE, orgs, "organization_id")
        upsert(conn, PERSON_TABLE, people, "person_id")
        upsert(conn, MEMBERSHIP_TABLE, memberships, "membership_id")
    finally:
        conn.close()
    logger.success(
        "Loaded {:,} memberships, {:,} people, {:,} organizations",
        len(memberships),
        len(people),
        len(orgs),
    )
    return counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="Local clone of CivicMirror/Civic-Data",
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="Parse and count, write nothing"
    )
    args = ap.parse_args(argv)
    load_dotenv(_ROOT / ".env")
    run(args.root, args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())
