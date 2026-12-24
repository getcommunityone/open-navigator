"""Each place's Library of Congress name heading, from Wikidata (P244) and id.loc.gov, into bronze (#4756).

The Library of Congress Name Authority File gives a place one established heading, such as "Courtland (Ala.)" or
"Riverside County (Calif.)". Libraries and the Internet Archive catalogue government documents under it (Democracy's
Library items carry "Riverside County (Calif.). Planning Department" as their creator), so holding the heading lets
us match those documents to our places.

Two steps, one place batch at a time, largest places first so a stopped run has done the ones that matter:

1. Wikidata: the Library of Congress ID(s) of up to 200 cached places per query (P244, deprecated statements left
   out), with the heading Wikidata quotes for it when it has one (qualifier P1810, rarely filled).
2. id.loc.gov: each new ID's record (``/authorities/names/<id>.madsrdf.json``); its ``authoritativeLabel`` is the
   heading. A 404 is recorded too, so an ID that no longer resolves isn't asked again every run.

Three tables, nothing ever removed:

- ``bronze_wikidata_place_loc_id``: one row per (item, ID) ever seen, with the time it was last seen.
- ``bronze_wikidata_place_loc_id_check``: one row per item asked about, with the time of the last answer.
- ``bronze_loc_name_authority``: one row per ID, with its heading, record types and the record's own node.

An ID is current when it was seen in the item's last answer (``stg_wikidata__place_loc_id``).

Polite use: identified as open-navigator, one request at a time, ``--delay`` seconds between Wikidata queries and
``--loc-delay`` between id.loc.gov records. A 429 that says how long to wait is waited out once; a second one, a
403, or a 429 with no time stops the run. Items and IDs answered in the last 30 days (``--skip-days``) aren't asked
again, so the next run goes on where a stopped one left off.

    python -m ingestion.wikidata.place_loc_names --dry-run
    python -m ingestion.wikidata.place_loc_names --limit 200
    python -m ingestion.wikidata.place_loc_names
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
from ingestion.wikidata.place_nicknames import census_code

SPARQL_URL = "https://query.wikidata.org/sparql"
WIKIDATA_API_URL = "https://www.wikidata.org/w/api.php"
LOC_BASE = "https://id.loc.gov/authorities/names/"
MADS = "http://www.loc.gov/mads/rdf/v1#"
BATCH = 200
API_BATCH = 50
DELAY = 5.0
LOC_DELAY = 1.0
#: Seconds to wait before asking again after a dropped connection (five in the 2026-12-24 run, one every two hours).
DROP_WAIT = 60.0
MAX_WAIT = 900.0
ERROR_BODY_SNIPPET = 240
ID_TABLE = "bronze.bronze_wikidata_place_loc_id"
CHECK_TABLE = "bronze.bronze_wikidata_place_loc_id_check"
LOC_TABLE = "bronze.bronze_loc_name_authority"
QID_RE = re.compile(r"^Q\d+$")
# Name authority IDs: a prefix of n, nb, no or nr, then digits (n79063894, nb2012003438, no2003060293).
LOC_ID_RE = re.compile(r"^n[a-z]?\d{6,12}$")

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {ID_TABLE} (
    wikidata_id text        NOT NULL,
    loc_id      text        NOT NULL,
    named_as    text,
    fetched_at  timestamptz NOT NULL,
    PRIMARY KEY (wikidata_id, loc_id)
);
CREATE TABLE IF NOT EXISTS {CHECK_TABLE} (
    wikidata_id       text        PRIMARY KEY,
    item_label        text,
    state_code        text,
    jurisdiction_type text,
    fips_code         text,
    id_count          integer     NOT NULL,
    fetched_at        timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS {LOC_TABLE} (
    loc_id       text        PRIMARY KEY,
    heading      text,
    record_types text[]      NOT NULL,
    http_status  integer     NOT NULL,
    raw          jsonb,
    fetched_at   timestamptz NOT NULL
)
"""

ID_SQL = f"""
INSERT INTO {ID_TABLE} (wikidata_id, loc_id, named_as, fetched_at)
VALUES (%s, %s, %s, %s)
ON CONFLICT (wikidata_id, loc_id) DO UPDATE SET named_as = EXCLUDED.named_as, fetched_at = EXCLUDED.fetched_at
"""

CHECK_SQL = f"""
INSERT INTO {CHECK_TABLE} (wikidata_id, item_label, state_code, jurisdiction_type, fips_code, id_count, fetched_at)
VALUES (%s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (wikidata_id) DO UPDATE SET
    item_label = EXCLUDED.item_label, state_code = EXCLUDED.state_code,
    jurisdiction_type = EXCLUDED.jurisdiction_type, fips_code = EXCLUDED.fips_code,
    id_count = EXCLUDED.id_count, fetched_at = EXCLUDED.fetched_at
"""

LOC_SQL = f"""
INSERT INTO {LOC_TABLE} (loc_id, heading, record_types, http_status, raw, fetched_at)
VALUES (%s, %s, %s, %s, %s, %s)
ON CONFLICT (loc_id) DO UPDATE SET
    heading = EXCLUDED.heading, record_types = EXCLUDED.record_types, http_status = EXCLUDED.http_status,
    raw = EXCLUDED.raw, fetched_at = EXCLUDED.fetched_at
"""


@dataclass(frozen=True)
class Place:
    wikidata_id: str
    item_label: str | None
    state_code: str | None
    jurisdiction_type: str | None
    fips_code: str | None
    population: int = 0


@dataclass(frozen=True)
class LocRecord:
    loc_id: str
    http_status: int
    heading: str | None
    record_types: tuple[str, ...]
    node: Mapping[str, Any] | None


def _int(value: Any) -> int:
    try:
        return int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return 0


def iter_cached_places(cache_dir: Path) -> Iterator[Place]:
    """One Place per cached Wikidata item (``<ST>/wikidata_enrichment_<type>.json``)."""
    for path in sorted(cache_dir.glob("*/wikidata_enrichment_*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        jtype = payload.get("jurisdiction_type") or path.stem.removeprefix(
            "wikidata_enrichment_"
        )
        for row in payload.get("rows") or []:
            qid = str(row.get("wikidata_id") or "").strip()
            if not QID_RE.match(qid):
                continue
            yield Place(
                qid,
                row.get("item_label") or None,
                path.parent.name.upper(),
                jtype,
                row.get("fips_code") or None,
                _int(row.get("population")),
            )


def places_to_ask(
    places: Iterable[Place],
    skip: set[str],
    limit: int | None = None,
    population: Mapping[str, int] | None = None,
) -> list[Place]:
    """One per item, the not-recently-asked ones, largest population first (then item id, so the order is stable).

    The Wikidata cache seldom holds a population, so ``population`` (Census geoid -> our own population) is used
    first, matched the way ``place_loc_name`` joins: 5 digits for a county, 7 for a city.
    """
    pop = population or {}

    def size(p: Place) -> int:
        return (
            pop.get(census_code(p.fips_code, p.jurisdiction_type) or "", 0)
            or p.population
        )

    unique = {p.wikidata_id: p for p in places if p.wikidata_id not in skip}
    ordered = sorted(unique.values(), key=lambda p: (-size(p), int(p.wikidata_id[1:])))
    return ordered[:limit] if limit else ordered


def population_by_geoid(conn: Any) -> dict[str, int]:
    """Our population for each county and municipality, keyed by Census geoid."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT geoid, max(population)::bigint FROM public.jurisdictions "
            "WHERE geoid IS NOT NULL AND population IS NOT NULL "
            "AND jurisdiction_category IN ('county', 'municipality') GROUP BY geoid"
        )
        out = {str(g): int(n) for g, n in cur.fetchall()}
    conn.commit()
    return out


def query_url(qids: Sequence[str]) -> str:
    """The query for the Library of Congress IDs of up to BATCH items, leaving out deprecated statements."""
    if len(qids) > BATCH:
        raise ValueError(f"at most {BATCH} items per query")
    if not all(QID_RE.match(q) for q in qids):
        raise ValueError("not a Wikidata item id")
    values = " ".join(f"wd:{q}" for q in qids)
    sparql = (
        "SELECT ?item ?loc ?namedAs WHERE { VALUES ?item { " + values + " } "
        "?item p:P244 ?st . ?st ps:P244 ?loc . ?st wikibase:rank ?rank . "
        "FILTER(?rank != wikibase:DeprecatedRank) OPTIONAL { ?st pq:P1810 ?namedAs . } }"
    )
    return f"{SPARQL_URL}?{urllib.parse.urlencode({'query': sparql, 'format': 'json'})}"


def parse_bindings(payload: Mapping[str, Any]) -> dict[str, dict[str, str | None]]:
    """Item id -> {Library of Congress ID: the heading Wikidata quotes, or None}. IDs that don't look like name
    authority IDs (a subject heading, a typo) are left out."""
    out: dict[str, dict[str, str | None]] = {}
    for b in (payload.get("results") or {}).get("bindings") or []:
        item = str((b.get("item") or {}).get("value") or "").rsplit("/", 1)[-1]
        loc = str((b.get("loc") or {}).get("value") or "").strip()
        named = (
            " ".join(str((b.get("namedAs") or {}).get("value") or "").split()) or None
        )
        if not (QID_RE.match(item) and LOC_ID_RE.match(loc)):
            continue
        ids = out.setdefault(item, {})
        if ids.get(loc) is None:
            ids[loc] = named
    return out


def api_url(qids: Sequence[str]) -> str:
    """MediaWiki Action API ``wbgetentities`` URL for up to ``API_BATCH`` items' claims (P244 + P1810)."""
    if len(qids) > API_BATCH:
        raise ValueError(f"at most {API_BATCH} items per wbgetentities request")
    if not all(QID_RE.match(q) for q in qids):
        raise ValueError("not a Wikidata item id")
    params = {
        "action": "wbgetentities",
        "ids": "|".join(qids),
        "props": "claims",
        "format": "json",
    }
    return f"{WIKIDATA_API_URL}?{urllib.parse.urlencode(params)}"


def parse_entities(payload: Mapping[str, Any]) -> dict[str, dict[str, str | None]]:
    """Parse ``wbgetentities`` JSON into ``{qid: {loc_id: named_as_or_none}}`` matching :func:`parse_bindings`."""
    out: dict[str, dict[str, str | None]] = {}
    entities = payload.get("entities") or {}
    if not isinstance(entities, Mapping):
        return out
    for qid, entity in entities.items():
        if not QID_RE.match(str(qid)) or not isinstance(entity, Mapping):
            continue
        claims = entity.get("claims") or {}
        if not isinstance(claims, Mapping):
            continue
        for stmt in claims.get("P244") or []:
            if not isinstance(stmt, Mapping) or stmt.get("rank") == "deprecated":
                continue
            mainsnak = stmt.get("mainsnak") or {}
            dv = mainsnak.get("datavalue") if isinstance(mainsnak, Mapping) else None
            loc = str(dv.get("value") or "").strip() if isinstance(dv, Mapping) else ""
            if not LOC_ID_RE.match(loc):
                continue
            named: str | None = None
            quals = stmt.get("qualifiers") or {}
            if isinstance(quals, Mapping):
                for q_snak in quals.get("P1810") or []:
                    qdv = (
                        q_snak.get("datavalue") if isinstance(q_snak, Mapping) else None
                    )
                    if isinstance(qdv, Mapping) and qdv.get("value"):
                        named = " ".join(str(qdv["value"]).split()) or None
                        if named:
                            break
            ids = out.setdefault(str(qid), {})
            if ids.get(loc) is None:
                ids[loc] = named
    return out


def loc_url(loc_id: str) -> str:
    if not LOC_ID_RE.match(loc_id):
        raise ValueError(f"not a name authority id: {loc_id!r}")
    return f"{LOC_BASE}{loc_id}.madsrdf.json"


def parse_loc_record(loc_id: str, payload: Any, http_status: int = 200) -> LocRecord:
    """The record's own node (its @id ends in /authorities/names/<id>), its heading and its MADS types."""
    node: Mapping[str, Any] | None = None
    if isinstance(payload, list):
        suffix = f"/authorities/names/{loc_id}"
        node = next(
            (
                n
                for n in payload
                if isinstance(n, Mapping) and str(n.get("@id", "")).endswith(suffix)
            ),
            None,
        )
    if node is None:
        return LocRecord(loc_id, http_status, None, (), None)
    labels = node.get(f"{MADS}authoritativeLabel") or []
    heading = next(
        (
            " ".join(str(x.get("@value") or "").split())
            for x in labels
            if isinstance(x, Mapping)
        ),
        None,
    )
    types = tuple(str(t).rsplit("#", 1)[-1] for t in node.get("@type") or [])
    return LocRecord(loc_id, http_status, heading or None, types, node)


def _error_snippet(exc: Any) -> str:
    """Read up to ``ERROR_BODY_SNIPPET`` chars of a single-line error body without failing."""
    try:
        raw = exc.read(ERROR_BODY_SNIPPET * 2)
    except Exception:  # noqa: BLE001 - diagnostics must never hide the HTTP status
        return ""
    text = raw.decode("utf-8", errors="replace") if isinstance(raw, (bytes, bytearray)) else str(raw)
    text = " ".join(text.split())
    return text[:ERROR_BODY_SNIPPET]


def _get_json(url: str, accept: str = "application/json", *, sleep: Callable[[float], None] = time.sleep) -> Any:
    """The answer as JSON.

    A connection that drops gets one more try after a pause. An answer never does, a 403 or 429 included.
    """
    import http.client
    import urllib.error

    try:
        return _get_json_once(url, accept)
    except urllib.error.HTTPError:
        raise
    except (http.client.HTTPException, OSError) as e:  # URLError, resets and timeouts are OSErrors
        host = urllib.parse.urlparse(url).netloc
        logger.warning("{} dropped the connection ({}); one more try in {:.0f}s", host, type(e).__name__, DROP_WAIT)
        sleep(DROP_WAIT)
        return _get_json_once(url, accept)


def _get_json_once(url: str, accept: str) -> Any:
    import urllib.error
    import urllib.request

    from core_lib.http.user_agent import USER_AGENT

    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": accept}
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raw_wait = e.headers.get("Retry-After") if e.headers else None
            wait = retry_after_seconds(raw_wait) if e.code == 429 else None
            host = urllib.parse.urlparse(url).netloc
            snippet = _error_snippet(e)
            logger.warning(
                "{} answered {} (Retry-After={!r}, body={!r})",
                host,
                e.code,
                raw_wait,
                snippet,
            )
            raise Blocked(f"{host} answered {e.code}", wait) from None
        raise


def _sparql_json(url: str) -> Any:
    return _get_json(url, "application/sparql-results+json")


class NotFound(Exception):
    """id.loc.gov has no record for the ID (404 or 410)."""

    def __init__(self, status: int) -> None:
        super().__init__(f"id.loc.gov answered {status}")
        self.status = status


def _loc_json(url: str) -> Any:
    import urllib.error

    try:
        return _get_json(url)
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            raise NotFound(e.code) from e
        raise


def resolve_ids(
    places: Sequence[Place],
    *,
    source: str = "sparql",
    batch_size: int | None = None,
    max_batches: int | None = None,
    get_json: Callable[[str], Any] | None = None,
    delay: float = DELAY,
    sleep: Callable[[float], None] = time.sleep,
    max_wait: float = MAX_WAIT,
) -> Iterator[tuple[list[Place], dict[str, dict[str, str | None]]]]:
    """Each batch of places with the IDs Wikidata holds for them (a place with none is missing from the dict).

    ``source='sparql'`` queries WDQS (up to ``BATCH`` = 200 items/call);
    ``source='api'`` queries MediaWiki's ``wbgetentities`` action API (up to ``API_BATCH`` = 50 items/call).
    """
    if source not in ("sparql", "api"):
        raise ValueError(f"unsupported source: {source!r}")
    limit = BATCH if source == "sparql" else API_BATCH
    size = limit if batch_size is None else batch_size
    if size < 1 or size > limit:
        raise ValueError(f"batch_size must be between 1 and {limit} for source={source!r}")
    fetcher = get_json or (_sparql_json if source == "sparql" else _get_json)
    build_url = query_url if source == "sparql" else api_url
    parser = parse_bindings if source == "sparql" else parse_entities
    for idx, i in enumerate(range(0, len(places), size)):
        if max_batches is not None and idx >= max_batches:
            break
        if i:
            sleep(delay)
        batch = list(places[i : i + size])
        payload = _ask(
            build_url([p.wikidata_id for p in batch]),
            get_json=fetcher,
            sleep=sleep,
            max_wait=max_wait,
        )
        yield batch, parser(payload)


def fetch_record(
    loc_id: str,
    *,
    get_json: Callable[[str], Any] = _loc_json,
    sleep: Callable[[float], None] = time.sleep,
    max_wait: float = MAX_WAIT,
) -> LocRecord:
    """One ID's record. A 404 or 410 comes back as a record with that status and no heading."""
    try:
        payload = _ask(
            loc_url(loc_id), get_json=get_json, sleep=sleep, max_wait=max_wait
        )
    except NotFound as e:
        return LocRecord(loc_id, e.status, None, (), None)
    return parse_loc_record(loc_id, payload)


def recently_checked(conn: Any, days: int) -> tuple[set[str], set[str]]:
    """Items and IDs answered within ``days`` days (all of them when days is 0: nothing is skipped)."""
    with conn.cursor() as cur:
        cur.execute(DDL)
        if days <= 0:
            conn.commit()
            return set(), set()
        cur.execute(
            f"SELECT wikidata_id FROM {CHECK_TABLE} WHERE fetched_at > now() - make_interval(days => %s)",
            (days,),
        )
        items = {str(r[0]) for r in cur.fetchall()}
        cur.execute(
            f"SELECT loc_id FROM {LOC_TABLE} WHERE fetched_at > now() - make_interval(days => %s)",
            (days,),
        )
        ids = {str(r[0]) for r in cur.fetchall()}
    conn.commit()
    return items, ids


def pending_ids(conn: Any, days: int) -> list[str]:
    """IDs already landed from Wikidata whose record wasn't read in ``days`` days (a stopped run's leftovers)."""
    with conn.cursor() as cur:
        cur.execute(DDL)
        cur.execute(
            f"SELECT DISTINCT i.loc_id FROM {ID_TABLE} i LEFT JOIN {LOC_TABLE} l USING (loc_id) "
            "WHERE l.loc_id IS NULL OR l.fetched_at <= now() - make_interval(days => %s) ORDER BY 1",
            (max(days, 0),),
        )
        out = [str(r[0]) for r in cur.fetchall()]
    conn.commit()
    return out


def save_ids(
    conn: Any,
    batch: Iterable[Place],
    found: Mapping[str, Mapping[str, str | None]],
    *,
    fetched_at: datetime,
) -> int:
    """Record each asked place's answer and the IDs in it, all stamped ``fetched_at``; returns IDs saved."""
    n = 0
    with conn.cursor() as cur:
        cur.execute(DDL)
        for p in batch:
            ids = found.get(p.wikidata_id, {})
            cur.execute(
                CHECK_SQL,
                (
                    p.wikidata_id,
                    p.item_label,
                    p.state_code,
                    p.jurisdiction_type,
                    p.fips_code,
                    len(ids),
                    fetched_at,
                ),
            )
            for loc_id, named_as in ids.items():
                cur.execute(ID_SQL, (p.wikidata_id, loc_id, named_as, fetched_at))
                n += 1
    conn.commit()
    return n


def save_record(conn: Any, rec: LocRecord, *, fetched_at: datetime) -> None:
    raw = json.dumps(rec.node, ensure_ascii=False) if rec.node is not None else None
    with conn.cursor() as cur:
        cur.execute(
            LOC_SQL,
            (
                rec.loc_id,
                rec.heading,
                list(rec.record_types),
                rec.http_status,
                raw,
                fetched_at,
            ),
        )
    conn.commit()


def read_records(
    conn: Any,
    loc_ids: Iterable[str],
    *,
    done: set[str],
    loc_delay: float,
    sleep: Callable[[float], None] = time.sleep,
    get_json: Callable[[str], Any] = _loc_json,
) -> int:
    """Read and save each ID not in ``done`` (adding it), one at a time with ``loc_delay`` between; returns count."""
    n = 0
    for loc_id in loc_ids:
        if loc_id in done:
            continue
        if n:
            sleep(loc_delay)
        rec = fetch_record(loc_id, get_json=get_json, sleep=sleep)
        save_record(conn, rec, fetched_at=datetime.now(UTC))
        done.add(loc_id)
        n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--cache-dir", default="", help=f"default: <repo>/{CACHE_DIR}")
    ap.add_argument(
        "--delay", type=float, default=DELAY, help="seconds between Wikidata queries"
    )
    ap.add_argument(
        "--loc-delay",
        type=float,
        default=LOC_DELAY,
        help="seconds between id.loc.gov records",
    )
    ap.add_argument(
        "--skip-days",
        type=int,
        default=30,
        help="skip items and IDs answered within this many days (0 = ask all)",
    )
    ap.add_argument(
        "--limit",
        type=int,
        default=None,
        help="ask about at most this many places (largest first)",
    )
    ap.add_argument(
        "--source",
        choices=("sparql", "api"),
        default="sparql",
        help="Wikidata endpoint: 'sparql' (WDQS, up to 200/call) or 'api' (wbgetentities, up to 50/call)",
    )
    ap.add_argument(
        "--batch-size",
        type=int,
        default=None,
        help=f"places per Wikidata request (default: {BATCH} for sparql, {API_BATCH} for api)",
    )
    ap.add_argument(
        "--max-batches",
        type=int,
        default=None,
        help="stop cleanly after at most this many Wikidata batches (resume later via --skip-days)",
    )
    ap.add_argument(
        "--dry-run", action="store_true", help="count the places; no query, no write"
    )
    args = ap.parse_args(argv)

    from core_lib.paths import repo_root

    from ingestion.pgutil import get_engine

    max_batch = BATCH if args.source == "sparql" else API_BATCH
    batch_size = max_batch if args.batch_size is None else args.batch_size
    if batch_size < 1 or batch_size > max_batch:
        ap.error(f"--batch-size must be between 1 and {max_batch} for --source {args.source}")
    if args.max_batches is not None and args.max_batches < 1:
        ap.error("--max-batches must be >= 1")

    cache = Path(args.cache_dir) if args.cache_dir else repo_root() / CACHE_DIR
    conn = get_engine().raw_connection()
    try:
        items_done, ids_done = recently_checked(conn, args.skip_days)
        places = places_to_ask(
            iter_cached_places(cache), items_done, args.limit, population_by_geoid(conn)
        )
        leftover = [i for i in pending_ids(conn, args.skip_days) if i not in ids_done]
        total_batches = -(-len(places) // batch_size)
        planned_batches = (
            min(total_batches, args.max_batches)
            if args.max_batches is not None
            else total_batches
        )
        logger.info(
            "{:,} places to ask about ({:,} of {:,} Wikidata {} queries, batch={}), {:,} IDs left from an earlier run",
            len(places),
            planned_batches,
            total_batches,
            args.source,
            batch_size,
            len(leftover),
        )
        if args.dry_run:
            return 0
        records = read_records(conn, leftover, done=ids_done, loc_delay=args.loc_delay)
        ids = with_id = 0
        for batch, found in resolve_ids(
            places,
            source=args.source,
            batch_size=batch_size,
            max_batches=args.max_batches,
            delay=args.delay,
        ):
            ids += save_ids(conn, batch, found, fetched_at=datetime.now(UTC))
            with_id += sum(1 for p in batch if found.get(p.wikidata_id))
            new = [loc for p in batch for loc in found.get(p.wikidata_id, {})]
            records += read_records(conn, new, done=ids_done, loc_delay=args.loc_delay)
            logger.info(
                "{:,} places with an ID so far, {:,} records read", with_id, records
            )
        logger.success(
            "{:,} IDs for {:,} places -> {}; {:,} records -> {}",
            ids,
            with_id,
            ID_TABLE,
            records,
            LOC_TABLE,
        )
        return 0
    except Blocked as e:
        wait = (
            "no wait time"
            if e.retry_after is None
            else f"asked to wait {e.retry_after:.0f}s"
        )
        logger.error("{} ({}): stopping; run again later", e, wait)
        return 3
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
