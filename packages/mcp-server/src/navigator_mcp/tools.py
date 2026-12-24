"""The tools, as plain functions over the CommunityOne Navigator API.

Names, arguments and output keys follow the Open Publica MCP server (``com.openpublica/civic-meetings``, v3.0.0) so a
client can switch servers without changes:

- governments: ``{count, governments: [{account_id, name, city, state, coordinates, categories}]}``;
- meetings: ``{count, page, meetings: [{meeting_id, title, date, government, category, category_tag, topics,
  video_url, source_url, thumbnail_url, page_url, duration_minutes, summary_preview}]}``.

``account_id`` / ``government`` carry our ``jurisdiction_id``; ``openpublica_government_id`` is added beside it.
``category`` is the body's name and ``category_tag`` our ``governing_body_id``. Fields CommunityOne Navigator does not hold
(Open Publica's semantic ranking, coordinates for every place) are null or explained in ``notes``: nothing is invented.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from mcp.server.mcpserver.exceptions import ToolError as MCPToolError

from navigator_mcp.api import SITE_BASE, APIError, NavigatorAPI
from navigator_mcp.documents import fetch_document_pages
from navigator_mcp.places import STATES, Place, PlaceResolver, openpublica_id

ATTRIBUTION = (
    "Data from CommunityOne Navigator (https://www.communityone.com). AI summaries and transcripts may "
    "contain errors; the government's official record is authoritative. Cite meetings by title and date with their "
    "page_url."
)
_MARK_RE = re.compile(r"</?mark>")
_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


@dataclass
class Ctx:
    api: NavigatorAPI
    places: PlaceResolver


class ToolError(MCPToolError, ValueError):
    """A bad argument or an unknown id: reported to the client as a tool error."""


# --- helpers -----------------------------------------------------------------------------------------------------


def _place(ctx: Ctx, government_id: str | None) -> Place:
    place = ctx.places.resolve(government_id or "")
    if not place:
        raise ToolError(
            f"Unknown government_id {government_id!r}. Use find_governments_by_name, or pass a jurisdiction_id "
            "(tuscaloosa_0177256), a Census GEOID (0177256) or an Open Publica id (tuscaloosa-alabama)."
        )
    return place


def _places(ctx: Ctx, government_id: str | None, government_ids: list[str] | None) -> list[Place]:
    if government_id and government_ids:
        raise ToolError("Pass government_id or government_ids, not both.")
    ids = government_ids or ([government_id] if government_id else [])
    if len(ids) > MAX_GOVERNMENTS:
        raise ToolError(f"At most {MAX_GOVERNMENTS} governments per call; split the question into several calls.")
    return [_place(ctx, g) for g in ids]


def _iso(value: str | None, name: str) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as err:
        raise ToolError(f"{name} must be YYYY-MM-DD") from err


def _in_range(d: str | None, start: date | None, end: date | None) -> bool:
    if not (start or end):
        return True
    try:
        day = date.fromisoformat((d or "")[:10])
    except ValueError:
        return False
    return (not start or day >= start) and (not end or day <= end)


def _plain(text: str | None) -> str:
    return _MARK_RE.sub("", text or "").strip()


def _place_filter(place: Place) -> dict[str, Any]:
    """state/city filters for list and search endpoints. The API matches ``city`` loosely (a substring of the city
    or the jurisdiction name), so every row is checked again with _belongs_to before it is credited to the place."""
    return {"state": place.state_code, "city": place.name}


def _belongs_to(place: Place, row: dict[str, Any]) -> bool:
    """True unless the row names a different jurisdiction. "Tuscaloosa" must not collect "North Tuscaloosa" or the
    county's meetings, and a county must not collect its cities'. Rows that name no jurisdiction are kept: they came
    back for this place's filter and carry nothing to check against."""
    names = {(row.get(k) or "").strip().lower() for k in ("jurisdiction", "jurisdiction_name", "city")} - {""}
    return not names or place.name.strip().lower() in names


# One call may name several governments; each costs a few API calls, so keep one request from stalling the server.
MAX_GOVERNMENTS = 10
# Pages of 100 read from /api/meetings for one answer, at most.
MAX_MEETING_PAGES = 5


def _place_meetings(
    ctx: Ctx, place: Place | None, params: dict[str, Any], want: int, since: date | None = None
) -> tuple[list[dict[str, Any]], bool]:
    """Recent /api/meetings items for ``place`` (newest first), reading pages of 100 until ``want`` items that belong
    to it are in hand, the dates pass ``since``, or the API has no more. Returns (items, complete): complete is False
    when the page cap stopped the read before the end."""
    out: list[dict[str, Any]] = []
    for n in range(MAX_MEETING_PAGES):
        body = ctx.api.get_json("/api/meetings", {**params, "sort": "recent", "limit": 100, "offset": n * 100}) or {}
        items = body.get("items") or []
        out.extend(i for i in items if not place or _belongs_to(place, i))
        total = (body.get("pagination") or {}).get("total") or 0
        oldest = min((i.get("date") or "9999")[:10] for i in items) if items else ""
        if len(items) < 100 or (n + 1) * 100 >= total:
            return out, True
        if len(out) >= want or (since and oldest and oldest < since.isoformat()):
            return out, True
    return out, False


def _body_for_tag(place: Place, category_tag: str | None) -> dict[str, Any] | None:
    if not category_tag:
        return None
    for b in place.bodies:
        if b.get("governing_body_id") == category_tag:
            return b
    raise ToolError(f"category_tag {category_tag!r} is not a body of {place.display_name}; see discover_meeting_vocabulary.")


def _title_matches_body(title: str | None, body: dict[str, Any]) -> bool:
    name = (body.get("body_name") or "").lower()
    return bool(name) and name in (title or "").lower()


def _government(place: Place, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    g = {
        "account_id": place.jurisdiction_id,
        "name": place.display_name,
        "city": None if place.is_county else place.name.lower(),
        "state": (place.state or "").lower() or None,
        "coordinates": None,
        "categories": [b.get("body_name") for b in place.bodies if b.get("body_name")],
        "jurisdiction_id": place.jurisdiction_id,
        "geoid": place.geoid,
        "state_code": place.state_code,
        "openpublica_government_id": place.openpublica_government_id,
        "page_url": f"{SITE_BASE}/jurisdiction/{place.jurisdiction_id}/meetings",
    }
    g.update(extra or {})
    return g


def _government_from_search_hit(ctx: Ctx, hit: dict[str, Any]) -> dict[str, Any] | None:
    md = hit.get("metadata") or {}
    geoid = md.get("geoid")
    place = ctx.places.by_canonical_id(geoid) if geoid else None
    if not place:
        return None
    return _government(place, {"type": md.get("type"), "population": md.get("population")})


def _meeting_row(item: dict[str, Any], place: Place | None, body: dict[str, Any] | None = None) -> dict[str, Any]:
    event_id = item.get("meeting_id") or item.get("event_meeting_id")
    video_id = item.get("video_id")
    meeting_id = str(event_id) if event_id else (f"video:{video_id}" if video_id else None)
    page = f"{SITE_BASE}/meetings/{event_id}" if event_id else (item.get("video_url") or None)
    return {
        "meeting_id": meeting_id,
        "title": item.get("title"),
        "date": item.get("date") or item.get("meeting_date"),
        "government": place.jurisdiction_id if place else None,
        "category": (body or {}).get("body_name") or item.get("body_name"),
        "category_tag": (body or {}).get("governing_body_id"),
        "topics": None,
        "video_url": item.get("video_url") or (f"https://www.youtube.com/watch?v={video_id}" if video_id else None),
        "source_url": item.get("video_url") or (f"https://www.youtube.com/watch?v={video_id}" if video_id else None),
        "thumbnail_url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg" if video_id else None,
        "page_url": page,
        "duration_minutes": None,
        "summary_preview": _plain(item.get("evidence")) or None,
        "decision_count": item.get("decision_count"),
    }


def _with_attribution(out: dict[str, Any], notes: list[str] | None = None) -> dict[str, Any]:
    if notes:
        out["notes"] = notes
    out["attribution"] = ATTRIBUTION
    return out


# --- government lookup ---------------------------------------------------------------------------------------------


def find_governments_by_name(ctx: Ctx, query: str, limit: int = 10) -> dict[str, Any]:
    if not query or not query.strip():
        raise ToolError("query is required")
    hits = ctx.places.search_jurisdictions(query.strip(), limit=limit)
    govs = [g for g in (_government_from_search_hit(ctx, h) for h in hits[:limit]) if g]
    return _with_attribution({"count": len(govs), "governments": govs})


def _governments_for_address(ctx: Ctx, address: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    state_code = STATE_CODE_BY_NAME_LOWER.get((address.get("state") or "").lower())
    names = [address.get(k) for k in ("city", "town", "village", "municipality", "county") if address.get(k)]
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for name in names:
        geoid = ctx.places.geoid_by_name(name, state_code) if state_code else None
        place = ctx.places.by_canonical_id(geoid) if geoid else None
        if place and place.jurisdiction_id not in seen:
            seen.add(place.jurisdiction_id)
            out.append(_government(place))
        if len(out) >= limit:
            break
    return out


STATE_CODE_BY_NAME_LOWER = {v.lower(): k for k, v in STATES.items()}


def find_governments_by_zip(ctx: Ctx, postal_code: str, limit: int = 10) -> dict[str, Any]:
    zip5 = (postal_code or "").strip()[:5]
    if not re.fullmatch(r"\d{5}", zip5):
        raise ToolError("postal_code must be a 5-digit US ZIP code")
    hits = ctx.api.get_json("/api/geocode/search", {"q": zip5, "limit": 1, "countrycodes": "us"}) or []
    if not hits:
        raise ToolError(f"ZIP {zip5} not found")
    hit = hits[0]
    govs = _governments_for_address(ctx, hit.get("address") or {}, limit)
    return _with_attribution(
        {
            "count": len(govs),
            "governments": govs,
            "resolved_location": {
                "postal_code": zip5,
                "place_name": (hit.get("address") or {}).get("city"),
                "state_name": (hit.get("address") or {}).get("state"),
                "coordinates": [float(hit["lon"]), float(hit["lat"])] if hit.get("lon") else None,
            },
        }
    )


def find_local_governments(ctx: Ctx, longitude: float, latitude: float, limit: int = 10) -> dict[str, Any]:
    if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
        raise ToolError("longitude must be -180..180 and latitude -90..90")
    hit = ctx.api.get_json("/api/geocode/reverse", {"lat": latitude, "lon": longitude}) or {}
    govs = _governments_for_address(ctx, hit.get("address") or {}, limit)
    return _with_attribution({"count": len(govs), "governments": govs})


def get_government_info(ctx: Ctx, government_id: str) -> dict[str, Any]:
    place = _place(ctx, government_id)
    bodies = [
        {
            "name": b.get("body_name"),
            "category_tag": b.get("governing_body_id"),
            "body_type": b.get("body_type"),
            "is_primary": b.get("is_primary"),
            "meeting_count": b.get("meeting_count"),
            "first_meeting_date": b.get("first_meeting_date"),
            "last_meeting_date": b.get("last_meeting_date"),
            "member_count": b.get("member_count"),
        }
        for b in place.bodies
    ]
    return _with_attribution({"government": _government(place, {"bodies": bodies})})


# --- meetings --------------------------------------------------------------------------------------------------------


def _topic_id(ctx: Ctx, place: Place | None, topic: str | None) -> int | None:
    if not topic:
        return None
    params = _place_filter(place) if place else {}
    rows = ctx.api.get_json("/api/topics", {"q": topic, **params}) or []
    want = topic.strip().lower()
    exact = [r for r in rows if (r.get("name") or "").lower() == want or (r.get("query_id") or "") == want]
    pick = (exact or rows or [None])[0]
    if not pick:
        raise ToolError(f"Unknown topic {topic!r}; see discover_meeting_vocabulary.")
    return pick.get("topic_id")


def list_recent_meetings(
    ctx: Ctx,
    government_id: str | None = None,
    category_tag: str | None = None,
    topic: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    limit: int = 10,
    page: int = 1,
) -> dict[str, Any]:
    limit = max(1, min(int(limit), 25))
    page = max(1, int(page))
    start, end = _iso(start_date, "start_date"), _iso(end_date, "end_date")
    place = _place(ctx, government_id) if government_id else None
    body = _body_for_tag(place, category_tag) if place else None
    if category_tag and not place:
        raise ToolError("category_tag needs a government_id")
    topic_id = _topic_id(ctx, place, topic)
    params: dict[str, Any] = {**(_place_filter(place) if place else {}), "topic_id": topic_id}
    # Rows are checked here (place, body, dates), so read enough for this page and one more row.
    items, complete = _place_meetings(ctx, place, params, want=page * limit + 1)
    matched = [
        _meeting_row(i, place, body)
        for i in items
        if _in_range(i.get("date"), start, end) and (not body or _title_matches_body(i.get("title"), body))
    ]
    rows = matched[(page - 1) * limit : page * limit]
    notes = []
    if not complete:
        notes.append(f"Read the {MAX_MEETING_PAGES * 100} most recent meetings; older ones are not listed here.")
    if body:
        notes.append(
            "category_tag filters meetings whose title names the body; meetings with a generic title can be missed."
        )
    out = {"count": len(rows), "page": page, "meetings": rows, "has_more": len(matched) > page * limit or not complete}
    return _with_attribution(out, notes)


def _meeting_detail(ctx: Ctx, meeting_id: str) -> tuple[dict[str, Any] | None, str | None]:
    """(event_meeting detail or None, video_id or None) for our meeting_id forms: '14313' or 'video:<id>'."""
    mid = (meeting_id or "").strip()
    if mid.startswith("video:"):
        vid = mid.split(":", 1)[1]
        if not _VIDEO_ID_RE.match(vid):
            raise ToolError("meeting_id 'video:<id>' takes a YouTube video id (letters, digits, - and _)")
        return None, vid
    if mid.isdigit():
        detail = ctx.api.get_json(f"/api/meeting/{mid}")
        if not detail:
            raise ToolError(f"Meeting {meeting_id} not found")
        return detail, detail.get("video_id")
    raise ToolError("meeting_id is a number (14313) or 'video:<YouTube id>', as list and search results give it")


def _transcript(ctx: Ctx, video_id: str | None) -> list[dict[str, Any]]:
    if not video_id:
        return []
    t = ctx.api.get_json(f"/api/meeting/{video_id}/transcript") or {}
    return [s for s in (t.get("segments") or []) if (s.get("text") or "").strip()]


def get_meeting(ctx: Ctx, meeting_id: str, include_transcript: bool = False) -> dict[str, Any]:
    detail, video_id = _meeting_detail(ctx, meeting_id)
    meeting: dict[str, Any] = {"meeting_id": meeting_id}
    if detail:
        state_code = detail.get("state_code")
        meeting.update(
            {
                "title": " ".join(x for x in (detail.get("jurisdiction_name"), detail.get("body_name")) if x),
                "date": detail.get("meeting_date"),
                "government_name": detail.get("jurisdiction_name"),
                "state_code": state_code,
                "category": detail.get("body_name"),
                "ocd_event_id": detail.get("c1_event_id"),
                "decisions": detail.get("decisions") or [],
                "financial_items": detail.get("financial_items") or [],
                "documents": detail.get("documents") or [],
                "page_url": f"{SITE_BASE}/meetings/{meeting_id}",
            }
        )
    if video_id:
        meeting["video_url"] = meeting["source_url"] = f"https://www.youtube.com/watch?v={video_id}"
    segments = _transcript(ctx, video_id) if include_transcript else []
    if include_transcript:
        text = " ".join(s["text"].strip() for s in segments)
        meeting["transcript"] = {"available": bool(segments), "text": text[:60_000], "truncated": len(text) > 60_000}
    return _with_attribution({"meeting": meeting})


def search_meeting_transcript(ctx: Ctx, meeting_id: str, query: str) -> dict[str, Any]:
    if not query or not query.strip():
        raise ToolError("query is required")
    _, video_id = _meeting_detail(ctx, meeting_id)
    segments = _transcript(ctx, video_id)
    words = [w for w in re.findall(r"\w+", query.lower()) if w]
    phrase = query.strip().strip('"').lower()
    hits = []
    for s in segments:
        text = s.get("text") or ""
        low = text.lower()
        if (query.strip().startswith('"') and phrase in low) or (words and all(w in low for w in words)):
            start = s.get("start")
            hits.append(
                {
                    "text": text.strip(),
                    "start_seconds": start,
                    "jump_url": f"https://www.youtube.com/watch?v={video_id}&t={int(start)}s" if start is not None else None,
                }
            )
        if len(hits) >= 20:
            break
    return _with_attribution(
        {"meeting_id": meeting_id, "transcript_available": bool(segments), "count": len(hits), "matches": hits}
    )


def _search(
    ctx: Ctx,
    query: str,
    types: str,
    places: list[Place],
    topic: str | None,
    limit: int,
    page: int,
) -> list[tuple[Place | None, dict[str, Any], dict[str, Any]]]:
    """(place, result, response pagination) for each place (or nationally), via /api/search."""
    targets: list[Place | None] = list(places) or [None]
    out = []
    for place in targets:
        params = {
            "q": query,
            "types": types,
            "limit": limit,
            "page": page,
            "topic_id": _topic_id(ctx, place, topic),
            **(_place_filter(place) if place else {}),
        }
        body = ctx.api.get_json("/api/search", params) or {}
        for t in types.split(","):
            for r in (body.get("results") or {}).get(t) or []:
                out.append((place, r, body.get("pagination") or {}))
    return out


def search_meeting_content(
    ctx: Ctx,
    query: str,
    government_id: str | None = None,
    government_ids: list[str] | None = None,
    category_tag: str | None = None,
    topic: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    source: str = "all",
    cursor: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    if not query or not query.strip() or len(query) > 160:
        raise ToolError("query must be 1-160 characters")
    if source not in ("all", "metadata", "transcripts"):
        raise ToolError("source is all, metadata or transcripts")
    limit = max(1, min(int(limit), 20))
    page = int(cursor) if cursor and cursor.isdigit() else 1
    start, end = _iso(start_date, "start_date"), _iso(end_date, "end_date")
    places = _places(ctx, government_id, government_ids)
    body = None
    if category_tag:
        if len(places) != 1:
            raise ToolError("category_tag needs exactly one government_id")
        body = _body_for_tag(places[0], category_tag)
    types = {"all": "meetings,meeting_documents", "metadata": "meetings", "transcripts": "meetings"}[source]
    rows: list[dict[str, Any]] = []
    has_more = False
    for place, r, pagination in _search(ctx, query.strip(), types, places, topic, limit, page):
        md = r.get("metadata") or {}
        if place and not _belongs_to(place, md):
            continue
        if not _in_range(md.get("date"), start, end):
            continue
        if body and not _title_matches_body(r.get("title"), body) and (md.get("body_name") or "") not in (
            body.get("body_name") or "",
        ):
            continue
        has_more = has_more or bool(pagination.get("has_next"))
        is_doc = r.get("type") == "meeting_document"
        mid = md.get("meeting_id") or md.get("event_meeting_id")
        rows.append(
            {
                "meeting_id": str(mid) if mid else (f"video:{md['video_id']}" if md.get("video_id") else None),
                "title": r.get("title"),
                "date": md.get("date"),
                "government": place.jurisdiction_id if place else None,
                "government_name": md.get("jurisdiction"),
                "state_code": md.get("state_code"),
                "category": md.get("body_name"),
                "page_url": f"{SITE_BASE}{r['url']}" if (r.get("url") or "").startswith("/") else r.get("url"),
                "search": {
                    "matched_in": "document" if is_doc else "meeting",
                    "document_type": md.get("document_type"),
                    "document_url": md.get("document_url"),
                    "preview": _plain(r.get("description"))[:480] or None,
                },
            }
        )
    rows = rows[:limit] if not places or len(places) == 1 else rows
    return _with_attribution(
        {
            "count": len(rows),
            "meetings": rows,
            "has_more": has_more,
            "next_cursor": str(page + 1) if has_more else None,
            "previous_cursor": str(page - 1) if page > 1 else None,
            "coverage": {"searched": ["titles", "AI meeting summaries", "decisions", "agenda and minutes text"]},
        }
    )


def search_meetings_semantic(
    ctx: Ctx,
    query: str,
    government_id: str | None = None,
    government_ids: list[str] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    category_tag: str | None = None,
    topic: str | None = None,
    match_type: str = "semantic",
    min_score: float | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    out = search_meeting_content(
        ctx, query[:160], government_id, government_ids, category_tag, topic, start_date, end_date, "metadata", None,
        min(int(limit), 20),
    )
    out["match_type"] = "keyword"
    out.setdefault("notes", []).append(
        "CommunityOne Navigator has no semantic index yet: this ran the relevance-ranked keyword search instead."
    )
    return out


# --- vocabulary, stats, coverage ---------------------------------------------------------------------------------


def discover_meeting_vocabulary(
    ctx: Ctx,
    government_id: str | None = None,
    government_ids: list[str] | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    topic_limit: int = 50,
) -> dict[str, Any]:
    topic_limit = max(1, min(int(topic_limit), 200))
    places = _places(ctx, government_id, government_ids)
    categories = [
        {
            "name": b.get("body_name"),
            "category_tag": b.get("governing_body_id"),
            "count": b.get("meeting_count"),
            "government": p.jurisdiction_id,
        }
        for p in places
        for b in p.bodies
    ]
    counts: Counter[str] = Counter()
    for p in places or [None]:
        for t in ctx.api.get_json("/api/topics", _place_filter(p) if p else {}) or []:
            if t.get("name"):
                counts[t["name"]] += int(t.get("meeting_count") or 0)
    topics = [{"topic": n, "count": c} for n, c in counts.most_common(topic_limit)]
    notes = []
    if start_date or end_date:
        notes.append("Counts cover all dates on file; date windows are not applied to vocabulary yet.")
    return _with_attribution({"categories": categories, "topics": topics}, notes)


def get_government_stats(ctx: Ctx, government_id: str, days: int = 30) -> dict[str, Any]:
    days = max(1, min(int(days), 365))
    if (government_id or "").strip().lower() == "all":
        return get_coverage_overview(ctx)
    place = _place(ctx, government_id)
    since = date.today() - timedelta(days=days)
    items, complete = _place_meetings(ctx, place, _place_filter(place), want=10**9, since=since)
    by_day = Counter(i["date"][:10] for i in items if i.get("date") and _in_range(i["date"], since, None))
    stats_notes = [] if complete else [
        f"Counted the {MAX_MEETING_PAGES * 100} most recent meetings; total_meetings is a lower bound."
    ]
    return _with_attribution(
        {
            "government_id": place.jurisdiction_id,
            "total_meetings": sum(by_day.values()),
            "activity_by_day": dict(sorted(by_day.items())),
            "categories": [
                {"name": b.get("body_name"), "category_tag": b.get("governing_body_id"), "count": b.get("meeting_count")}
                for b in place.bodies
            ],
            "days": days,
        },
        ["categories[].count is every meeting on file for the body, not only this window.", *stats_notes],
    )


def get_coverage_overview(ctx: Ctx) -> dict[str, Any]:
    s = ctx.api.get_json("/api/stats") or {}
    return _with_attribution(
        {
            "total_governments": s.get("governments"),
            "total_jurisdictions": s.get("jurisdictions"),
            "total_school_districts": s.get("school_districts"),
            "total_meetings": s.get("events"),
            "total_decisions": s.get("decisions"),
            "last_updated": s.get("last_updated"),
        },
        ["Totals are records on file, not evidence that every meeting of every place is covered."],
    )


# --- documents (agendas and minutes) ----------------------------------------------------------------------------------


def search_documents(
    ctx: Ctx,
    query: str,
    government_id: str | None = None,
    document_type: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    cursor: str | None = None,
    limit: int = 10,
) -> dict[str, Any]:
    if not query or not query.strip() or len(query) > 160:
        raise ToolError("query must be 1-160 characters")
    if document_type not in (None, "", "agenda", "minutes"):
        raise ToolError("document_type is agenda or minutes")
    limit = max(1, min(int(limit), 20))
    page = int(cursor) if cursor and cursor.isdigit() else 1
    start, end = _iso(start_date, "start_date"), _iso(end_date, "end_date")
    places = _places(ctx, government_id, None)
    rows = []
    has_more = False
    for place, r, pagination in _search(ctx, query.strip(), "meeting_documents", places, None, limit, page):
        md = r.get("metadata") or {}
        if document_type and md.get("document_type") != document_type:
            continue
        if not _in_range(md.get("date"), start, end):
            continue
        has_more = has_more or bool(pagination.get("has_next"))
        rows.append(
            {
                "document_id": md.get("document_id"),
                "document_type": md.get("document_type"),
                "title": r.get("title"),
                "date": md.get("date"),
                "government": place.jurisdiction_id if place else None,
                "government_name": md.get("jurisdiction"),
                "state_code": md.get("state_code"),
                "body": md.get("body_name"),
                "document_url": md.get("document_url") or r.get("url"),
                "word_count": md.get("word_count"),
                "excerpt": _plain(r.get("description"))[:600] or None,
            }
        )
    return _with_attribution(
        {"count": len(rows), "documents": rows, "has_more": has_more, "next_cursor": str(page + 1) if has_more else None},
        ["Read a document's pages with read_document_pages(document_url, start_page, end_page)."],
    )


def get_meeting_participation(ctx: Ctx, government_id: str) -> dict[str, Any]:
    """Official in-person attendance, parking, and advance written-comment instructions for a place's meetings (#4934)."""
    place = _place(ctx, government_id)
    try:
        # None for a 404: the API has no such place, or is older than this route.
        data = ctx.api.get_json(f"/api/places/{place.jurisdiction_id}/meeting-participation") or {}
    except APIError as err:
        raise ToolError(str(err)) from err
    notes: list[str] = []
    if not data.get("available"):
        notes.append(data.get("note") or "Meeting participation instructions are not published yet.")
    elif not data.get("participation"):
        notes.append(
            data.get("note")
            or f"No checked meeting participation instructions are on record for {place.name} yet. Never guess an email or instruction."
        )
    else:
        notes.append("Quote the official source_url and checked_date. Never invent a comment email or deadline.")
    return _with_attribution(
        {
            "government_id": place.jurisdiction_id,
            "openpublica_government_id": openpublica_id(place.name, place.state or place.state_code),
            "name": place.name,
            "state_code": place.state_code,
            "available": bool(data.get("available")),
            "participation": data.get("participation"),
        },
        notes,
    )


def read_document_pages(ctx: Ctx, document_url: str, start_page: int = 1, end_page: int | None = None) -> dict[str, Any]:
    if start_page < 1 or (end_page is not None and end_page < start_page):
        raise ToolError("start_page is 1 or more and end_page is at least start_page")
    try:
        out = fetch_document_pages(ctx.api, document_url, start_page, end_page)
    except APIError as err:
        raise ToolError(str(err)) from err
    return _with_attribution(out, ["Cite the document by its URL and page number."])


__all__ = [
    "Ctx",
    "ToolError",
    "discover_meeting_vocabulary",
    "find_governments_by_name",
    "find_governments_by_zip",
    "find_local_governments",
    "get_coverage_overview",
    "get_government_info",
    "get_government_stats",
    "get_meeting",
    "get_meeting_participation",
    "list_recent_meetings",
    "openpublica_id",
    "read_document_pages",
    "search_documents",
    "search_meeting_content",
    "search_meeting_transcript",
    "search_meetings_semantic",
]
