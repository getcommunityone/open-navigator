"""Where the YouTube catalog finds a place's channels (#2749).

``load_youtube_events_to_postgres --channel-source`` reads one of these:

- ``counties-scraped`` / ``municipalities-scraped``: the channel on the place's scraped row. When a single place
  (``--jurisdiction-id``) has none there, the loader falls back to its **stored** channels, so a place whose channel
  is known only from its videos is still crawled (204 of 381 places were skipped on 2026-12-09).
- ``stored``: the channels on the place's own stored videos (``bronze.bronze_event_youtube.channel_id``), leaving
  out channels **gated** by the classifier (``bronze_youtube_channel_classification``: ``is_junk`` true or
  ``is_government`` false, the same rule the served video feed applies) and channels stored under more than one
  place (a shared or mis-tagged channel would pull another place's uploads in).
- ``auto``: the union of the verified channels (``intermediate.int_events_channels``), the channel registry
  (``intermediate.int_events_channels_registry``, not flagged as junk) and the stored channels. Before #2749 it
  stopped at the first source that returned any rows.

``places_with_any_channel`` says which places have a channel from any source, so the per-place catalog can leave out
(and count) places with none.

Every function takes an open psycopg2 cursor whose rows are dicts (``RealDictCursor``). A relation that isn't in the
database (a fresh warehouse, a test) is treated as empty.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from typing import Any

from loguru import logger

CLASSIFICATION = "bronze.bronze_youtube_channel_classification"
CATALOG = "bronze.bronze_events_channels"
STORED = "bronze.bronze_event_youtube"
VERIFIED = "intermediate.int_events_channels"
REGISTRY = "intermediate.int_events_channels_registry"
SCRAPED = ("bronze.bronze_jurisdictions_counties_scraped", "bronze.bronze_jurisdictions_municipalities_scraped")

# The place key a stored video's jurisdiction_id resolves to: its trailing GEOID digits ('tuscaloosa_0177256',
# 'municipality_0177256' and 'c-AL-0177256' are one place), else the id itself.
_PLACE_KEY = "COALESCE(substring(BTRIM({col}) FROM '([0-9]+)$'), BTRIM({col}))"


def relation_exists(cur, name: str) -> bool:
    cur.execute("SELECT to_regclass(%s) IS NOT NULL AS ok", (name,))
    row = cur.fetchone()
    return bool(row and (row["ok"] if isinstance(row, dict) else row[0]))


def _geoid_of(jurisdiction_id: str) -> str | None:
    digits = ""
    for ch in reversed(jurisdiction_id.strip()):
        if not ch.isdigit():
            break
        digits = ch + digits
    return digits or None


def _excluded_channels_sql(cur) -> str:
    """SQL for the channel ids the stored source leaves out: stored under more than one place, or gated."""
    parts = [
        f"""
        SELECT channel_id FROM {STORED}
        WHERE channel_id IS NOT NULL AND BTRIM(channel_id) <> ''
          AND jurisdiction_id IS NOT NULL AND BTRIM(jurisdiction_id) <> '' AND jurisdiction_id <> 'unknown'
        GROUP BY channel_id
        HAVING COUNT(DISTINCT {_PLACE_KEY.format(col='jurisdiction_id')}) > 1
        """
    ]
    if relation_exists(cur, CLASSIFICATION):
        parts.append(f"SELECT channel_id FROM {CLASSIFICATION} WHERE is_junk IS TRUE OR is_government IS FALSE")
    return " UNION ".join(parts)


def excluded_channel_ids(cur) -> list[str]:
    """The channels the stored source leaves out (gated, or stored under more than one place).

    One scan of the video table: compute it once per run and pass it to ``stored_channel_rows`` (#2749 review).
    """
    if not relation_exists(cur, STORED):
        return []
    cur.execute(_excluded_channels_sql(cur))
    return sorted({(r["channel_id"] if isinstance(r, dict) else r[0]) for r in cur.fetchall()})


def stored_channel_rows(
    cur,
    states_filter: Sequence[str] | None = None,
    jurisdiction_id: str | None = None,
    *,
    jurisdiction_ids: Sequence[str] | None = None,
    excluded: Sequence[str] | None = None,
) -> list[dict[str, Any]]:
    """Places and their stored channels, shaped like the loader's other sources (one row per place).

    For named places (``jurisdiction_id`` or ``jurisdiction_ids``), a place's videos are matched by its id or by its
    GEOID under the legacy id forms (``municipality_<geoid>``, ``c-<ST>-<geoid>``), and each row carries the id asked
    for. Without names, each stored id that is a known jurisdiction is a place.
    """
    if not relation_exists(cur, STORED):
        return []
    names = [j.strip() for j in ([jurisdiction_id] if jurisdiction_id else list(jurisdiction_ids or [])) if j and j.strip()]
    if (jurisdiction_id is not None or jurisdiction_ids is not None) and not names:
        return []
    key = _PLACE_KEY.format(col="y.jurisdiction_id")
    params: list[Any] = []
    state_clause = ""
    if states_filter:
        state_clause = " AND y.state_code = ANY(%s)"
    if excluded is None:
        excluded = excluded_channel_ids(cur)
    excluded = list(excluded)
    leg_params: list[Any] = [excluded] + ([[s.upper() for s in states_filter]] if states_filter else [])
    channel_ok = f"""y.channel_id IS NOT NULL AND BTRIM(y.channel_id) <> ''
          AND NOT (y.channel_id = ANY(%s::text[])){state_clause}"""
    if names:
        geoids = [_geoid_of(n) for n in names]
        # Reduce the video table to its distinct place and channel rows first. Joined straight to the list, the
        # planner expects one row, picks a nested loop and compares every video with every place (#3825).
        matched = """
            SELECT w.jid, s.channel_id, s.channel_url, s.jurisdiction_name, s.state_code, s.state, s.jurisdiction_type
            FROM stored s JOIN want w ON s.stored_id = w.jid
            UNION
            SELECT w.jid, s.channel_id, s.channel_url, s.jurisdiction_name, s.state_code, s.state, s.jurisdiction_type
            FROM stored s JOIN want w ON s.place_key = w.geoid
        """
        params += [names, geoids] + leg_params
        head = f"""want(jid, geoid) AS (SELECT * FROM unnest(%s::text[], %s::text[])),
        stored AS MATERIALIZED (
            SELECT DISTINCT BTRIM(y.jurisdiction_id) AS stored_id, {key} AS place_key, y.channel_id, y.channel_url,
                y.jurisdiction_name, y.state_code, y.state, y.jurisdiction_type
            FROM {STORED} y
            WHERE {channel_ok}
        ),"""
    else:
        known = (
            "BTRIM(y.jurisdiction_id) IN (SELECT jurisdiction_id FROM intermediate.int_jurisdictions)"
            if relation_exists(cur, "intermediate.int_jurisdictions")
            else "y.jurisdiction_id IS NOT NULL AND y.jurisdiction_id <> 'unknown'"
        )
        matched = f"SELECT BTRIM(y.jurisdiction_id) AS jid, y.channel_id, y.channel_url, y.jurisdiction_name, y.state_code, y.state, y.jurisdiction_type FROM {STORED} y WHERE {known} AND {channel_ok}"
        params += leg_params
        head = ""
    query = f"""
        WITH {head}
        matched AS ({matched})
        SELECT
            m.jid AS jurisdiction_id,
            MAX(m.jurisdiction_name) AS jurisdiction_name,
            MAX(m.state_code) AS state_code,
            MAX(m.state) AS state,
            MAX(m.jurisdiction_type) AS jurisdiction_type,
            jsonb_agg(DISTINCT jsonb_build_object(
                'channel_id', m.channel_id,
                'channel_url', m.channel_url,
                'channel_title', m.jurisdiction_name,
                'channel_type', 'stored'
            )) AS youtube_channels,
            COUNT(DISTINCT m.channel_id) AS youtube_channel_count
        FROM matched m
        GROUP BY m.jid
        ORDER BY m.jid
    """
    cur.execute(query, params)
    return [dict(r) for r in cur.fetchall()]


def registry_channel_rows(
    cur,
    states_filter: Sequence[str] | None = None,
    jurisdiction_id: str | None = None,
) -> list[dict[str, Any]]:
    """Places and their channels from the channel registry, leaving out channels flagged as junk."""
    if not relation_exists(cur, REGISTRY):
        return []
    query = f"""
        SELECT
            r.jurisdiction_id,
            MAX(COALESCE(j.name, r.jurisdiction_id)) AS jurisdiction_name,
            MAX(r.state_code) AS state_code,
            MAX(r.state) AS state,
            MAX(j.jurisdiction_type::text) AS jurisdiction_type,
            jsonb_agg(DISTINCT jsonb_build_object(
                'channel_id', r.channel_id,
                'channel_url', r.channel_url,
                'channel_title', COALESCE(NULLIF(BTRIM(r.channel_title), ''), j.name),
                'channel_type', 'registry'
            )) AS youtube_channels,
            COUNT(DISTINCT r.channel_id) AS youtube_channel_count
        FROM {REGISTRY} r
        LEFT JOIN intermediate.int_jurisdictions j ON j.jurisdiction_id = r.jurisdiction_id
        WHERE r.channel_id IS NOT NULL AND BTRIM(r.channel_id) <> ''
          AND r.jurisdiction_id IS NOT NULL AND BTRIM(r.jurisdiction_id) <> ''
          AND r.flagged_as_junk IS NOT TRUE
    """
    params: list[Any] = []
    if states_filter:
        query += " AND r.state_code = ANY(%s)"
        params.append([s.upper() for s in states_filter])
    if jurisdiction_id:
        query += " AND r.jurisdiction_id = %s"
        params.append(jurisdiction_id.strip())
    query += " GROUP BY r.jurisdiction_id ORDER BY r.jurisdiction_id"
    cur.execute(query, params)
    return [dict(r) for r in cur.fetchall()]


def catalog_only_channel_rows(cur, states_filter: Sequence[str] | None = None) -> list[dict[str, Any]]:
    """Places and their cataloged channels that the other two sources can't see.

    Discover catalogs a channel when it finds it, but a channel with no recent upload that day stores no video, and
    ``stored_channel_rows`` leaves out special districts, which int_jurisdictions doesn't hold. Only channels tied to
    exactly one place count, and a name that was only guessed (``pattern_match``) doesn't. A channel whose stored
    videos name another place is left out, so its place never changes here.
    """
    if not relation_exists(cur, CATALOG):
        return []
    has_places = relation_exists(cur, "intermediate.int_jurisdictions")
    # LEFT: special districts aren't in int_jurisdictions, so theirs is the name saved with the channel.
    known = "LEFT JOIN intermediate.int_jurisdictions j ON j.jurisdiction_id = o.jid" if has_places else ""
    name = "COALESCE(j.name, o.name, o.jid)" if has_places else "COALESCE(o.name, o.jid)"
    # The catalog often leaves the type out; a special district's id says it, or it would be read as a city.
    kind = "COALESCE(o.kind, CASE WHEN STARTS_WITH(o.jid, 'special_district_') THEN 'special_district' END)"
    if has_places:
        kind = f"COALESCE(j.jurisdiction_type::text, {kind})"
    no_other_place = (
        f"""AND NOT EXISTS (SELECT 1 FROM {STORED} y WHERE y.channel_id = c.channel_id
                            AND y.jurisdiction_id IS DISTINCT FROM BTRIM(p.place ->> 'jurisdiction_id'))"""
        if relation_exists(cur, STORED)
        else ""
    )
    not_gated = (
        f"""AND NOT EXISTS (SELECT 1 FROM {CLASSIFICATION} k WHERE k.channel_id = c.channel_id
                            AND (k.is_junk IS TRUE OR k.is_government IS FALSE))"""
        if relation_exists(cur, CLASSIFICATION)
        else ""
    )
    state_clause = " WHERE UPPER(o.state_code) = ANY(%s)" if states_filter else ""
    query = f"""
        WITH tied AS (
            SELECT BTRIM(c.channel_id) AS channel_id, c.channel_url, c.channel_title,
                BTRIM(p.place ->> 'jurisdiction_id') AS jid, p.place ->> 'jurisdiction_name' AS name,
                p.place ->> 'state_code' AS state_code, p.place ->> 'state' AS state,
                p.place ->> 'jurisdiction_type' AS kind
            FROM {CATALOG} c
            CROSS JOIN LATERAL jsonb_array_elements(
                CASE WHEN jsonb_typeof(c.jurisdictions) = 'array' THEN c.jurisdictions ELSE '[]'::jsonb END
            ) AS p(place)
            WHERE c.channel_id IS NOT NULL AND BTRIM(c.channel_id) <> ''
              AND c.flagged_as_junk IS NOT TRUE
              AND COALESCE(c.discovery_method, '') <> 'pattern_match'
              AND BTRIM(COALESCE(p.place ->> 'jurisdiction_id', '')) <> ''
              {no_other_place}
              {not_gated}
        ),
        one_place AS (
            SELECT channel_id, MAX(channel_url) AS channel_url, MAX(channel_title) AS channel_title, MAX(jid) AS jid,
                MAX(name) AS name, MAX(state_code) AS state_code, MAX(state) AS state, MAX(kind) AS kind
            FROM tied
            GROUP BY channel_id
            HAVING COUNT(DISTINCT jid) = 1
        )
        SELECT
            o.jid AS jurisdiction_id,
            MAX({name}) AS jurisdiction_name,
            MAX(o.state_code) AS state_code,
            MAX(o.state) AS state,
            MAX({kind}) AS jurisdiction_type,
            jsonb_agg(DISTINCT jsonb_build_object(
                'channel_id', o.channel_id,
                'channel_url', o.channel_url,
                'channel_title', {name},
                'channel_type', 'catalog'
            )) AS youtube_channels,
            COUNT(DISTINCT o.channel_id) AS youtube_channel_count
        FROM one_place o
        {known}
        {state_clause}
        GROUP BY o.jid
        ORDER BY o.jid
    """
    cur.execute(query, [[s.upper() for s in states_filter]] if states_filter else [])
    return [dict(r) for r in cur.fetchall()]


def _channels(value: Any) -> list[dict[str, Any]]:
    if not value:
        return []
    if isinstance(value, str):
        value = json.loads(value)
    return [c for c in value if isinstance(c, dict) and (c.get("channel_id") or "").strip()]


def merge_channel_rows(*sources: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Union of per-place rows from several sources: one row per place, each channel once.

    The first source to name a place gives its name, state and type, and the first to name a channel gives that
    channel's url and title; later sources only add places and channels. Order: most channels first, then name.
    """
    by_place: dict[str, dict[str, Any]] = {}
    for rows in sources:
        for row in rows or []:
            jid = (row.get("jurisdiction_id") or "").strip()
            if not jid:
                continue
            place = by_place.get(jid)
            if place is None:
                place = {**row, "jurisdiction_id": jid, "youtube_channels": []}
                by_place[jid] = place
            seen = {c["channel_id"] for c in place["youtube_channels"]}
            for ch in _channels(row.get("youtube_channels")):
                if ch["channel_id"] not in seen:
                    place["youtube_channels"].append(ch)
                    seen.add(ch["channel_id"])
            for key in ("jurisdiction_name", "state_code", "state", "jurisdiction_type"):
                if not place.get(key) and row.get(key):
                    place[key] = row[key]
    out = [p for p in by_place.values() if p["youtube_channels"]]
    for p in out:
        p["youtube_channel_count"] = len(p["youtube_channels"])
    out.sort(key=lambda p: (-p["youtube_channel_count"], p.get("jurisdiction_name") or "", p["jurisdiction_id"]))
    return out


def places_with_any_channel(cur, jurisdiction_ids: Sequence[str]) -> set[str]:
    """The given places that have a channel from any catalog source (scraped row, verified, registry or stored)."""
    ids = sorted({(j or "").strip() for j in jurisdiction_ids if (j or "").strip()})
    if not ids:
        return set()
    found: set[str] = set()
    for table in SCRAPED:
        if relation_exists(cur, table):
            cur.execute(
                f"""SELECT DISTINCT jurisdiction_id FROM {table}
                    WHERE jurisdiction_id = ANY(%s) AND BTRIM(COALESCE(youtube_channel_url, '')) <> ''
                      AND COALESCE(youtube_channel_selection_method, '') <> 'pattern_match_unverified'""",
                (ids,),
            )
            found |= {r["jurisdiction_id"] for r in cur.fetchall()}
    if relation_exists(cur, VERIFIED):
        cur.execute(
            f"""SELECT DISTINCT jurisdiction_id FROM {VERIFIED}
                WHERE jurisdiction_id = ANY(%s) AND BTRIM(COALESCE(youtube_channel_id, '')) <> ''""",
            (ids,),
        )
        found |= {r["jurisdiction_id"] for r in cur.fetchall()}
    if relation_exists(cur, REGISTRY):
        cur.execute(
            f"""SELECT DISTINCT jurisdiction_id FROM {REGISTRY}
                WHERE jurisdiction_id = ANY(%s) AND BTRIM(COALESCE(channel_id, '')) <> ''
                  AND flagged_as_junk IS NOT TRUE""",
            (ids,),
        )
        found |= {r["jurisdiction_id"] for r in cur.fetchall()}
    rest = [j for j in ids if j not in found]
    excluded = excluded_channel_ids(cur) if rest else []
    if rest:
        found |= {r["jurisdiction_id"] for r in stored_channel_rows(cur, jurisdiction_ids=rest, excluded=excluded)}
    logger.debug("places with a channel: {} of {}", len(found), len(ids))
    return found
