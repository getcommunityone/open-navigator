"""Find the Granicus and Legistar portals to read (#536).

1. **The #460 survey first.** ``bronze.bronze_jurisdiction_meeting_source`` (written by
   :mod:`scrapers.discovery.survey_meeting_sources`) lists the Granicus and Legistar
   portals of the governments around each data center site.
2. **Then known URL patterns.** For other governments (the surveyed ones without a
   Legistar portal first, then the most populous counties and cities in data center
   states), each candidate client slug (``dakota``, ``fultoncountyga``, the
   government's Granicus subdomain, ...) is checked two ways: the Web API must serve
   data for it, and the client's own calendar page must name the government and its
   state (:func:`scrapers.discovery.survey_meeting_sources.vendor_page_matches`). A
   slug that only answers the API is not counted: it could be another government.

Granicus and the other public-meeting vendors are read from the survey. A guessed
host is not probed: only a portal the government's own site linked is confirmed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable, Optional, Sequence
from urllib.parse import urlsplit

from loguru import logger

from scrapers.discovery.survey_meeting_sources import (
    LINK_TABLE,
    STATE_NAMES,
    Government,
    _core_name,
    names_government,
    vendor_page_matches,
    vendor_slugs,
)
from scrapers.platforms.http import PlatformFetchError, PoliteClient
from scrapers.platforms.legistar import client_is_configured
from scrapers.platforms.boardbook import PLATFORM as BOARDBOOK
from scrapers.platforms.boardbook import org_id as boardbook_org_id
from scrapers.platforms.boardbook import portal_name as boardbook_portal
from scrapers.platforms.eboard import PLATFORM as EBOARD
from scrapers.platforms.eboard import portal_name as eboard_portal
from scrapers.platforms.eboard import site_id as eboard_site_id
from scrapers.platforms.powerdms import PLATFORM as POWERDMS
from scrapers.platforms.powerdms import portal_name as powerdms_portal
from scrapers.platforms.powerdms import site_key as powerdms_site_key
from scrapers.platforms.public_portals import BOARD_NOTE
from scrapers.platforms.public_portals import READABLE as PUBLIC_PORTALS
from scrapers.platforms.public_video import READABLE as PUBLIC_VIDEO
from scrapers.platforms.public_video import vimeo_key
from scrapers.platforms.store import PORTAL_TABLE

SURVEY_TABLE = "bronze.bronze_jurisdiction_meeting_source"
LANDED_TABLE = "bronze.bronze_platform_meeting"

#: Platforms whose reader needs only the portal's key, so a landed meeting is enough to read the portal again (#5160).
LANDED_PLATFORMS: tuple[str, ...] = ("civicclerk", "granicus", "legistar", "primegov")


@dataclass
class PortalTarget:
    platform: str  # 'legistar' | 'granicus' | a public-portal platform
    portal: str  # Legistar client slug, or the portal host
    jurisdiction_id: Optional[str]
    state_code: Optional[str]
    found_via: str = "survey"
    data_center: bool = False
    granicus_host: Optional[str] = None  # for a Legistar client: the same government's Granicus host
    name: Optional[str] = None
    url: Optional[str] = None  # surveyed page, for vendors other than Legistar/Granicus
    # Set by due_targets (#5725): why the portal is due, and its portal row before this read.
    due_group: str | None = None
    held_status: str | None = None
    held_detail: str | None = None


# Explicitly registered public meeting portals not in the #460 data-center survey (#2011).
REGISTERED_PORTALS: tuple[PortalTarget, ...] = (
    PortalTarget(
        platform="civicclerk",
        portal="tuscaloosaal.portal.civicclerk.com",
        jurisdiction_id="tuscaloosa_0177256",
        state_code="AL",
        found_via="registered",
        data_center=False,
        url="https://tuscaloosaal.portal.civicclerk.com/",
    ),
    # The Clerk's official council and committee recordings, linked from chicityclerk.com.
    PortalTarget(
        platform="vimeo",
        portal="user100351763",
        jurisdiction_id="chicago_1714000",
        state_code="IL",
        found_via="registered",
        data_center=False,
        url="https://vimeo.com/user100351763",
    ),
    # The county's own site refuses the survey, so its agendas page can't give us this link (#538).
    PortalTarget(
        platform=POWERDMS,
        portal="public.powerdms.com/TuscaloosaAL",
        jurisdiction_id="tuscaloosa_01125",
        state_code="AL",
        found_via="registered",
        url="https://public.powerdms.com/TuscaloosaAL/tree",
    ),
)


def registered_targets(
    *,
    state_code: Optional[str] = None,
    platforms: Optional[Iterable[str]] = None,
) -> list[PortalTarget]:
    """Registered non-survey portals filtered by optional state and platform list (#2011)."""
    wanted_state = state_code.upper() if state_code else None
    wanted_platforms = {p.lower() for p in platforms} if platforms else None
    out: list[PortalTarget] = []
    for t in REGISTERED_PORTALS:
        if wanted_state and (t.state_code or "").upper() != wanted_state:
            continue
        if wanted_platforms and t.platform.lower() not in wanted_platforms:
            continue
        out.append(t)
    return out


def landed_targets(
    cur: Any,
    *,
    state_code: Optional[str] = None,
    platforms: Optional[Iterable[str]] = None,
) -> list[PortalTarget]:
    """Portals we already hold meetings from, however they were found (#5160).

    The website survey can't see a portal when the government's own site refuses it or doesn't link it, and a portal
    found by a URL pattern or a vendor sweep has no survey row. Without this they are read once and never again.
    A portal whose meetings carry more than one government goes to the one with the most. The caller drops those
    another list already names.
    """
    wanted = [p for p in LANDED_PLATFORMS if platforms is None or p in {x.lower() for x in platforms}]
    if not wanted:
        return []
    cur.execute(
        "SELECT DISTINCT ON (platform, portal) platform, portal, jurisdiction_id, state_code FROM ("
        f"SELECT platform, portal, jurisdiction_id, state_code, count(*) AS n FROM {LANDED_TABLE} "
        "WHERE platform = ANY(%s) AND jurisdiction_id IS NOT NULL GROUP BY 1, 2, 3, 4) g "
        "ORDER BY platform, portal, n DESC, jurisdiction_id",
        (wanted,),
    )
    return [
        PortalTarget(
            platform=platform,
            portal=portal,
            jurisdiction_id=jurisdiction_id,
            state_code=state,
            found_via="landed",
            url=f"https://{portal}/" if platform == "civicclerk" else None,
        )
        for platform, portal, jurisdiction_id, state in cur.fetchall()
        if state_code is None or (state or "").upper() == state_code.upper()
    ]


#: A portal that refused us (403, 429, bot check) is left alone this long before ``--missing-board`` asks once more.
REFUSED_WAIT_DAYS = 7
#: Recordings we hold, to read first the places where a board name helps most (#5716).
RECORDED_VIEW = "public.meeting_source_map"


def missing_board_targets(cur: Any, platform: str, *, state_code: str | None = None) -> list[PortalTarget]:
    """Known portals of ``platform`` holding meetings with no board, not yet read for board names (#5716).

    Places with the most recent recordings come first. A portal is left out once a read has written
    :data:`~scrapers.platforms.public_portals.BOARD_NOTE` on its row (so a stopped run resumes), when robots.txt
    disallows it, or for :data:`REFUSED_WAIT_DAYS` after it, or the same site with or without ``www.``, refused us. Each
    target keeps its portal row's page, government and ``found_via``.
    """
    cur.execute("SELECT to_regclass(%s)", (RECORDED_VIEW,))
    if (cur.fetchone() or (None,))[0] is not None:
        recorded = (
            f"SELECT jurisdiction_id, max(meeting_date) AS latest, count(*) AS n FROM {RECORDED_VIEW} "
            "WHERE is_recorded AND meeting_date <= current_date GROUP BY 1"
        )
    else:
        recorded = "SELECT NULL::text AS jurisdiction_id, NULL::date AS latest, 0 AS n WHERE false"
    cur.execute(
        f"WITH held AS (SELECT portal, count(*) AS meetings FROM {LANDED_TABLE} WHERE platform = %s "
        "GROUP BY portal HAVING count(*) FILTER (WHERE body_name IS NULL) > 0), "
        f"recorded AS ({recorded}) "
        "SELECT p.portal, p.portal_url, p.jurisdiction_id, p.state_code, p.found_via, p.data_center "
        "FROM held h JOIN bronze.bronze_platform_portal p ON p.platform = %s AND p.portal = h.portal "
        "LEFT JOIN recorded r ON r.jurisdiction_id = p.jurisdiction_id "
        "WHERE p.status <> 'robots_disallowed' AND strpos(coalesce(p.detail, ''), %s) = 0 "
        "AND NOT EXISTS (SELECT 1 FROM bronze.bronze_platform_portal b WHERE b.platform = p.platform "
        "AND b.status = 'blocked' AND b.checked_at > now() - make_interval(days => %s) "
        "AND regexp_replace(b.portal, '^www[.]', '') = regexp_replace(p.portal, '^www[.]', '')) "
        "ORDER BY r.latest DESC NULLS LAST, r.n DESC NULLS LAST, h.meetings DESC, p.portal",
        (platform, platform, BOARD_NOTE, REFUSED_WAIT_DAYS),
    )
    return [
        PortalTarget(
            platform=platform,
            portal=portal,
            jurisdiction_id=jurisdiction_id,
            state_code=state,
            found_via=found_via,
            data_center=data_center,
            url=url,
        )
        for portal, url, jurisdiction_id, state, found_via, data_center in cur.fetchall()
        if state_code is None or (state or "").upper() == state_code.upper()
    ]


@dataclass
class Candidate:
    """A government to probe by URL pattern."""

    government: Government
    data_center: bool = False
    extra_slugs: list[str] = field(default_factory=list)


def _host(url: str) -> str:
    return (urlsplit(url if "//" in url else "https://" + url).hostname or "").lower()


def legistar_client_from_url(url: str) -> Optional[str]:
    host = _host(url)
    if host.endswith(".legistar.com") and not host.startswith("webapi."):
        return host.split(".")[0]
    m = re.match(r"https?://webapi\.legistar\.com/v1/([^/?#]+)", url, re.I)
    return m.group(1).lower() if m else None


def survey_targets(rows: Iterable[dict[str, Any]]) -> list[PortalTarget]:
    """Portal targets from survey rows (``jurisdiction_id, state_code, platform, url, data_center_site_id``).

    One target per (platform, portal). A Legistar target carries the same government's
    Granicus host, so a Legistar event's Granicus clip id can become a video URL.
    """
    granicus_by_gov: dict[str, str] = {}
    rows = list(rows)
    for r in rows:
        if r["platform"] == "granicus":
            granicus_by_gov.setdefault(r["jurisdiction_id"], _host(r["url"]))
    targets: dict[tuple[str, str], PortalTarget] = {}
    for r in rows:
        dc = r.get("data_center_site_id") is not None
        if r["platform"] == "granicus":
            host = _host(r["url"])
            key = ("granicus", host)
        elif r["platform"] == "legistar":
            client = legistar_client_from_url(r["url"])
            if not client:
                continue
            key = ("legistar", client)
        elif r["platform"] in PUBLIC_VIDEO:
            key_id = vimeo_key(r["url"])
            if not key_id:
                continue
            key = (r["platform"], key_id)
        elif r["platform"] == POWERDMS:
            library = powerdms_site_key(r["url"])
            if not library:
                continue
            key = (POWERDMS, powerdms_portal(library))
        elif r["platform"] == BOARDBOOK:
            oid = boardbook_org_id(r["url"])
            if not oid:
                continue
            key = (BOARDBOOK, boardbook_portal(oid))
        elif r["platform"] == EBOARD:
            sid = eboard_site_id(r["url"])
            if not sid:
                continue
            key = (EBOARD, eboard_portal(sid))
        elif r["platform"] in PUBLIC_PORTALS:
            host = _host(r["url"])
            if not host:
                continue
            key = (r["platform"], host)
        else:
            continue
        if key in targets:
            targets[key].data_center = targets[key].data_center or dc
            continue
        targets[key] = PortalTarget(
            platform=key[0],
            portal=key[1],
            jurisdiction_id=r["jurisdiction_id"],
            state_code=r.get("state_code"),
            found_via="survey",
            data_center=dc,
            granicus_host=granicus_by_gov.get(r["jurisdiction_id"]) if key[0] == "legistar" else None,
            url=r["url"] if key[0] in PUBLIC_PORTALS or key[0] in PUBLIC_VIDEO or key[0] in (POWERDMS, BOARDBOOK, EBOARD) else None,
        )
    return sorted(targets.values(), key=lambda t: (t.platform, t.portal))


def candidate_slugs(c: Candidate) -> list[str]:
    seen: list[str] = []
    for slug in [*c.extra_slugs, *vendor_slugs(c.government)]:
        slug = slug.lower()
        if slug and slug not in seen:
            seen.append(slug)
    return seen


_HREF = re.compile(r"""href\s*=\s*["']https?://([^/"'?#:]+)""", re.I)
_VENDOR_HOSTS = ("legistar", "granicus", "microsoft", "google", "adobe", "telerik", "facebook", "twitter", "x.com")


def official_site_names_state(html: str, gov: Government) -> bool:
    """The page links the government's own website on a state-specific domain.

    Calendar pages often say "Fulton County - Meeting Calendar" without the state; their
    link home (``fultoncountyga.gov``, ``co.dakota.mn.us``) carries it.
    """
    core = re.sub(r"[^a-z0-9]", "", _core_name(gov).lower())
    st = gov.state_code.lower()
    if not core or not st:
        return False
    for host in {h.lower() for h in _HREF.findall(html)}:
        if any(v in host for v in _VENDOR_HOSTS) or core not in host.replace("-", ""):
            continue
        flat = host.replace("-", "")
        if re.search(rf"(^|\.){st}\.(us|gov)$", host) or re.search(rf"\.{st}\.us$", host):
            return True
        if re.search(rf"{core}(county|city|cityof|co|town|parish)?{st}\.", flat):
            return True
    return False


async def confirm_legistar(http: PoliteClient, slug: str, gov: Government) -> bool:
    """The Web API serves ``slug`` and its calendar page names this government and its state.

    The state can come from the page text, the slug (``abilenetx``) or the page's link to
    the government's own state-specific website.
    """
    if not await client_is_configured(http, slug):
        return False
    url = f"https://{slug}.legistar.com/Calendar.aspx"
    try:
        page = await http.get(url)
    except PlatformFetchError as exc:
        logger.info("legistar {}: API answers but the calendar page could not be read ({})", slug, exc.status)
        return False
    if vendor_page_matches(page.text, url, gov):
        return True
    text = re.sub(r"<[^>]+>", " ", page.text)
    return names_government(text, gov) and official_site_names_state(page.text, gov)


async def probe_legistar(
    http: PoliteClient,
    candidates: Sequence[Candidate],
    *,
    target: int,
    max_probes: int,
    skip_clients: Iterable[str] = (),
    granicus_hosts: Optional[dict[str, str]] = None,
) -> tuple[list[PortalTarget], int]:
    """Probe candidates in order until ``target`` portals are confirmed. Returns (targets, governments probed)."""
    found: list[PortalTarget] = []
    taken = {s.lower() for s in skip_clients}
    probed = 0
    for c in candidates:
        if len(found) >= target or probed >= max_probes:
            break
        probed += 1
        for slug in candidate_slugs(c):
            if slug in taken:
                continue
            if await confirm_legistar(http, slug, c.government):
                taken.add(slug)
                g = c.government
                found.append(
                    PortalTarget(
                        platform="legistar",
                        portal=slug,
                        jurisdiction_id=g.jurisdiction_id,
                        state_code=g.state_code,
                        found_via="url_pattern",
                        data_center=c.data_center,
                        granicus_host=(granicus_hosts or {}).get(g.jurisdiction_id),
                        name=g.name,
                    )
                )
                logger.success("legistar portal found by URL pattern: {} -> {} ({})", slug, g.name, g.state_code)
                break
    return found, probed


# --------------------------------------------------------------------------------
# Warehouse reads
# --------------------------------------------------------------------------------


def _gov(row: dict[str, Any]) -> Government:
    sc = str(row.get("state_code") or "").strip()
    return Government(
        jurisdiction_id=str(row["jurisdiction_id"]),
        geoid=row.get("geoid"),
        name=str(row.get("name") or ""),
        state_code=sc,
        state=str(row.get("state") or STATE_NAMES.get(sc, "")),
        # gold.jurisdictions says 'city' / 'town'; the survey's name matching says 'municipality'.
        jurisdiction_type="county" if row.get("jurisdiction_type") == "county" else "municipality",
    )


def load_survey_rows(cur: Any) -> list[dict[str, Any]]:
    cur.execute(
        f"SELECT jurisdiction_id, state_code, platform, url, data_center_site_id FROM {SURVEY_TABLE} "
        "WHERE platform IN ('granicus', 'legistar', 'civicclerk', 'civicplus_agenda_center', "
        "'escribe', 'swagit', 'civicweb', 'iqm2', 'primegov', 'novusagenda', 'cablecast', "
        "'municode_meetings', 'vimeo') ORDER BY jurisdiction_id, platform, url"
    )
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, r)) for r in cur.fetchall()]
    # PowerDMS holds policies as well as agendas, so the survey keeps only its agenda links, as page links (#4371).
    cur.execute("SELECT to_regclass(%s)", (LINK_TABLE,))
    if (cur.fetchone() or (None,))[0] is not None:
        cur.execute(
            f"SELECT jurisdiction_id, state_code, '{POWERDMS}' AS platform, url, NULL AS data_center_site_id "
            f"FROM {LINK_TABLE} WHERE kind = 'meeting_documents' AND url ILIKE 'https://public.powerdms.com/%%' "
            "ORDER BY jurisdiction_id, url", ()
        )
        rows += [dict(zip(cols, r)) for r in cur.fetchall()]
        cur.execute(
            f"SELECT jurisdiction_id, state_code, '{BOARDBOOK}' AS platform, url, NULL AS data_center_site_id "
            f"FROM {LINK_TABLE} WHERE kind = 'meeting_documents' AND url ILIKE 'https://meetings.boardbook.org/Public/%%' "
            "ORDER BY jurisdiction_id, url", ()
        )
        rows += [dict(zip(cols, r)) for r in cur.fetchall()]
        cur.execute(
            f"SELECT jurisdiction_id, state_code, '{EBOARD}' AS platform, url, NULL AS data_center_site_id "
            f"FROM {LINK_TABLE} WHERE kind = 'meeting_documents' AND url ILIKE 'https://%%eboardsolutions.com/%%' "
            "AND url NOT ILIKE '%%/SB_ePolicy/%%' AND url NOT ILIKE '%%/Policy/%%' "
            "ORDER BY jurisdiction_id, url", ()
        )
        rows += [dict(zip(cols, r)) for r in cur.fetchall()]
    return rows


def load_candidates(cur: Any, exclude_jurisdictions: Iterable[str], limit: int) -> list[Candidate]:
    """Surveyed data center governments without a Legistar portal, then populous governments in data center states."""
    exclude = sorted(set(exclude_jurisdictions))
    cur.execute(
        f"""
        WITH surveyed AS (
            SELECT jurisdiction_id,
                   bool_or(data_center_site_id IS NOT NULL) AS dc,
                   max(CASE WHEN platform = 'granicus' THEN split_part(split_part(url, '//', 2), '.', 1) END) AS granicus_slug
            FROM {SURVEY_TABLE} GROUP BY jurisdiction_id
        ),
        -- Epoch AI sites only, as before the registry import (#958); widening the crawl is #979.
        dc_states AS (SELECT DISTINCT state_code FROM public.data_center_site WHERE state_code IS NOT NULL AND source = 'epoch')
        SELECT j.jurisdiction_id, j.geoid, j.name, j.jurisdiction_type, j.state_code, j.state_name AS state,
               s.jurisdiction_id IS NOT NULL AS surveyed, coalesce(s.dc, false) AS dc, s.granicus_slug,
               j.population
        FROM gold.jurisdictions j
        LEFT JOIN surveyed s ON s.jurisdiction_id = j.jurisdiction_id
        WHERE j.jurisdiction_type IN ('county', 'city', 'town')
          AND (s.jurisdiction_id IS NOT NULL OR j.state_code IN (SELECT state_code FROM dc_states))
          AND NOT (j.jurisdiction_id = ANY(%s))
        ORDER BY (s.jurisdiction_id IS NOT NULL) DESC, j.population DESC NULLS LAST, j.jurisdiction_id
        LIMIT %s
        """,
        (exclude, limit),
    )
    cols = [d[0] for d in cur.description]
    out: list[Candidate] = []
    for r in (dict(zip(cols, row)) for row in cur.fetchall()):
        extra = [r["granicus_slug"]] if r.get("granicus_slug") else []
        out.append(Candidate(government=_gov(r), data_center=bool(r["dc"]), extra_slugs=extra))
    return out


# --------------------------------------------------------------------------------
# The nightly list (#5725)
# --------------------------------------------------------------------------------

#: The platforms ``--due`` reads. Left out of ``run.READABLE_PLATFORMS``: cablecast (no portal has ever listed a meeting).
#: novusagenda is dropped (#3237), and own_website and parentsquare have their own commands.
DUE_PLATFORMS: tuple[str, ...] = (
    "boardbook", "civicclerk", "civicplus_agenda_center", "civicweb", "eboard", "escribe", "granicus", "iqm2",
    "legistar", "municode_meetings", "powerdms", "primegov", "swagit", "vimeo",
)
#: Platforms neither ``--due`` nor the text read (``doctext``) asks for now. eBoard: every school board shares one host,
#: which answered one board with an Incapsula page on 2026-12-31. A person has to look first whether that was a bot check
#: (#5885); take it off this list when that issue is settled.
PAUSED_PLATFORMS: tuple[str, ...] = ("eboard",)
#: Vendors that serve every government from one host, the portal being "host/id": one site when it refuses us.
ONE_HOST_PLATFORMS: tuple[str, ...] = ("boardbook", "eboard", "powerdms")
#: Platforms whose portals are all read from one host (``run.target_host``), so one refusal ends the platform.
SHARED_HOST_PLATFORMS: tuple[str, ...] = (*ONE_HOST_PLATFORMS, "legistar", "primegov", "vimeo")
#: A portal is active with a meeting dated this many days back to this many days ahead.
ACTIVE_BACK_DAYS = 14
ACTIVE_AHEAD_DAYS = 7
#: The groups, in the order they are read once no portal has waited six nights.
DUE_GROUPS: tuple[str, ...] = ("week", "active", "quiet", "not_set_up", "refused")
#: How long ago a portal of each group must have been read to be due: every night, every third, every sixth (so a full or
#: missed night still leaves every portal read within a week), and 30 days for one with no public list for us or that
#: refused us. A few hours short of the full days, because a portal read late in one night has to be due when the night six
#: days later starts.
DUE_AFTER_HOURS: dict[str, int] = {
    "week": 20, "active": 68, "quiet": 6 * 24 - 4, "not_set_up": 30 * 24, "refused": 30 * 24,
}

# A CivicClerk tenant can be stored under two addresses (x.civicclerk.com and x.portal.civicclerk.com); its meetings are
# always under the second, so ``held_as`` is one per tenant. ``site`` is what a refusal closes: the same host with and
# without www.
_DUE_SQL = f"""
WITH p AS (
    SELECT platform, portal, portal_url, jurisdiction_id, state_code, found_via, data_center, status, detail,
           checked_at,
           CASE WHEN platform = 'civicclerk' THEN split_part(portal, '.', 1) || '.portal.civicclerk.com'
                ELSE portal END AS held_as,
           regexp_replace(CASE WHEN platform = ANY(%(one_host)s) THEN split_part(portal, '/', 1) ELSE portal END,
                          '^www[.]', '') AS site
    FROM {PORTAL_TABLE}
    WHERE platform = ANY(%(platforms)s)
),
one AS (
    SELECT DISTINCT ON (platform, held_as) p.*, max(checked_at) OVER (PARTITION BY platform, held_as) AS last_checked
    FROM p
    ORDER BY platform, held_as, (portal = held_as) DESC, checked_at DESC, portal
),
near AS (
    SELECT platform, portal AS held_as, bool_or(meeting_date >= current_date) AS this_week
    FROM {LANDED_TABLE}
    WHERE platform = ANY(%(platforms)s)
      AND meeting_date BETWEEN current_date - %(back)s AND current_date + %(ahead)s
    GROUP BY 1, 2
),
grouped AS (
    SELECT one.*,
           CASE WHEN one.status = 'blocked' THEN 'refused'
                WHEN one.status NOT IN ('ok', 'empty', 'error') THEN 'not_set_up'
                WHEN near.this_week THEN 'week'
                WHEN near.held_as IS NOT NULL THEN 'active'
                ELSE 'quiet' END AS due_group
    FROM one
    LEFT JOIN near ON near.platform = one.platform AND near.held_as = one.held_as
    WHERE one.status <> 'robots_disallowed'
)
SELECT g.platform, g.portal, g.portal_url, g.jurisdiction_id, g.state_code, g.found_via, g.data_center, g.status,
       g.detail, g.due_group
FROM grouped g
WHERE g.last_checked < now() - make_interval(hours => (%(hours)s)[array_position(%(groups)s, g.due_group)])
  AND NOT EXISTS (
      SELECT 1 FROM p b
      WHERE b.platform = g.platform AND b.site = g.site AND b.status = 'blocked'
        AND b.checked_at > now() - make_interval(hours => %(refused_hours)s)
  )
ORDER BY floor(extract(epoch FROM now() - g.last_checked) / 3600 / %(week_hours)s) DESC,
         array_position(%(groups)s, g.due_group), g.last_checked, g.platform, g.portal
"""


def _legistar_granicus_hosts(cur: Any) -> tuple[dict[str, str], dict[str, str]]:
    """The Granicus host of each Legistar client: the one its held videos play on, and by government for the rest."""
    cur.execute(
        f"SELECT portal, mode() WITHIN GROUP (ORDER BY split_part(split_part(video_url, '//', 2), '/', 1)) "
        f"FROM {LANDED_TABLE} WHERE platform = 'legistar' AND video_url_source = 'granicus_clip' GROUP BY portal"
    )
    by_client = dict(cur.fetchall())
    cur.execute(
        f"SELECT DISTINCT ON (jurisdiction_id) jurisdiction_id, portal FROM {PORTAL_TABLE} "
        "WHERE platform = 'granicus' AND jurisdiction_id IS NOT NULL "
        "ORDER BY jurisdiction_id, (status = 'ok') DESC, portal"
    )
    return by_client, dict(cur.fetchall())


def due_targets(
    cur: Any, *, platforms: Iterable[str] | None = None, state_code: str | None = None
) -> list[PortalTarget]:
    """The portals due for a read tonight, in the order to read them (#5725).

    - **week**: a portal with a meeting today or in the next 7 days, not read for 20 hours.
    - **active**: a portal with a meeting in the last 14 days, not read for 68 hours (every third night).
    - **quiet**: any other portal, not read for 140 hours (every sixth night).
    - **not_set_up**: the vendor has no public list for it (``not_configured``, ``token_required``); 30 days.
    - **refused**: not read for 30 days; no portal of a site is listed while the site, with or without ``www.``, refused
      us in the last 30 days.

    A portal whose last read failed (``error``) stays in the group its meetings put it in: one bad night on either side
    says nothing about the site. Portals unread for 140 hours come before every other, those unread for a multiple of that
    first, so however few a night can read, none is passed over for good. After that the groups come in this order, and
    within a group the one read longest ago. A portal robots.txt disallows is never listed, nor one of :data:`PAUSED_PLATFORMS`.
    Each target keeps its portal row's page, government and ``found_via``.
    """
    wanted = [p for p in DUE_PLATFORMS
              if p not in PAUSED_PLATFORMS and (platforms is None or p in {x.lower() for x in platforms})]
    if not wanted:
        return []
    cur.execute(
        _DUE_SQL,
        {
            "platforms": wanted,
            "one_host": list(ONE_HOST_PLATFORMS),
            "back": ACTIVE_BACK_DAYS,
            "ahead": ACTIVE_AHEAD_DAYS,
            "groups": list(DUE_GROUPS),
            "hours": [DUE_AFTER_HOURS[g] for g in DUE_GROUPS],
            "refused_hours": DUE_AFTER_HOURS["refused"],
            "week_hours": DUE_AFTER_HOURS["quiet"],
        },
    )
    rows = cur.fetchall()
    by_client, by_government = _legistar_granicus_hosts(cur) if any(r[0] == "legistar" for r in rows) else ({}, {})
    return [
        PortalTarget(
            platform=platform,
            portal=portal,
            jurisdiction_id=jurisdiction_id,
            state_code=state,
            found_via=found_via,
            data_center=data_center,
            granicus_host=(by_client.get(portal) or by_government.get(jurisdiction_id))
            if platform == "legistar" else None,
            url=url,
            due_group=group,
            held_status=status,
            held_detail=detail,
        )
        for platform, portal, url, jurisdiction_id, state, found_via, data_center, status, detail, group in rows
        if state_code is None or (state or "").upper() == state_code.upper()
    ]


def one_host_refused(cur: Any) -> list[str]:
    """The :data:`ONE_HOST_PLATFORMS` that ``due_targets`` leaves out whole, because one portal was refused (#5725)."""
    cur.execute(
        f"SELECT DISTINCT platform FROM {PORTAL_TABLE} WHERE platform = ANY(%s) AND status = 'blocked' "
        "AND checked_at > now() - make_interval(hours => %s) ORDER BY 1",
        ([p for p in ONE_HOST_PLATFORMS if p not in PAUSED_PLATFORMS], DUE_AFTER_HOURS["refused"]),
    )
    return [row[0] for row in cur.fetchall()]
