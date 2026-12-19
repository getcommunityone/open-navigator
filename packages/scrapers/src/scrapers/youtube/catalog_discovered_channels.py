#!/usr/bin/env python3
"""Resolve and catalog government YouTube channels found via Open Publica and LocalView (#4738).

Reads the coverage-gap PSV exports (``openpublica_youtube_channels.psv`` and
``localview_channels_not_in_catalog.psv``), resolves channel handles to canonical
``UC...`` channel IDs via the official YouTube Data API v3 (``YouTubeKeyPool``,
sequential calls, stops immediately on non-quota HTTP ``403``/``429``), applies
conservative non-government / junk screening, matches each channel to its
``gold.jurisdictions`` row, and inserts missing rows into
``bronze.bronze_events_channels`` (with ``discovery_method`` =
``openpublica_video`` or ``localview_catalog``) plus junk records into
``bronze.bronze_youtube_channel_classification``.

Dry-run by default; pass ``--apply`` to write to Postgres. Never overwrites an
existing ``bronze.bronze_events_channels`` row's ``discovery_method`` or
non-empty ``jurisdictions``, and never overwrites an existing
``bronze.bronze_youtube_channel_classification`` row.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from scrapers.youtube.youtube_api_keys import (
    YouTubeKeyPool,
    api_error_summary,
    is_quota_error,
)

USER_AGENT = "open-navigator/1.0 (civic research; https://github.com/getcommunityone/open-navigator)"
YT_API_BASE = "https://www.googleapis.com/youtube/v3"

DISCOVERY_OPENPUBLICA = "openpublica_video"
DISCOVERY_LOCALVIEW = "localview_catalog"

_YT_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
_STATE_ABBR_TO_NAME = {
    "AL": "Alabama",
    "AK": "Alaska",
    "AZ": "Arizona",
    "AR": "Arkansas",
    "CA": "California",
    "CO": "Colorado",
    "CT": "Connecticut",
    "DE": "Delaware",
    "FL": "Florida",
    "GA": "Georgia",
    "HI": "Hawaii",
    "ID": "Idaho",
    "IL": "Illinois",
    "IN": "Indiana",
    "IA": "Iowa",
    "KS": "Kansas",
    "KY": "Kentucky",
    "LA": "Louisiana",
    "ME": "Maine",
    "MD": "Maryland",
    "MA": "Massachusetts",
    "MI": "Michigan",
    "MN": "Minnesota",
    "MS": "Mississippi",
    "MO": "Missouri",
    "MT": "Montana",
    "NE": "Nebraska",
    "NV": "Nevada",
    "NH": "New Hampshire",
    "NJ": "New Jersey",
    "NM": "New Mexico",
    "NY": "New York",
    "NC": "North Carolina",
    "ND": "North Dakota",
    "OH": "Ohio",
    "OK": "Oklahoma",
    "OR": "Oregon",
    "PA": "Pennsylvania",
    "RI": "Rhode Island",
    "SC": "South Carolina",
    "SD": "South Dakota",
    "TN": "Tennessee",
    "TX": "Texas",
    "UT": "Utah",
    "VT": "Vermont",
    "VA": "Virginia",
    "WA": "Washington",
    "WV": "West Virginia",
    "WI": "Wisconsin",
    "WY": "Wyoming",
    "DC": "District of Columbia",
}
_STATE_NAME_TO_ABBR = {v.lower(): k for k, v in _STATE_ABBR_TO_NAME.items()}

_GOV_SIGNAL_RE = re.compile(
    r"\b("
    r"city|town|county|borough|village|township|municipality|municipal|"
    r"council|board of|aldermen|commissioners|supervisors|selectboard|"
    r"zoning board|clerk|government|official|public meeting|city hall|"
    r"peg|government access|community access television|community media center"
    r")\b",
    re.IGNORECASE,
)

_RADIO_SIGNAL_RE = re.compile(
    r"\b(classic rock|beach music|music radio|online .*radio|tune into listen|top 40|oldies|fm radio|am radio)\b",
    re.IGNORECASE,
)

_NEWSPAPER_TITLE_RE = re.compile(
    r"\b(sun|tribune|herald|gazette|chronicle|dispatch|observer|journal|newspaper|daily news|press-?gazette)\s*$",
    re.IGNORECASE,
)


class YouTubeStopError(RuntimeError):
    """Raised on HTTP 403/429 (non-quota) so callers stop immediately without hammering YouTube."""


@dataclass
class ChannelMeta:
    channel_id: str
    title: str
    custom_url: str | None = None
    description: str = ""
    video_count: int | None = None
    subscriber_count: int | None = None
    view_count: int | None = None


@dataclass
class JurisdictionRow:
    jurisdiction_id: str
    geoid: str | None
    state_code: str
    state_name: str
    name: str
    jurisdiction_type: str
    is_government: bool
    population: int | None = None

    def to_catalog_json(self) -> dict[str, Any]:
        return {
            "geoid": self.geoid,
            "state": self.state_name or _STATE_ABBR_TO_NAME.get(self.state_code, ""),
            "state_code": self.state_code,
            "jurisdiction_id": self.jurisdiction_id,
            "jurisdiction_name": self.name,
            "jurisdiction_type": self.jurisdiction_type,
        }


@dataclass
class CatalogAction:
    source: str
    discovery_method: str
    channel_id: str
    channel_url: str
    channel_title: str
    status: str  # add_gov | flag_junk | already_in_catalog | unmatched_place | unresolved
    is_government: bool | None = None
    flagged_as_junk: bool = False
    flag_reason: str | None = None
    in_localview: bool = False
    channel_type: str | None = None
    jurisdiction: dict[str, Any] | None = None
    place_label: str = ""
    video_count: int | None = None
    subscriber_count: int | None = None
    view_count: int | None = None
    channel_description: str = ""
    notes: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def normalize_place_name(text: str) -> str:
    """Normalize punctuation and Census suffixes for fallback matching (e.g. 'St Albans' == 'St. Albans')."""
    s = (text or "").lower().strip()
    s = re.sub(r"\s*\(balance\)", "", s)
    s = re.sub(r"\b(municipality|charter township|township|county|city|town|village|borough|city and)\b", "", s)
    s = re.sub(r"[.\-,]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def split_place_label(place: str) -> tuple[str, str, bool]:
    """Parse ``'Sacramento County, California'`` -> ``('Sacramento', 'CA', True)``."""
    raw = (place or "").strip()
    if "," not in raw:
        return raw, "", False
    name_part, state_part = raw.rsplit(",", 1)
    name = name_part.strip()
    st_raw = state_part.strip()
    state_code = st_raw.upper() if len(st_raw) == 2 else _STATE_NAME_TO_ABBR.get(st_raw.lower(), "")
    is_county = bool(re.search(r"\bcounty\b", name, re.IGNORECASE)) and "city-county" not in name.lower()
    if name.lower().endswith(" county") and "macon-bibb" not in name.lower():
        name_clean = re.sub(r"\s+county$", "", name, flags=re.IGNORECASE).strip()
    else:
        name_clean = name
    return name_clean, state_code, is_county


def extract_channel_ref(channel_url: str) -> tuple[str, str] | None:
    """Extract ``('id' | 'handle' | 'user' | 'custom', value)`` from a YouTube channel URL."""
    url = (channel_url or "").strip()
    if not url:
        return None
    if _YT_ID_RE.match(url):
        return ("id", url)
    parsed = urllib.parse.urlparse(url)
    path = (parsed.path or "").strip("/")
    m = re.match(r"^channel/(UC[A-Za-z0-9_-]{22})", path)
    if m:
        return ("id", m.group(1))
    if path.startswith("@"):
        return ("handle", path.split("/", 1)[0][1:])
    m = re.match(r"^user/([^/]+)", path)
    if m:
        return ("user", m.group(1))
    m = re.match(r"^c/([^/]+)", path)
    if m:
        return ("custom", m.group(1))
    return None


def parse_openpublica_psv(path: Path, *, include_in_catalog: bool = False) -> list[dict[str, str]]:
    """Load rows from ``openpublica_youtube_channels.psv``."""
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="|"))
    if include_in_catalog:
        return rows
    return [r for r in rows if (r.get("status") or "").strip().lower() == "new"]


def parse_localview_psv(path: Path) -> list[dict[str, str]]:
    """Load rows from ``localview_channels_not_in_catalog.psv``."""
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="|"))


def load_consolidated_aliases(path: Path) -> dict[tuple[str, str], str]:
    """Load ``(state_code, normalized_name) -> jurisdiction_id`` from ``consolidated_government_alias.csv``."""
    if not path.is_file():
        return {}
    out: dict[tuple[str, str], str] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            st = (row.get("state_code") or "").strip().upper()
            nm = (row.get("jurisdiction_name") or "").strip()
            jid = (row.get("jurisdiction_id") or "").strip()
            if st and nm and jid:
                out[(st, normalize_place_name(nm))] = jid
                out[(st, nm.lower())] = jid
    return out


def classify_non_government(meta: ChannelMeta) -> tuple[bool, bool, str | None]:
    """Conservative non-government / junk gate.

    Returns ``(is_government, is_junk, flag_reason)``.
    """
    title = (meta.title or "").strip()
    desc = (meta.description or "").strip()
    combined = f"{title}\n{desc}"
    has_gov_signal = bool(_GOV_SIGNAL_RE.search(combined))

    if meta.video_count == 0 and not has_gov_signal:
        return (
            False,
            True,
            "empty_non_government_channel: 0 public videos and no government title or description signal",
        )

    if _RADIO_SIGNAL_RE.search(combined) and not has_gov_signal:
        return (
            False,
            True,
            f"music_radio_station: channel '{title}' describes music/radio programming without government signals",
        )

    if _NEWSPAPER_TITLE_RE.search(title) and not has_gov_signal:
        return (
            False,
            True,
            f"local_newspaper: channel '{title}' matches a news publication title without government signals",
        )

    return (True, False, None)


def pick_jurisdiction(
    candidates: list[JurisdictionRow],
    *,
    target_name: str,
    target_state: str,
    is_county: bool = False,
    geoid: str | None = None,
    aliases: dict[tuple[str, str], str] | None = None,
) -> JurisdictionRow | None:
    """Deterministically pick the best ``gold.jurisdictions`` match for a place."""
    if not candidates:
        return None
    st = (target_state or "").strip().upper()
    state_rows = [c for c in candidates if c.state_code.upper() == st]
    if not state_rows:
        return None

    # 1. Explicit consolidated-government alias table.
    norm_target = normalize_place_name(target_name)
    if aliases:
        alias_jid = aliases.get((st, target_name.lower().strip())) or aliases.get((st, norm_target))
        if alias_jid:
            for c in state_rows:
                if c.jurisdiction_id == alias_jid:
                    return c

    # 2. Exact GEOID (LocalView st_fips).
    if geoid:
        g = geoid.strip()
        for c in state_rows:
            if c.geoid == g:
                return c

    # 3. Exact or normalized name match (preferring county for county labels, town/charter for township labels,
    #    else city/town/borough/village).
    is_township = bool(re.search(r"\btownship\b", target_name, re.IGNORECASE))

    def _rank(c: JurisdictionRow) -> tuple[int, int, int, int, int, int]:
        raw_lower = c.name.lower().strip()
        t_lower = target_name.lower().strip()
        c_norm = normalize_place_name(c.name)
        exact_raw = int(raw_lower == t_lower or (is_county and raw_lower == f"{t_lower} county"))
        exact_norm = int(c_norm == norm_target)
        charter_match = int(raw_lower == f"{norm_target} charter")
        if is_county:
            type_pref = 2 if c.jurisdiction_type == "county" else 0
        elif is_township:
            type_pref = 3 if (charter_match or c.jurisdiction_type in ("town", "township")) else 1 if c.jurisdiction_type == "city" else 0
        else:
            if c.jurisdiction_type == "city":
                type_pref = 3
            elif c.jurisdiction_type in ("town", "village", "borough", "municipality"):
                type_pref = 2
            elif c.jurisdiction_type == "county":
                type_pref = 1
            else:
                type_pref = 0
        return (
            int(exact_raw or exact_norm or charter_match),
            exact_raw,
            int(is_township and charter_match),
            int(c.is_government),
            type_pref,
            c.population if c.population is not None else -1,
        )

    matched = [
        c
        for c in state_rows
        if c.jurisdiction_type != "school_district"
        and (
            c.name.lower().strip() == target_name.lower().strip()
            or (is_county and c.name.lower().strip() == f"{target_name.lower().strip()} county")
            or normalize_place_name(c.name) == norm_target
            or c.name.lower().strip() == f"{norm_target} charter"
        )
    ]
    if not matched:
        return None
    matched.sort(key=_rank, reverse=True)
    return matched[0]


def _yt_get_json(url: str, *, key_pool: YouTubeKeyPool, timeout: int = 20) -> dict[str, Any]:
    """Perform one YouTube Data API v3 GET request; stop immediately on non-quota 403/429."""
    tried: set[str] = set()
    while True:
        api_key = key_pool.current()
        if api_key is None:
            key_pool.note_skipped(url.split("?", 1)[0])
            raise YouTubeStopError("No available YouTube Data API key (all keys missing or quota-exhausted)")
        key_name = key_pool.label(api_key)
        if key_name in tried:
            raise YouTubeStopError("No remaining YouTube Data API keys after quota rotation")
        tried.add(key_name)
        sep = "&" if "?" in url else "?"
        full_url = f"{url}{sep}key={urllib.parse.quote(api_key)}"
        req = urllib.request.Request(full_url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body_text = ""
            try:
                body_text = exc.read().decode("utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                body_text = ""
            payload: dict[str, Any] = {}
            try:
                payload = json.loads(body_text) if body_text else {}
            except json.JSONDecodeError:
                payload = {}
            if is_quota_error(payload) or is_quota_error(body_text):
                key_pool.mark_exhausted(api_key)
                continue
            summary = api_error_summary(payload) or f"HTTP {exc.code}"
            raise YouTubeStopError(f"YouTube API returned {exc.code} ({summary}); stopping immediately") from None


def _parse_channel_item(item: dict[str, Any]) -> ChannelMeta:
    sn = item.get("snippet") or {}
    st = item.get("statistics") or {}
    return ChannelMeta(
        channel_id=str(item["id"]),
        title=str(sn.get("title") or ""),
        custom_url=sn.get("customUrl"),
        description=str(sn.get("description") or "")[:500],
        video_count=int(st["videoCount"]) if st.get("videoCount") is not None else None,
        subscriber_count=int(st["subscriberCount"]) if st.get("subscriberCount") is not None else None,
        view_count=int(st["viewCount"]) if st.get("viewCount") is not None else None,
    )


def fetch_channels_api(
    refs: list[tuple[str, str]],
    *,
    key_pool: YouTubeKeyPool,
    sleep_seconds: float = 0.05,
) -> dict[tuple[str, str], ChannelMeta]:
    """Resolve YouTube channel refs via ``channels.list`` (batched for IDs, sequential for handles)."""
    out: dict[tuple[str, str], ChannelMeta] = {}
    id_refs = sorted({v for k, v in refs if k == "id"})
    for i in range(0, len(id_refs), 50):
        batch = id_refs[i : i + 50]
        qs = urllib.parse.urlencode({"part": "snippet,statistics", "id": ",".join(batch)})
        data = _yt_get_json(f"{YT_API_BASE}/channels?{qs}", key_pool=key_pool)
        for item in data.get("items") or []:
            meta = _parse_channel_item(item)
            out[("id", meta.channel_id)] = meta
        if sleep_seconds:
            time.sleep(sleep_seconds)

    for kind, value in sorted({(k, v) for k, v in refs if k != "id"}):
        param = "forHandle" if kind == "handle" else "forUsername" if kind == "user" else None
        if not param:
            continue
        qs = urllib.parse.urlencode({"part": "snippet,statistics", param: value})
        data = _yt_get_json(f"{YT_API_BASE}/channels?{qs}", key_pool=key_pool)
        items = data.get("items") or []
        if items:
            meta = _parse_channel_item(items[0])
            out[(kind, value)] = meta
            out[("id", meta.channel_id)] = meta
        if sleep_seconds:
            time.sleep(sleep_seconds)
    return out


def fetch_video_channels_api(
    video_ids: list[str],
    *,
    key_pool: YouTubeKeyPool,
    sleep_seconds: float = 0.05,
) -> dict[str, str]:
    """Map YouTube ``video_id`` -> ``channel_id`` via ``videos.list`` (50 IDs per call = 1 quota unit)."""
    out: dict[str, str] = {}
    unique = sorted({v.strip() for v in video_ids if v and v.strip()})
    for i in range(0, len(unique), 50):
        batch = unique[i : i + 50]
        qs = urllib.parse.urlencode({"part": "snippet", "id": ",".join(batch)})
        data = _yt_get_json(f"{YT_API_BASE}/videos?{qs}", key_pool=key_pool)
        for item in data.get("items") or []:
            sn = item.get("snippet") or {}
            cid = sn.get("channelId")
            if cid:
                out[str(item["id"])] = str(cid)
        if sleep_seconds:
            time.sleep(sleep_seconds)
    return out


def _load_env_files() -> None:
    candidates = [Path(".env"), Path("dbt_project/.env"), Path(__file__).resolve().parents[5] / ".env"]
    try:
        from core_lib.paths import repo_root

        candidates.append(repo_root(__file__) / ".env")
    except Exception as exc:  # noqa: BLE001 - outside the monorepo layout, stick with relative paths
        logger.debug("core_lib.paths.repo_root unavailable: {}", exc)
    override = (os.environ.get("OPEN_NAVIGATOR_ENV_FILE") or "").strip()
    if override:
        candidates.insert(0, Path(override).expanduser())
    seen: set[Path] = set()
    for env_path in candidates:
        resolved = env_path.resolve() if env_path.exists() else env_path
        if resolved in seen or not env_path.is_file():
            continue
        seen.add(resolved)
        for line in env_path.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if s and not s.startswith("#") and "=" in s:
                k, val = s.split("=", 1)
                os.environ.setdefault(k.strip(), val.strip().strip('"').strip("'"))


def _connect_pg(target: str):
    import psycopg2
    import yaml

    _load_env_files()
    profiles_path = Path.home() / ".dbt" / "profiles.yml"
    profiles = yaml.safe_load(profiles_path.read_text(encoding="utf-8"))
    cfg = next(iter(profiles.values()))["outputs"][target]

    def _resolve(v: Any) -> str:
        s = str(v)
        m = re.search(r"env_var\(['\"]([^'\"]+)['\"](?:,\s*['\"]([^'\"]*)['\"])?\)", s)
        if m:
            return os.environ.get(m.group(1), m.group(2) or "")
        return s

    return psycopg2.connect(
        host=_resolve(cfg["host"]),
        port=int(_resolve(cfg["port"])),
        dbname=_resolve(cfg["dbname"]),
        user=_resolve(cfg["user"]),
        password=_resolve(cfg["password"]),
    )


def _load_jurisdictions_for_states(cur, states: set[str]) -> list[JurisdictionRow]:
    if not states:
        return []
    cur.execute(
        """
        SELECT jurisdiction_id, geoid, state_code, state_name, name,
               jurisdiction_type, COALESCE(is_government, FALSE), population
        FROM gold.jurisdictions
        WHERE state_code = ANY(%s)
        """,
        (sorted(states),),
    )
    return [
        JurisdictionRow(
            jurisdiction_id=r[0],
            geoid=r[1],
            state_code=r[2],
            state_name=r[3] or _STATE_ABBR_TO_NAME.get(r[2], ""),
            name=r[4],
            jurisdiction_type=r[5] or "",
            is_government=bool(r[6]),
            population=int(r[7]) if r[7] is not None else None,
        )
        for r in cur.fetchall()
    ]


def _load_existing_catalog(cur, channel_ids: list[str]) -> set[str]:
    if not channel_ids:
        return set()
    cur.execute(
        "SELECT channel_id FROM bronze.bronze_events_channels WHERE channel_id = ANY(%s)",
        (sorted(set(channel_ids)),),
    )
    return {r[0] for r in cur.fetchall()}


def _load_localview_places(cur, channel_ids: list[str]) -> dict[str, tuple[str, str, str]]:
    """Map ``channel_id`` -> ``(state_code, jurisdiction_name, st_fips)`` from LocalView bronze rows."""
    if not channel_ids:
        return {}
    cur.execute(
        """
        SELECT lv.channel_id, b.state_code, b.jurisdiction_name, b.st_fips, count(*) AS n
        FROM intermediate.int_localview_youtube_video_channels lv
        JOIN bronze.bronze_events_localview b ON b.datasource_id = lv.video_id
        WHERE lv.channel_id = ANY(%s)
        GROUP BY 1, 2, 3, 4
        ORDER BY 1, 5 DESC
        """,
        (sorted(set(channel_ids)),),
    )
    out: dict[str, tuple[str, str, str]] = {}
    for cid, sc, nm, fips, _n in cur.fetchall():
        out.setdefault(cid, (sc or "", nm or "", fips or ""))
    return out


def upsert_actions(cur, actions: list[CatalogAction]) -> dict[str, int]:
    """Idempotently insert new catalog rows and junk classifications."""
    counts = {"catalog_inserted": 0, "catalog_skipped_existing": 0, "classification_inserted": 0}
    for act in actions:
        if act.status not in ("add_gov", "flag_junk"):
            continue
        cur.execute(
            """
            INSERT INTO bronze.bronze_events_channels (
                channel_id, channel_url, channel_title, channel_type,
                subscriber_count, video_count, view_count, channel_description,
                in_localview, discovery_method, discovery_date, confidence_score,
                jurisdictions, is_government, flagged_as_junk, flag_reason, notes
            )
            VALUES (
                %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, CURRENT_DATE, %s,
                %s::jsonb, %s, %s, %s, %s
            )
            ON CONFLICT (channel_id) DO NOTHING
            """,
            (
                act.channel_id,
                act.channel_url,
                act.channel_title,
                act.channel_type,
                act.subscriber_count,
                act.video_count,
                act.view_count,
                act.channel_description or None,
                act.in_localview,
                act.discovery_method,
                0.90 if act.status == "add_gov" else 0.10,
                json.dumps([act.jurisdiction] if (act.jurisdiction and act.status == "add_gov") else []),
                act.is_government,
                act.flagged_as_junk,
                act.flag_reason,
                act.notes,
            ),
        )
        if cur.rowcount == 1:
            counts["catalog_inserted"] += 1
        else:
            counts["catalog_skipped_existing"] += 1

        if act.status == "flag_junk":
            cur.execute(
                """
                INSERT INTO bronze.bronze_youtube_channel_classification (
                    channel_id, is_government, is_junk, flag_reason,
                    classification_method, confidence, classified_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, NOW())
                ON CONFLICT (channel_id) DO NOTHING
                """,
                (
                    act.channel_id,
                    False,
                    True,
                    act.flag_reason,
                    "heuristic",
                    0.90,
                ),
            )
            if cur.rowcount == 1:
                counts["classification_inserted"] += 1
    return counts


def _channel_meta_from_cache(cache_data: dict[str, Any]) -> dict[str, ChannelMeta]:
    by_id: dict[str, ChannelMeta] = {}
    for cid, d in (cache_data.get("localview") or {}).items():
        by_id[cid] = ChannelMeta(
            channel_id=cid,
            title=d.get("title") or "",
            custom_url=d.get("custom_url"),
            description=d.get("description") or "",
            video_count=d.get("video_count"),
            subscriber_count=d.get("subscriber_count"),
            view_count=d.get("view_count"),
        )
    for e in cache_data.get("openpublica") or []:
        d = e.get("channel") or {}
        if d.get("channel_id"):
            cid = d["channel_id"]
            by_id[cid] = ChannelMeta(
                channel_id=cid,
                title=d.get("title") or "",
                custom_url=d.get("custom_url"),
                description=d.get("description") or "",
                video_count=d.get("video_count"),
                subscriber_count=d.get("subscriber_count"),
                view_count=d.get("view_count"),
            )
    return by_id


def _op_handle_map_from_cache(cache_data: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for e in cache_data.get("openpublica") or []:
        url = (e.get("row") or {}).get("channel_url") or ""
        cid = (e.get("channel") or {}).get("channel_id") or ""
        if url and cid:
            out[url.strip()] = cid
    return out


_EXPLICIT_GOV_PLACE_RE = re.compile(
    r"^\s*(?:city|town|village|borough)\s+of\s+([A-Za-z][A-Za-z .'-]+?)(?:,\s*[A-Za-z]{2}\b|$|\s+(?:government|council|meetings?|tv|youtube))",
    re.IGNORECASE,
)
_EXPLICIT_TOWNSHIP_RE = re.compile(r"^\s*([A-Za-z][A-Za-z .'-]+?)\s+township\b", re.IGNORECASE)


def resolve_localview_target_from_title(
    title: str,
    lv_name: str,
    lv_geoid: str | None,
) -> tuple[str, str | None, bool]:
    """Catch LocalView ``st_fips`` mis-tags when a channel title names a different place.

    Example: LocalView filed ``City of Santa Clara`` under ``Santa Clarita`` (0669088)
    and ``Ypsilanti Township`` under ``Ypsilanti`` city (2689140). When the channel's
    own title explicitly states ``City/Town/Village/Borough of <X>`` or ``<X> Township``
    and disagrees with LocalView's label, drop the stale ``geoid`` and match on the
    title's stated name instead. Returns ``(target_name, geoid_or_none, overridden)``.
    """
    t = (title or "").strip()
    m_twp = _EXPLICIT_TOWNSHIP_RE.match(t)
    if m_twp and "township" not in (lv_name or "").lower():
        return (f"{m_twp.group(1).strip()} Township", None, True)
    m_gov = _EXPLICIT_GOV_PLACE_RE.match(t)
    if m_gov:
        stated = m_gov.group(1).strip()
        lv_norm = normalize_place_name(lv_name)
        stated_norm = normalize_place_name(stated)
        if stated_norm and lv_norm and stated_norm != lv_norm and not re.match(rf"^{re.escape(lv_norm)}\b", stated_norm):
            return (stated, None, True)
    return (lv_name, lv_geoid, False)


def _channel_type_for(jrow: JurisdictionRow) -> str:
    return "county" if jrow.jurisdiction_type == "county" else "municipal"


def build_plan(
    conn,
    *,
    openpublica_psv: Path | None,
    localview_psv: Path | None,
    resolve_remaining_openpublica: bool,
    aliases_csv: Path,
    resolved_cache: Path | None = None,
    remaining_cache: Path | None = None,
    lv_places_cache: Path | None = None,
) -> list[CatalogAction]:
    """Build the complete, auditable list of catalog actions without mutating the database."""
    _load_env_files()
    aliases = load_consolidated_aliases(aliases_csv)
    key_pool = YouTubeKeyPool.from_env()

    cache_data = json.loads(resolved_cache.read_text(encoding="utf-8")) if (resolved_cache and resolved_cache.is_file()) else {}
    meta_by_id = _channel_meta_from_cache(cache_data)
    op_url_to_id = _op_handle_map_from_cache(cache_data)

    op_rows = parse_openpublica_psv(openpublica_psv) if openpublica_psv else []
    lv_rows = parse_localview_psv(localview_psv) if localview_psv else []

    # Resolve any uncached channel metadata via YouTube Data API v3.
    missing_refs: list[tuple[str, str]] = []
    for r in op_rows:
        url = (r.get("channel_url") or "").strip()
        if url not in op_url_to_id:
            ref = extract_channel_ref(url)
            if ref:
                missing_refs.append(ref)
    for r in lv_rows:
        cid = (r.get("channel_id") or "").strip()
        if cid and cid not in meta_by_id:
            missing_refs.append(("id", cid))

    if missing_refs:
        logger.info("Resolving {} uncached channel refs via YouTube Data API v3", len(missing_refs))
        fetched = fetch_channels_api(missing_refs, key_pool=key_pool)
        for ref, meta in fetched.items():
            meta_by_id[meta.channel_id] = meta
        for r in op_rows:
            url = (r.get("channel_url") or "").strip()
            ref = extract_channel_ref(url)
            if ref and ref in fetched:
                op_url_to_id[url] = fetched[ref].channel_id

    # Optional: remaining Open Publica places not in the PSV.
    rem_entries: list[dict[str, Any]] = []
    if resolve_remaining_openpublica:
        if remaining_cache and remaining_cache.is_file():
            rem_entries = json.loads(remaining_cache.read_text(encoding="utf-8"))
        else:
            seen_norm = {normalize_place_name(r.get("place") or "") for r in (parse_openpublica_psv(openpublica_psv, include_in_catalog=True) if openpublica_psv else [])}
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT o.jurisdiction_id, j.name, j.state_code, j.state_name, j.geoid, j.jurisdiction_type,
                           (array_agg(DISTINCT o.video_id ORDER BY o.video_id))[1] AS sample_video_id,
                           count(*) AS yt_rows
                    FROM gold.meeting_openpublica o
                    JOIN gold.jurisdictions j ON j.jurisdiction_id = o.jurisdiction_id
                    WHERE o.video_id IS NOT NULL AND o.video_id ~ '^[A-Za-z0-9_-]{11}$'
                    GROUP BY 1, 2, 3, 4, 5, 6
                    ORDER BY 8 DESC
                    """
                )
                candidates = cur.fetchall()
            to_lookup = [
                {
                    "jurisdiction_id": r[0],
                    "name": r[1],
                    "state_code": r[2],
                    "state_name": r[3],
                    "geoid": r[4],
                    "jurisdiction_type": r[5],
                    "sample_video_id": r[6],
                    "yt_rows": r[7],
                }
                for r in candidates
                if normalize_place_name(f"{r[1]}, {r[3]}") not in seen_norm
            ]
            vid_to_cid = fetch_video_channels_api([m["sample_video_id"] for m in to_lookup], key_pool=key_pool)
            need_ch = [("id", cid) for cid in set(vid_to_cid.values()) if cid not in meta_by_id]
            if need_ch:
                fetched_ch = fetch_channels_api(need_ch, key_pool=key_pool)
                for meta in fetched_ch.values():
                    meta_by_id[meta.channel_id] = meta
            for m in to_lookup:
                cid = vid_to_cid.get(m["sample_video_id"])
                meta = meta_by_id.get(cid) if cid else None
                rem_entries.append({**m, "resolved": asdict(meta) if meta else None})

    # Collect LocalView place mappings.
    lv_ids = [(r.get("channel_id") or "").strip() for r in lv_rows if (r.get("channel_id") or "").strip()]
    lv_place_map: dict[str, tuple[str, str, str]] = {}
    if lv_places_cache and lv_places_cache.is_file():
        raw_lvp = json.loads(lv_places_cache.read_text(encoding="utf-8"))
        for cid, places in raw_lvp.items():
            if places:
                sc, nm, fips = places[0][0], places[0][1], places[0][2]
                lv_place_map[cid] = (sc, nm, fips)
    elif lv_ids:
        with conn.cursor() as cur:
            lv_place_map = _load_localview_places(cur, lv_ids)

    # Gather all states and all candidate channel IDs for a single Postgres read.
    states_needed: set[str] = set()
    all_channel_ids: list[str] = []
    for r in op_rows:
        _, st, _ = split_place_label(r.get("place") or "")
        if st:
            states_needed.add(st)
        cid = op_url_to_id.get((r.get("channel_url") or "").strip())
        if cid:
            all_channel_ids.append(cid)
    for cid in lv_ids:
        all_channel_ids.append(cid)
        if cid in lv_place_map and lv_place_map[cid][0]:
            states_needed.add(lv_place_map[cid][0].upper())
    for m in rem_entries:
        if m.get("state_code"):
            states_needed.add(m["state_code"].upper())
        res_ch = m.get("resolved") or {}
        if res_ch.get("channel_id"):
            all_channel_ids.append(res_ch["channel_id"])

    with conn.cursor() as cur:
        existing_ids = _load_existing_catalog(cur, all_channel_ids)
        jrows = _load_jurisdictions_for_states(cur, states_needed)

    actions: list[CatalogAction] = []
    seen_planned: set[str] = set()

    def _plan_one(
        *,
        source: str,
        discovery_method: str,
        meta: ChannelMeta,
        target_name: str,
        target_state: str,
        is_county: bool,
        geoid: str | None,
        in_localview: bool,
        place_label: str,
        explicit_jrow: JurisdictionRow | None = None,
    ) -> None:
        cid = meta.channel_id
        if cid in existing_ids or cid in seen_planned:
            actions.append(
                CatalogAction(
                    source=source,
                    discovery_method=discovery_method,
                    channel_id=cid,
                    channel_url=f"https://www.youtube.com/channel/{cid}",
                    channel_title=meta.title,
                    status="already_in_catalog",
                    in_localview=in_localview,
                    place_label=place_label,
                    video_count=meta.video_count,
                )
            )
            return

        is_gov, is_junk, reason = classify_non_government(meta)
        if is_junk:
            seen_planned.add(cid)
            actions.append(
                CatalogAction(
                    source=source,
                    discovery_method=discovery_method,
                    channel_id=cid,
                    channel_url=f"https://www.youtube.com/channel/{cid}",
                    channel_title=meta.title,
                    status="flag_junk",
                    is_government=False,
                    flagged_as_junk=True,
                    flag_reason=reason,
                    in_localview=in_localview,
                    place_label=place_label,
                    video_count=meta.video_count,
                    subscriber_count=meta.subscriber_count,
                    view_count=meta.view_count,
                    channel_description=meta.description,
                    notes=f"Flagged during #4738 ({source}) intake: {reason}",
                )
            )
            return

        jrow = explicit_jrow or pick_jurisdiction(
            jrows,
            target_name=target_name,
            target_state=target_state,
            is_county=is_county,
            geoid=geoid,
            aliases=aliases,
        )
        if jrow is None:
            actions.append(
                CatalogAction(
                    source=source,
                    discovery_method=discovery_method,
                    channel_id=cid,
                    channel_url=f"https://www.youtube.com/channel/{cid}",
                    channel_title=meta.title,
                    status="unmatched_place",
                    in_localview=in_localview,
                    place_label=place_label,
                    video_count=meta.video_count,
                )
            )
            return

        note = f"Added via #4738 ({source})"
        if "community media center" in (meta.description or "").lower():
            note += "; community media PEG channel (precedent: Town Meeting TV UCJkWMLSqRNKLoyUZQiNoAcQ)"

        seen_planned.add(cid)
        actions.append(
            CatalogAction(
                source=source,
                discovery_method=discovery_method,
                channel_id=cid,
                channel_url=f"https://www.youtube.com/channel/{cid}",
                channel_title=meta.title,
                status="add_gov",
                is_government=is_gov,
                flagged_as_junk=False,
                flag_reason=None,
                in_localview=in_localview,
                channel_type=_channel_type_for(jrow),
                jurisdiction=jrow.to_catalog_json(),
                place_label=place_label,
                video_count=meta.video_count,
                subscriber_count=meta.subscriber_count,
                view_count=meta.view_count,
                channel_description=meta.description,
                notes=note,
            )
        )

    for r in op_rows:
        place = (r.get("place") or "").strip()
        url = (r.get("channel_url") or "").strip()
        cid = op_url_to_id.get(url)
        meta = meta_by_id.get(cid) if cid else None
        if not meta:
            actions.append(
                CatalogAction(
                    source="openpublica_psv",
                    discovery_method=DISCOVERY_OPENPUBLICA,
                    channel_id=cid or "",
                    channel_url=url,
                    channel_title=(r.get("channel_name") or "").strip(),
                    status="unresolved",
                    place_label=place,
                )
            )
            continue
        tname, tstate, is_cty = split_place_label(place)
        _plan_one(
            source="openpublica_psv",
            discovery_method=DISCOVERY_OPENPUBLICA,
            meta=meta,
            target_name=tname,
            target_state=tstate,
            is_county=is_cty,
            geoid=None,
            in_localview=False,
            place_label=place,
        )

    for r in lv_rows:
        cid = (r.get("channel_id") or "").strip()
        meta = meta_by_id.get(cid)
        if not meta:
            actions.append(
                CatalogAction(
                    source="localview_psv",
                    discovery_method=DISCOVERY_LOCALVIEW,
                    channel_id=cid,
                    channel_url=f"https://www.youtube.com/channel/{cid}",
                    channel_title=(r.get("channel_title") or "").strip(),
                    status="unresolved",
                )
            )
            continue
        sc, nm, fips = lv_place_map.get(cid, ("", "", ""))
        tname, tgeoid, lv_overridden = resolve_localview_target_from_title(meta.title, nm, fips or None)
        if lv_overridden:
            logger.info(
                "LocalView title override for {}: '{}' -> '{}' (dropping mis-tagged st_fips={})",
                cid,
                nm,
                tname,
                fips,
            )
        is_cty = bool(re.search(r"\bcounty\b", tname, re.IGNORECASE))
        _plan_one(
            source="localview_psv",
            discovery_method=DISCOVERY_LOCALVIEW,
            meta=meta,
            target_name=tname,
            target_state=sc,
            is_county=is_cty,
            geoid=tgeoid,
            in_localview=True,
            place_label=f"{tname}, {sc}",
        )

    jby_id = {j.jurisdiction_id: j for j in jrows}
    for m in rem_entries:
        res_ch = m.get("resolved")
        place = f"{m['name']}, {m['state_code']}"
        if not res_ch:
            actions.append(
                CatalogAction(
                    source="openpublica_remaining",
                    discovery_method=DISCOVERY_OPENPUBLICA,
                    channel_id="",
                    channel_url="",
                    channel_title="",
                    status="unresolved",
                    place_label=place,
                    extra={"sample_video_id": m.get("sample_video_id")},
                )
            )
            continue
        meta = ChannelMeta(
            channel_id=res_ch["channel_id"],
            title=res_ch.get("title") or res_ch.get("channel_title") or "",
            custom_url=res_ch.get("custom_url"),
            description=res_ch.get("description") or "",
            video_count=res_ch.get("video_count"),
            subscriber_count=res_ch.get("subscriber_count"),
            view_count=res_ch.get("view_count"),
        )
        _plan_one(
            source="openpublica_remaining",
            discovery_method=DISCOVERY_OPENPUBLICA,
            meta=meta,
            target_name=m["name"],
            target_state=m["state_code"],
            is_county=m.get("jurisdiction_type") == "county",
            geoid=m.get("geoid"),
            in_localview=False,
            place_label=place,
            explicit_jrow=jby_id.get(m["jurisdiction_id"]),
        )

    return actions


def summarize_actions(actions: list[CatalogAction]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for a in actions:
        bucket = out.setdefault(a.source, {})
        bucket[a.status] = bucket.get(a.status, 0) + 1
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--openpublica-psv", type=Path, default=None)
    parser.add_argument("--localview-psv", type=Path, default=None)
    parser.add_argument("--resolve-remaining-openpublica", action="store_true")
    parser.add_argument(
        "--aliases-csv",
        type=Path,
        default=Path("dbt_project/seeds/consolidated_government_alias.csv"),
    )
    parser.add_argument("--resolved-cache", type=Path, default=None)
    parser.add_argument("--remaining-cache", type=Path, default=None)
    parser.add_argument("--lv-places-cache", type=Path, default=None)
    parser.add_argument("--target", choices=("dev", "prod"), default="dev")
    parser.add_argument("--apply", action="store_true", help="Write changes to Postgres (default: dry-run).")
    parser.add_argument("--report-json", type=Path, default=None)
    args = parser.parse_args(argv)

    if not (args.openpublica_psv or args.localview_psv or args.resolve_remaining_openpublica):
        parser.error("Provide at least one of --openpublica-psv, --localview-psv, or --resolve-remaining-openpublica")

    conn = _connect_pg(args.target)
    try:
        conn.autocommit = False
        actions = build_plan(
            conn,
            openpublica_psv=args.openpublica_psv,
            localview_psv=args.localview_psv,
            resolve_remaining_openpublica=args.resolve_remaining_openpublica,
            aliases_csv=args.aliases_csv,
            resolved_cache=args.resolved_cache,
            remaining_cache=args.remaining_cache,
            lv_places_cache=args.lv_places_cache,
        )
        summary = summarize_actions(actions)
        logger.info("Plan summary ({}): {}", "APPLY" if args.apply else "DRY-RUN", json.dumps(summary))

        if args.report_json:
            args.report_json.parent.mkdir(parents=True, exist_ok=True)
            args.report_json.write_text(
                json.dumps({"summary": summary, "actions": [asdict(a) for a in actions]}, indent=2),
                encoding="utf-8",
            )

        unmatched = [a for a in actions if a.status == "unmatched_place"]
        if unmatched:
            for a in unmatched:
                logger.warning("UNMATCHED PLACE: {} | {} | {}", a.source, a.channel_id, a.place_label)

        flagged = [a for a in actions if a.status == "flag_junk"]
        for a in flagged:
            logger.info("FLAG JUNK: {} | {} | {} | {}", a.source, a.channel_id, a.channel_title, a.flag_reason)

        if args.apply:
            with conn.cursor() as cur:
                result = upsert_actions(cur, actions)
            conn.commit()
            logger.info("Applied: {}", json.dumps(result))
        else:
            conn.rollback()
            logger.info("Dry-run complete; pass --apply to write changes.")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
