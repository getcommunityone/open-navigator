"""Each place's nicknames from Wikidata, with its item as the source, into bronze (#4212, #4496).

A town's front page and Our Town Weekly carry "Around [nickname]" under the title ("Around T-Town" for Tuscaloosa).
Two kinds of name come from Wikidata, never from a model: the nickname property P1449 (``name_kind`` 'nickname') and the
English "also known as" names (aliases, ``name_kind`` 'alias'). Aliases mix nicknames with forms that aren't ("City of
Tuscaloosa"); dbt leaves those out (stg_wikidata__place_nickname) and ranks the rest by how often the place's meetings
say them (place_nickname_mention). A person hides a joke or an insult in the ``place_nickname_hidden`` seed.

The places asked about: the cached Wikidata places (``data/cache/wikidata/<ST>/wikidata_enrichment_<type>.json``) whose
Census code matches a place with a weekly edition, so a run is a few small queries, not the whole country.

Two tables, nothing ever removed:

- ``bronze_wikidata_place_nickname``: one row per (item, name) ever seen, its kind, and the time it was last seen.
- ``bronze_wikidata_place_nickname_check``: one row per item asked about, with the time of the last answer and whether
  that answer included aliases (``asked_aliases``; places answered before #4496 are asked again).

A nickname is current when it was seen in the item's last answer (``stg_wikidata__place_nickname``), so one removed from
Wikidata drops out without a row being deleted.

Polite use: identified as open-navigator, one query of up to 200 items at a time to the Wikidata Query Service, with
``--delay`` seconds between them. A 429 that says how long to wait is waited out once; a second one, a 403, or a 429
with no time stops the run. Items answered in the last 30 days (``--skip-days``) aren't asked again, so the next run
goes on where a stopped one left off.

    python -m ingestion.wikidata.place_nicknames --dry-run
    python -m ingestion.wikidata.place_nicknames
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.wikidata.place_images import (
    CACHE_DIR,
    Blocked,
    _ask,
    retry_after_seconds,
)

SPARQL_URL = "https://query.wikidata.org/sparql"
BATCH = 200
DELAY = 5.0
MAX_WAIT = 900.0
TABLE = "bronze.bronze_wikidata_place_nickname"
CHECK_TABLE = "bronze.bronze_wikidata_place_nickname_check"
QID_RE = re.compile(r"^Q\d+$")

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    wikidata_id       text        NOT NULL,
    nickname          text        NOT NULL,
    item_label        text,
    state_code        text,
    jurisdiction_type text,
    fips_code         text,
    fetched_at        timestamptz NOT NULL,
    PRIMARY KEY (wikidata_id, nickname)
);
CREATE TABLE IF NOT EXISTS {CHECK_TABLE} (
    wikidata_id       text        PRIMARY KEY,
    item_label        text,
    state_code        text,
    jurisdiction_type text,
    fips_code         text,
    nickname_count    integer     NOT NULL,
    fetched_at        timestamptz NOT NULL
);
ALTER TABLE {TABLE} ADD COLUMN IF NOT EXISTS name_kind text NOT NULL DEFAULT 'nickname';
ALTER TABLE {CHECK_TABLE} ADD COLUMN IF NOT EXISTS asked_aliases boolean NOT NULL DEFAULT false
"""

NICK_SQL = f"""
INSERT INTO {TABLE} (wikidata_id, nickname, name_kind, item_label, state_code, jurisdiction_type, fips_code, fetched_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (wikidata_id, nickname) DO UPDATE SET
    name_kind = EXCLUDED.name_kind, item_label = EXCLUDED.item_label, state_code = EXCLUDED.state_code,
    jurisdiction_type = EXCLUDED.jurisdiction_type, fips_code = EXCLUDED.fips_code, fetched_at = EXCLUDED.fetched_at
"""

CHECK_SQL = f"""
INSERT INTO {CHECK_TABLE} (wikidata_id, item_label, state_code, jurisdiction_type, fips_code, nickname_count, fetched_at,
                           asked_aliases)
VALUES (%s, %s, %s, %s, %s, %s, %s, true)
ON CONFLICT (wikidata_id) DO UPDATE SET
    item_label = EXCLUDED.item_label, state_code = EXCLUDED.state_code,
    jurisdiction_type = EXCLUDED.jurisdiction_type, fips_code = EXCLUDED.fips_code,
    nickname_count = EXCLUDED.nickname_count, fetched_at = EXCLUDED.fetched_at, asked_aliases = true
"""


@dataclass(frozen=True)
class Place:
    wikidata_id: str
    item_label: str | None
    state_code: str | None
    jurisdiction_type: str | None
    fips_code: str | None


def census_code(fips_code: str | None, jurisdiction_type: str | None) -> str | None:
    """The geoid a place joins on, the same rule as stg_wikidata__place_image: 5 digits for a county, 7 for a city."""
    digits = re.sub(r"\D", "", fips_code or "")
    if jurisdiction_type == "county" and len(digits) == 5:
        return digits
    if jurisdiction_type == "city" and len(digits) == 7:
        return digits
    return None


def iter_cached_places(cache_dir: Path, geoids: set[str] | None = None) -> Iterator[Place]:
    """One Place per cached Wikidata item, only those whose Census code is in ``geoids`` when it is given."""
    for path in sorted(cache_dir.glob("*/wikidata_enrichment_*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        jtype = payload.get("jurisdiction_type") or path.stem.removeprefix("wikidata_enrichment_")
        for row in payload.get("rows") or []:
            qid = str(row.get("wikidata_id") or "").strip()
            if not QID_RE.match(qid):
                continue
            if geoids is not None and census_code(row.get("fips_code"), jtype) not in geoids:
                continue
            yield Place(qid, row.get("item_label") or None, path.parent.name.upper(), jtype, row.get("fips_code") or None)


def query_url(qids: Sequence[str]) -> str:
    """The query for the English nicknames (P1449, not deprecated) and aliases of up to BATCH items."""
    if len(qids) > BATCH:
        raise ValueError(f"at most {BATCH} items per query")
    if not all(QID_RE.match(q) for q in qids):
        raise ValueError("not a Wikidata item id")
    values = " ".join(f"wd:{q}" for q in qids)
    sparql = (
        "SELECT ?item ?nick ?kind WHERE { VALUES ?item { " + values + " } "
        "{ ?item p:P1449 ?st . ?st ps:P1449 ?nick . ?st wikibase:rank ?rank . "
        "FILTER(?rank != wikibase:DeprecatedRank) BIND('nickname' AS ?kind) } "
        "UNION { ?item skos:altLabel ?nick . BIND('alias' AS ?kind) } "
        "FILTER(LANG(?nick) = 'en') }"
    )
    return f"{SPARQL_URL}?{urllib.parse.urlencode({'query': sparql, 'format': 'json'})}"


KINDS = ("nickname", "alias")


def parse_bindings(payload: Mapping[str, Any]) -> dict[str, list[tuple[str, str]]]:
    """Item id -> its (name, kind) pairs, trimmed and de-duplicated in the order Wikidata gave them.

    A name that is both a P1449 nickname and an alias is kept once, as a nickname. A row with no kind is a nickname
    (the answer of a query from before aliases were asked).
    """
    out: dict[str, dict[str, str]] = {}
    for b in (payload.get("results") or {}).get("bindings") or []:
        item = str((b.get("item") or {}).get("value") or "").rsplit("/", 1)[-1]
        nick = " ".join(str((b.get("nick") or {}).get("value") or "").split())
        kind = str((b.get("kind") or {}).get("value") or "nickname")
        if not QID_RE.match(item) or not nick or kind not in KINDS:
            continue
        names = out.setdefault(item, {})
        if names.get(nick) != "nickname":
            names[nick] = kind
    return {item: list(names.items()) for item, names in out.items()}


def _get_json(url: str) -> Any:
    import urllib.error
    import urllib.request

    from core_lib.http.user_agent import USER_AGENT

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/sparql-results+json"})
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            wait = retry_after_seconds(e.headers.get("Retry-After")) if e.code == 429 else None
            raise Blocked(f"Wikidata answered {e.code}", wait) from e
        raise


def resolve(
    places: Sequence[Place],
    *,
    get_json: Callable[[str], Any] = _get_json,
    delay: float = DELAY,
    sleep: Callable[[float], None] = time.sleep,
    max_wait: float = MAX_WAIT,
) -> Iterator[tuple[list[Place], dict[str, list[tuple[str, str]]]]]:
    """Each batch of places with the names Wikidata holds for them (a place with none is missing from the dict)."""
    for i in range(0, len(places), BATCH):
        if i:
            sleep(delay)
        batch = list(places[i : i + BATCH])
        payload = _ask(query_url([p.wikidata_id for p in batch]), get_json=get_json, sleep=sleep, max_wait=max_wait)
        yield batch, parse_bindings(payload)


def recently_checked(conn: Any, days: int) -> set[str]:
    """Items answered within ``days`` days with aliases, so a run stopped by a 429 goes on where it left off."""
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(
            f"SELECT wikidata_id FROM {CHECK_TABLE} WHERE asked_aliases AND fetched_at > now() - make_interval(days => %s)",
            (days,),
        )
        out = {str(r[0]) for r in cur.fetchall()}
    conn.commit()
    return out


def edition_geoids(conn: Any) -> set[str]:
    """The Census codes of the places that have a weekly edition."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT DISTINCT j.geoid FROM public.jurisdictions j "
            "JOIN (SELECT DISTINCT jurisdiction_id FROM public.weekly_edition WHERE edition_kind = 'place') e "
            "USING (jurisdiction_id) WHERE j.geoid IS NOT NULL"
        )
        return {str(r[0]) for r in cur.fetchall()}


def save(
    conn: Any, batch: Iterable[Place], found: Mapping[str, list[tuple[str, str]]], *, fetched_at: datetime
) -> int:
    """Record each asked place's answer and the names in it, all stamped ``fetched_at``; returns names saved."""
    n = 0
    with conn.cursor() as cur:
        cur.execute(DDL)
        for p in batch:
            nicks = found.get(p.wikidata_id, [])
            meta = (p.item_label, p.state_code, p.jurisdiction_type, p.fips_code)
            cur.execute(CHECK_SQL, (p.wikidata_id, *meta, len(nicks), fetched_at))
            for nick, kind in nicks:
                cur.execute(NICK_SQL, (p.wikidata_id, nick, kind, *meta, fetched_at))
                n += 1
    conn.commit()
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--cache-dir", default="", help=f"default: <repo>/{CACHE_DIR}")
    ap.add_argument("--delay", type=float, default=DELAY, help="seconds between queries")
    ap.add_argument("--all-places", action="store_true", help="every cached place, not only those with a weekly edition")
    ap.add_argument("--skip-days", type=int, default=30, help="skip items answered within this many days (0 = ask all)")
    ap.add_argument("--dry-run", action="store_true", help="count the places; no query, no write")
    args = ap.parse_args(argv)

    from core_lib.paths import repo_root

    from ingestion.pgutil import get_engine

    cache = Path(args.cache_dir) if args.cache_dir else repo_root() / CACHE_DIR
    conn = get_engine().raw_connection()
    try:
        geoids = None if args.all_places else edition_geoids(conn)
        places = list({p.wikidata_id: p for p in iter_cached_places(cache, geoids)}.values())
        if args.skip_days > 0:
            done = recently_checked(conn, args.skip_days)
            places = [p for p in places if p.wikidata_id not in done]
        logger.info("{:,} places to ask about, {:,} queries", len(places), -(-len(places) // BATCH))
        if args.dry_run:
            return 0
        rows = with_nick = 0
        for batch, found in resolve(places, delay=args.delay):
            rows += save(conn, batch, found, fetched_at=datetime.now(UTC))
            with_nick += sum(1 for p in batch if found.get(p.wikidata_id))
        logger.success("{:,} names for {:,} places -> {}", rows, with_nick, TABLE)
        return 0
    except Blocked as e:
        logger.error("{}: stopping; run again later", e)
        return 3
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
