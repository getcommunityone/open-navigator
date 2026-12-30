"""
Homepage "Story Lenses" endpoint, backed by public.item_interestingness.

Serves the homepage Story-Lenses feature: five fixed "lenses" (angles on civic
activity) plus a scoped activity strip, read directly from the already-modeled
public.item_interestingness serving table. NO transformation logic lives here —
the scoring (conflict / money / buried / interestingness_score) is produced
upstream in dbt; this endpoint only filters, orders, and shapes the rows for the
UI.

Patterns mirrored from decisions.py / search_postgres.py:
- asyncpg pool via get_db_pool() (the pool registers no JSON codec, so JSONB
  columns arrive as text — see _parse_json).
- normalize_state_input() for 2-letter / full-name state scoping.
- OpenTelemetry span around the query work.

WIRE-FORMAT RULE (CLAUDE.md): every stat/activity `value` is serialized as a
STRING so UI clients don't locale-format bare numbers (e.g. "2,024"). `date` is a
real DATE column -> serialized as an ISO "YYYY-MM-DD" string.
"""
from __future__ import annotations

import re

import json
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from loguru import logger
from opentelemetry import trace
from pydantic import BaseModel

from api.meeting_type import meeting_type_label
from api.place_scope import clean_place_id, place_by_id, place_meeting_ids_sql
from api.routes.search_postgres import get_db_pool, normalize_state_input
from api.privacy_redaction import SNIPPET_FIELDS, WithDecisionSentence, redact_response


# #4442: threshold flags are served only when backed by a government's own sourced limit in
# jurisdiction_approval_limit (evidence must carry approval_limit and non-empty source_url).
# Legacy $50,000-default rows without source_url are filtered out in SQL below.
SERVE_THRESHOLD_FLAGS = True

router = APIRouter(prefix="/api/lenses", tags=["lenses"])

tracer = trace.get_tracer(__name__)


# ---------------------------------------------------------------------------
# Response models (inline, per spec — api/models.py is intentionally untouched).
# ---------------------------------------------------------------------------
class LensStat(BaseModel):
    """A single headline statistic on a lens card. `value` is ALWAYS a string."""
    value: str
    label: str
    tone: Optional[str] = None  # plain | green | amber | red | blue | purple


#: The text of a card that is cleaned of private names and addresses before it is served.
CARD_TEXT_FIELDS = SNIPPET_FIELDS | {"event_description", "outcome"}


class LensCard(WithDecisionSentence):
    """One civic decision rendered as a story card within a lens."""
    headline: str
    stats: List[LensStat]
    jurisdiction: str
    date: Optional[str] = None          # occurred_at, ISO yyyy-mm-dd
    badge: Optional[str] = None         # lens label
    url: Optional[str] = None           # /decisions/{event_decision_id}
    video_id: Optional[str] = None      # YouTube id of the meeting recording, or None
    state_code: Optional[str] = None
    state: Optional[str] = None
    speakers: List[str] = []            # person_id slugs of named testimony, capped ≤6
    # Match-evidence snippet: when a content filter (topic / cause / free-text)
    # produced this card, the matched passage of the decision text with the
    # matched terms wrapped in <mark>…</mark> (ts_headline). None in plain browse
    # (nothing matched to highlight). The frontend renders it React-escaped.
    description: Optional[str] = None
    # Meeting type label ("City Council"), normalized from the stored value; None when blank/UNKNOWN (#797).
    meeting_type: Optional[str] = None
    # The record's own words for the result ("Approved with conditions"), where the query reads it (#5595). It can be a
    # sentence that names a person or an address, so every route serving these cards cleans it like the headline.
    outcome: Optional[str] = None


class Lens(BaseModel):
    """A named angle on civic activity; `placeholder` when it has no cards."""
    id: str
    label: str
    placeholder: bool
    cards: List[LensCard]


class ActivityCount(BaseModel):
    """One tile of the scoped activity strip. `value` is ALWAYS a string."""
    icon: str
    value: str
    label: str
    # Search term the tile drills into when clicked (homepage activity strip).
    query: Optional[str] = None


class LensesResponse(BaseModel):
    """Full Story-Lenses payload for the homepage."""
    lenses: List[Lens]
    activity: List[ActivityCount]
    window: str
    location_label: Optional[str] = None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
# window -> lookback days on occurred_at; "all" => no time filter.
_WINDOW_DAYS: Dict[str, Optional[int]] = {
    "month": 31,
    "quarter": 92,
    "year": 366,
    "fiveyear": 1830,
    "all": None,
}

# Outcomes that mean "coming back" (tabled / deferred / postponed / continued /
# scheduled). Used by the `next` lens and the activity strip; kept in one place so
# the WHERE clause and the count stay in sync.
_COMING_BACK_RE = "(table|defer|postpon|continu|schedul)"


def contested_where(alias: str = "") -> str:
    """
    SQL predicate for a disputed decision (#4567, #4618).

    A disputed decision is from the past two years (``occurred_at >= current_date - 730``)
    with a split vote (yes and no both recorded), or, with no vote on record, at least two
    differing views raised. A 5-0 vote (or 4-0 with an abstention) is never listed or
    counted as disputed.

    PUBLIC so decision_browse.py and lenses.py share one rule. ``alias`` is the table name
    or alias the outer query references ``item_interestingness`` by (e.g. ``"ii"``), or
    ``""`` when unqualified.
    """
    p = f"{alias}." if alias else ""
    return (
        f"{p}occurred_at >= current_date - 730 AND ("
        f"(COALESCE({p}total_votes, 0) > 0 AND COALESCE({p}votes_yes, 0) > 0 AND COALESCE({p}votes_no, 0) > 0) "
        f"OR (COALESCE({p}total_votes, 0) = 0 AND {p}competing_views_count >= 2))"
    )


_CONTESTED_WHERE = contested_where()

# Columns every lens query selects (superset needed to build any card/stat).
_CARD_COLS = """
    event_decision_id,
    title,
    summary,
    jurisdiction_name,
    state_code,
    state,
    city,
    occurred_at,
    outcome,
    primary_theme,
    conflict,
    money,
    buried,
    interestingness_score,
    votes_yes,
    votes_no,
    total_votes,
    competing_views_count,
    net_dollar_impact
"""


def video_id_subquery(alias: str) -> str:
    """
    Correlated-subquery SQL fragment selecting the meeting's YouTube `video_id`
    for a decision row, parameterized by the interestingness-table alias.

    item_interestingness is keyed on event_decision_id and carries no video_id;
    the recording lives on event_meeting, reachable via
    event_decision.c1_event_id = event_meeting.c1_event_id. This mirrors the join
    decisions.py already uses (`m.video_id AS meeting_video_id`) but as a
    query-time correlated subquery so it can be appended to the SELECT list
    without disturbing existing scope params / ORDER BY / column references.

    Returns NULL (-> None) when the decision has no meeting recording. PUBLIC so
    decision_browse.py can import and reuse it. `alias` is the table/alias the
    outer query references item_interestingness by (e.g. "ii" or the literal
    "item_interestingness").
    """
    return (
        f"(SELECT m.video_id FROM event_decision ed "
        f"JOIN event_meeting m ON m.c1_event_id = ed.c1_event_id "
        f"WHERE ed.event_decision_id = {alias}.event_decision_id "
        f"AND m.video_id IS NOT NULL LIMIT 1) AS video_id"
    )


def speaker_ids_subquery(alias: str) -> str:
    """
    Correlated-subquery SQL fragment selecting the decision's `speaker_ids`
    (a jsonb array of distinct person_id slugs, capped ≤6) for a decision row,
    parameterized by the outer table alias.

    Reads the already-modeled public.decision_speakers view — a plain column
    read, NO jsonb extraction logic here (the cap/distinct lives upstream in
    dbt). Returns NULL (-> None) when the decision has no named testimony.
    PUBLIC so search_postgres.py / decision_browse.py can import and reuse it.
    `alias` is the table/alias the outer query references the decision by (its
    event_decision_id column), e.g. "ii" or "d".
    """
    return (
        f"(SELECT ds.speaker_ids FROM public.decision_speakers ds "
        f"WHERE ds.event_decision_id = {alias}.event_decision_id) AS speaker_ids"
    )


def body_name_subquery(alias: str) -> str:
    """The body whose meeting took the decision ("Dover School Committee"), for the row ``alias``. The place alone ("Dover") doesn't
    say that it is a school board, where no resident is named (#5610)."""
    return (
        f"(SELECT m.body_name FROM event_decision ed "
        f"JOIN event_meeting m ON m.c1_event_id = ed.c1_event_id "
        f"WHERE ed.event_decision_id = {alias}.event_decision_id "
        f"AND m.body_name IS NOT NULL LIMIT 1) AS body_name"
    )


def _parse_json(value: Any) -> Any:
    """asyncpg returns JSONB as text without a codec; tolerate already-parsed."""
    if value is None or not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except (json.JSONDecodeError, ValueError):
        return value


def money_fmt(value: Any) -> str:
    """
    Format a dollar amount compactly: $3.5B / $1.2M / $4.5K / $850.

    Returns a plain string (never a number — wire-format rule). Negative amounts
    keep their sign (e.g. -$1.2M). Returns "$0" for None / zero so callers that
    sum can always show a value. Scales through K/M/B/T — aggregate spending runs
    into the billions, so without B/T a $3.5B total would misformat as "$3544.9M".
    """
    if value is None:
        return "$0"
    try:
        amount = float(value)
    except (TypeError, ValueError):
        return "$0"

    sign = "-" if amount < 0 else ""
    magnitude = abs(amount)

    if magnitude >= 1_000_000_000_000:
        return f"{sign}${magnitude / 1_000_000_000_000:.1f}T"
    if magnitude >= 1_000_000_000:
        return f"{sign}${magnitude / 1_000_000_000:.1f}B"
    if magnitude >= 1_000_000:
        return f"{sign}${magnitude / 1_000_000:.1f}M"
    if magnitude >= 1_000:
        return f"{sign}${magnitude / 1_000:.1f}K"
    return f"{sign}${magnitude:.0f}"


def _iso_date(value: Any) -> Optional[str]:
    """Serialize a DATE to ISO yyyy-mm-dd (it may already be a date or a str)."""
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _jurisdiction_label(row: Any) -> str:
    """jurisdiction_name, falling back to 'City, ST' / city / state."""
    name = row["jurisdiction_name"]
    if name:
        return name
    city = row["city"]
    state_code = row["state_code"]
    if city and state_code:
        return f"{city}, {state_code}"
    return city or row["state"] or row["state_code"] or "Unknown"


def _headline(row: Any) -> str:
    """title, falling back to a trimmed summary."""
    title = row["title"]
    if title:
        return title
    summary = row["summary"]
    if summary:
        return summary[:120]
    return "Untitled decision"


_SENTENCE_END = re.compile(r"[.!?](?=\s+[A-Z\"\u201c(])")
_ABBREVIATIONS = {"st", "mr", "mrs", "ms", "dr", "no", "inc", "co", "jr", "sr", "vs", "ave", "rd", "blvd", "mt", "ft"}
_LEAD_IN_MAX = 200


def lead_in(row: Any, q: Optional[str]) -> Optional[str]:
    """The line under a lens card's headline (#1879).

    Under a content filter it is the match snippet only (CLAUDE.md, match evidence): no snippet, no line. In plain
    browse it is the first sentence of the decision's served summary, cut at a word with an ellipsis past 200
    characters, so a reader sees what happened without clicking in. Never written by us: no summary, no line."""
    if q:
        return row.get("snippet") or None
    if row.get("snippet"):
        return row["snippet"]
    summary = " ".join((row.get("summary") or "").split())
    if not summary:
        return None
    end = len(summary)
    for m in _SENTENCE_END.finditer(summary):
        word = summary[: m.start()].rsplit(" ", 1)[-1].lower()
        if word in _ABBREVIATIONS:
            continue
        end = m.end()
        break
    sentence = summary[:end]
    if len(sentence) > _LEAD_IN_MAX:
        sentence = sentence[:_LEAD_IN_MAX].rsplit(" ", 1)[0].rstrip(",;:") + "\u2026"
    return sentence


# --- per-lens stat builders -------------------------------------------------
# `stats_contested` (and the card primitives `build_card`, `headline`,
# `jurisdiction_label`, `iso_date`) are intentionally PUBLIC (no leading
# underscore) so the flat /api/decisions list endpoint in decisions.py can reuse
# the EXACT same Contested-lens card shape without duplicating the logic.
def stats_contested(row: Any) -> List[LensStat]:
    stats: List[LensStat] = []
    if (row["total_votes"] or 0) > 0:
        stats.append(LensStat(value=f"{row['votes_yes']}–{row['votes_no']}", label="Vote"))
    if (row["competing_views_count"] or 0) > 0:
        stats.append(LensStat(value=str(row["competing_views_count"]), label="Views raised", tone="amber"))
    if row["net_dollar_impact"]:  # skip None and exact 0 (no "$0" noise)
        stats.append(LensStat(value=money_fmt(row["net_dollar_impact"]), label="Dollar amount", tone="green"))
    return stats[:3]


def _stats_money(row: Any) -> List[LensStat]:
    stats: List[LensStat] = []
    if row["net_dollar_impact"]:  # non-zero plausible amount
        stats.append(LensStat(value=money_fmt(row["net_dollar_impact"]), label="Amount", tone="green"))
    elif row["net_dollar_impact"] is None:  # unavailable / gated out as implausible (#1622)
        stats.append(LensStat(value="—", label="Amount"))
    if row["outcome"]:
        stats.append(LensStat(value=row["outcome"][:18], label="Outcome"))
    if row["primary_theme"]:
        stats.append(LensStat(value=row["primary_theme"][:18], label="Theme", tone="blue"))
    return stats[:3]


def _stats_next(row: Any) -> List[LensStat]:
    stats: List[LensStat] = []
    if row["outcome"]:
        stats.append(LensStat(value=row["outcome"][:18], label="Status", tone="amber"))
    if row["primary_theme"]:
        stats.append(LensStat(value=row["primary_theme"][:18], label="Theme", tone="blue"))
    if (row["total_votes"] or 0) > 0:
        stats.append(LensStat(value=f"{row['votes_yes']}–{row['votes_no']}", label="Last vote"))
    return stats[:3]


def _speaker_slugs(row: Any) -> List[str]:
    """
    Parse a row's `speaker_ids` (jsonb -> text via asyncpg) into a list of
    privacy-redacted speaker slugs (#4744). Defaults to [] when missing, null,
    or not a list.
    """
    raw = _parse_json(row.get("speaker_ids"))
    if not isinstance(raw, list):
        return []
    from api.routes.decision_people import is_school_board, redact_speaker_slugs

    school = is_school_board(row.get("jurisdiction_name"), row.get("body_name"), row.get("title"))
    return redact_speaker_slugs((s for s in raw if isinstance(s, str)), school_board=school)


def _build_card(row: Any, label: str, stats: List[LensStat]) -> LensCard:
    return LensCard(
        headline=_headline(row),
        decision_statement=row["summary"],
        stats=stats,
        jurisdiction=_jurisdiction_label(row),
        date=_iso_date(row["occurred_at"]),
        badge=label,
        url=f"/decisions/{row['event_decision_id']}",
        # .get() so flag/gap cards (which build LensCard directly and never select
        # this column) default to None; data-backed lenses select it via
        # video_id_subquery(). asyncpg Record supports .get().
        video_id=row.get("video_id"),
        state_code=row["state_code"],
        state=row["state"],
        # Same .get() guard as video_id: flag/gap cards never select the column.
        speakers=_speaker_slugs(row),
        # Match-evidence snippet (ts_headline) — present only when the caller's
        # query selected a `snippet` column under an active content filter; .get()
        # so the homepage lenses / flag cards (which never select it) stay None.
        description=row.get("snippet"),
        # Selected only by the decision list (meeting_type_subquery); None elsewhere.
        meeting_type=meeting_type_label(row.get("meeting_type")),
        outcome=(row.get("outcome") or "").strip() or None,
    )


# Public aliases so other routes (decisions.py) can build the SAME card shape /
# headline / jurisdiction label / ISO date without re-implementing the logic.
build_card = _build_card
headline = _headline
jurisdiction_label = _jurisdiction_label
iso_date = _iso_date


def _build_flag_card(row: Any) -> LensCard:
    """
    Build a review-prompt card from an item_flags row joined to its financial
    item (#4442). Always names the town's own sourced limit and source_url.
    """
    evidence = _parse_json(row["evidence"]) or {}
    pct = evidence.get("pct_below_limit")
    limit_val = evidence.get("approval_limit")
    limit_kind = str(evidence.get("limit_kind") or "").strip().lower()
    source_url = str(evidence.get("source_url") or "").strip()
    as_of = str(evidence.get("as_of") or "").strip()
    kind_label = {
        "formal_bid": "formal bid limit",
        "council_approval": "council approval limit",
    }.get(limit_kind, "approval limit")
    # Exact amount (not money_fmt) — rounding would hide how close the item sits to the limit.
    try:
        amount_str = f"${float(row['amount']):,.0f}"
    except (TypeError, ValueError):
        amount_str = money_fmt(row["amount"])
    try:
        limit_str = f"${float(limit_val):,.0f}" if limit_val is not None else None
    except (TypeError, ValueError):
        limit_str = None
    stats: List[LensStat] = [LensStat(value=amount_str, label="Amount", tone="red")]
    if row["amount_type"]:
        stats.append(LensStat(value=str(row["amount_type"])[:18], label="Type", tone="amber"))
    if pct is not None:
        stats.append(LensStat(value=f"{pct}% under", label=limit_str or "Limit", tone="blue"))
    badge = f"Near {limit_str} {kind_label}" if limit_str else "Near recorded limit"
    desc_parts: List[str] = []
    if source_url:
        desc_parts.append(f"Limit source: {source_url}" + (f" (as of {as_of})" if as_of else ""))
    # Drill down to the flagged item's real meeting record. analysis_id is the
    # event_meeting_id; ?item highlights this specific line on the page.
    meeting_id = row["analysis_id"]
    fin_id = row["financial_item_id"]
    if meeting_id is not None:
        url = f"/meetings/{meeting_id}"
        if fin_id:
            url += f"?item={fin_id}"
    else:
        url = None
    return LensCard(
        headline=row["event_description"] or "Flagged financial item",
        stats=stats[:3],
        jurisdiction=row["jurisdiction_name"] or row["state_code"] or "Unknown",
        date=None,
        badge=badge,
        url=url,
        state_code=row["state_code"],
        state=row["state"],
        description=" · ".join(desc_parts) if desc_parts else None,
    )


def _first_detail(items: List[Any]) -> Optional[str]:
    """The first non-empty `detail` text in a gap list, stripped, or None."""
    for item in items:
        if isinstance(item, dict):
            detail = str(item.get("detail") or "").strip()
            if detail:
                return detail
    return None


def _build_gap_flag_card(row: Any) -> Optional[LensCard]:
    """
    Build a closer-look card from a cached comparison of the official agenda/minutes with OUR AI summary of the
    recording (public.meeting_document_gap_cache). It is a difference between two records, one of them ours, never a
    finding about anyone (#4440, #4567). The card carries the first detail as its evidence; a row with no detail builds
    no card (None). Links to the side-by-side compare page, which already serves the same details.
    """
    gap = _parse_json(row["gap_json"]) or {}
    # What the video recap holds that the official minutes don't, and corrections to our summary (#4440: a difference
    # in the record, never presented as a finding about anyone).
    omissions = gap.get("minutes_omissions") or []
    corrections = gap.get("corrections") or []
    doc_type = (row["document_type"] or "document").lower()
    body = row["body_name"] or row["jurisdiction_name"] or "Meeting"

    detail = _first_detail(omissions) or _first_detail(corrections)
    if not detail:
        return None

    stats: List[LensStat] = []
    if omissions:
        stats.append(LensStat(value=str(len(omissions)), label="In our video summary, not the minutes", tone="amber"))
    if corrections:
        stats.append(LensStat(value=str(len(corrections)), label="Fixes to our summary", tone="blue"))

    # Drill down to the side-by-side compare view for this meeting + document.
    # jurisdictionId in that route is the Census geoid (how the page is reached
    # from the jurisdictions feed); fall back to the meeting record if absent.
    geoid = row["census_geoid"]
    meeting_id = row["event_meeting_id"]
    if geoid and meeting_id is not None:
        url = f"/jurisdiction/{geoid}/meetings/{meeting_id}/compare"
    elif meeting_id is not None:
        url = f"/meetings/{meeting_id}"
    else:
        url = None

    return LensCard(
        headline=f"The {doc_type} compared with our video summary — {body}",
        stats=stats[:3],
        jurisdiction=row["jurisdiction_name"] or row["state_code"] or "Unknown",
        date=_iso_date(row["doc_date"] or row["meeting_date"]),
        badge="Minutes compared",
        # Plain text; the frontend renders it React-escaped (highlightSnippet).
        description=f"Our AI comparison: {detail}",
        url=url,
        state_code=row["state_code"],
        state=row["state"],
    )


# Lens definitions: (id, label, extra-WHERE template, ORDER BY). The location
# scope (state/city/window) is appended to __SCOPE__ at query time. flags/soon are
# handled out of band (item_flags empty; buried always 0 today) so they are not in
# this list.
_LENS_QUERY_DEFS = [
    ("contested", "Disputed decisions",
     _CONTESTED_WHERE,
     "conflict DESC, interestingness_score DESC"),
    ("money", "Government spending",
     "(money > 0 OR net_dollar_impact > 0)",
     "money DESC, interestingness_score DESC"),
    ("next", "Watch Next",
     f"outcome ~* '{_COMING_BACK_RE}'",
     "interestingness_score DESC"),
]

_STAT_BUILDERS = {
    "contested": stats_contested,
    "money": _stats_money,
    "next": _stats_next,
}


def _build_scope(
    state_code: Optional[str],
    city: Optional[str],
    window_days: Optional[int],
    q: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
) -> tuple[str, List[Any]]:
    """
    Build the shared scope predicate (state / city / window / free-text) and its
    params.

    Returns (sql_fragment, params). The fragment always starts with 'AND ...' or
    is empty, ready to splice after a lens-specific WHERE clause. Param order is
    fixed across all queries so callers can reuse the same list with a per-lens
    LIMIT appended.

    `q` is an optional case-insensitive free-text filter matched (ILIKE) across the
    card's display text — title / summary / jurisdiction / outcome / theme / city.
    It filters real rows only (never fabricates a match) and lets the homepage hero
    search narrow the lens cards to genuine matches across the full warehouse rather
    than just the handful already loaded client-side.
    """
    clauses: List[str] = []
    params: List[Any] = []
    idx = 1

    if jurisdiction_id:
        # #4204: one government, by id; its state and city are already decided by it.
        clauses.append(f"jurisdiction_id = ${idx}")
        params.append(jurisdiction_id)
        idx += 1
        state_code = city = None

    if state_code:
        clauses.append(f"state_code = ${idx}")
        params.append(state_code)
        idx += 1

    if city and city.strip():
        clauses.append(f"(city ILIKE ${idx} OR jurisdiction_name ILIKE ${idx})")
        params.append(f"%{city.strip()}%")
        idx += 1

    if q and q.strip():
        clauses.append(
            f"(title ILIKE ${idx} OR summary ILIKE ${idx} "
            f"OR jurisdiction_name ILIKE ${idx} OR outcome ILIKE ${idx} "
            f"OR primary_theme ILIKE ${idx} OR city ILIKE ${idx})"
        )
        params.append(f"%{q.strip()}%")
        idx += 1

    if window_days is not None:
        # window -> cutoff on occurred_at; integer days interpolated from a fixed
        # server-side map (never user input), so no SQL injection surface.
        clauses.append(f"occurred_at >= current_date - {int(window_days)}")

    fragment = (" AND " + " AND ".join(clauses)) if clauses else ""
    return fragment, params


# Windows from narrowest to widest, for "auto" resolution.
_ORDERED_WINDOWS = ["month", "quarter", "year", "fiveyear", "all"]


async def _resolve_auto_window(
    conn: Any,
    state_code: Optional[str],
    city: Optional[str],
    min_items: int,
    q: Optional[str] = None,
    jurisdiction_id: Optional[str] = None,
) -> str:
    """
    Pick the narrowest window whose total decisions in scope reaches `min_items`.

    Counts decisions for the location (ignoring time) bucketed by each window in a
    single query, then returns the smallest window that clears the threshold,
    falling back to "all" when even all-time has fewer than `min_items`. This keeps
    the homepage feed populated for small places without forcing the user to widen
    the grain by hand.

    When a free-text `q` is supplied the counts are q-filtered too, so a search
    naturally widens to the grain that actually contains matches (a rare term falls
    through to "all" rather than resolving to an empty recent window).
    """
    loc_sql, loc_params = _build_scope(state_code, city, None, q, jurisdiction_id)
    sql = f"""
        SELECT
            COUNT(*) FILTER (WHERE occurred_at >= current_date - 31)   AS w_month,
            COUNT(*) FILTER (WHERE occurred_at >= current_date - 92)   AS w_quarter,
            COUNT(*) FILTER (WHERE occurred_at >= current_date - 366)  AS w_year,
            COUNT(*) FILTER (WHERE occurred_at >= current_date - 1830) AS w_fiveyear,
            COUNT(*)                                                   AS w_all
        FROM item_interestingness
        WHERE TRUE{loc_sql}
    """
    row = await conn.fetchrow(sql, *loc_params)
    counts = {
        "month": int(row["w_month"]),
        "quarter": int(row["w_quarter"]),
        "year": int(row["w_year"]),
        "fiveyear": int(row["w_fiveyear"]),
        "all": int(row["w_all"]),
    }
    for window in _ORDERED_WINDOWS:
        if counts[window] >= min_items:
            return window
    return "all"


@router.get("", response_model=LensesResponse)
async def get_lenses(
    state: Optional[str] = Query(
        None, description="2-letter code or full state name (normalized)",
    ),
    city: Optional[str] = Query(
        None, description="City name (ILIKE on city / jurisdiction_name)",
    ),
    window: str = Query(
        "auto",
        description="Lookback window: auto | month | quarter | year | fiveyear | all. "
                    "'auto' picks the narrowest window with >= min_items decisions.",
    ),
    min_items: int = Query(
        10, ge=1, le=100,
        description="Target decision count used to resolve window='auto' (default 10)",
    ),
    limit_per_lens: int = Query(
        6, ge=1, le=20, description="Max cards per lens (1..20, default 6)",
    ),
    q: Optional[str] = Query(
        None,
        description="Free-text filter (ILIKE) over each card's display text "
                    "(title / summary / jurisdiction / outcome / theme / city). "
                    "Filters real rows only — lenses with no match come back empty.",
    ),
    jurisdiction_id: Optional[str] = Query(
        None, description="One government, by its exact id (#4204); state and city are then ignored.",
    ),
) -> LensesResponse:
    """
    Homepage Story-Lenses, scoped by state / city / time window.

    Returns all five lenses in a fixed order — contested, money, flags, soon,
    next — each with up to `limit_per_lens` cards, plus a 4-tile activity strip
    scoped to the same filters. Lenses with no cards come back `placeholder: true`
    so the frontend can show an honest empty state.

    `window='auto'` (the default) resolves server-side to the narrowest grain that
    surfaces at least `min_items` decisions for the location, so small places still
    get a populated feed; the resolved grain is returned in `window`.

    Example::

        GET /api/lenses?state=AL&city=Tuscaloosa&window=auto&limit_per_lens=6
    """
    requested_window = (window or "auto").lower()
    if requested_window != "auto" and requested_window not in _WINDOW_DAYS:
        raise HTTPException(
            status_code=400,
            detail=f"window must be 'auto' or one of {sorted(_WINDOW_DAYS)} "
                   f"(got '{requested_window}')",
        )
    state_code = normalize_state_input(state)
    q = q.strip() if q and q.strip() else None
    try:
        place_id = clean_place_id(jurisdiction_id)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from None
    place_label: Optional[str] = None
    if place_id:
        state_code = city = None

    with tracer.start_as_current_span("lenses") as span:
        span.set_attribute("lenses.jurisdiction_id", place_id or "")
        span.set_attribute("lenses.state_code", state_code or "")
        span.set_attribute("lenses.city", city or "")
        span.set_attribute("lenses.window_requested", requested_window)
        span.set_attribute("lenses.limit_per_lens", limit_per_lens)
        span.set_attribute("lenses.q", q or "")

        try:
            pool = await get_db_pool()
            async with pool.acquire() as conn:
                if place_id:
                    place = await place_by_id(conn, place_id)
                    if place is not None:
                        place_id = place["jurisdiction_id"]
                        place_label = ", ".join(v for v in (place["name"], place["state_code"]) if v)
                # Resolve 'auto' to a concrete grain before building any scope.
                if requested_window == "auto":
                    window = await _resolve_auto_window(conn, state_code, city, min_items, q, place_id)
                else:
                    window = requested_window
                window_days = _WINDOW_DAYS[window]
                span.set_attribute("lenses.window", window)

                scope_sql, scope_params = _build_scope(state_code, city, window_days, q, place_id)
                # The LIMIT placeholder is one past the scope params (same per lens).
                limit_idx = len(scope_params) + 1

                lenses: List[Lens] = []

                with tracer.start_as_current_span("lenses.query") as qspan:
                    # The three data-backed lenses.
                    for lens_id, label, where_tpl, order_by in _LENS_QUERY_DEFS:
                        sql = f"""
                            SELECT {_CARD_COLS}, {video_id_subquery('item_interestingness')}
                            FROM item_interestingness
                            WHERE {where_tpl}{scope_sql}
                            ORDER BY {order_by}
                            LIMIT ${limit_idx}
                        """
                        rows = await conn.fetch(sql, *scope_params, limit_per_lens)
                        builder = _STAT_BUILDERS[lens_id]
                        # #1879: plain browse adds the summary's first sentence; a filter keeps its match only.
                        cards = [
                            _build_card(r, label, builder(r)).model_copy(update={"description": lead_in(r, q)})
                            for r in rows
                        ]
                        lenses.append(Lens(
                            id=lens_id,
                            label=label,
                            placeholder=len(cards) == 0,
                            cards=cards,
                        ))

                    # Activity strip — computed once over the same scope. The
                    # leading WHERE TRUE lets the scope fragment (AND ...) splice in
                    # cleanly even when no filters are set.
                    activity_sql = f"""
                        SELECT
                            COUNT(*) FILTER (WHERE {_CONTESTED_WHERE}) AS contested_count,
                            COALESCE(
                                SUM(net_dollar_impact) FILTER (WHERE money > 0), 0
                            ) AS tracked_spending,
                            COUNT(*) AS total_decisions,
                            COUNT(*) FILTER (
                                WHERE outcome ~* '{_COMING_BACK_RE}'
                            ) AS coming_back_count
                        FROM item_interestingness
                        WHERE TRUE{scope_sql}
                    """
                    agg = await conn.fetchrow(activity_sql, *scope_params)
                    qspan.set_attribute(
                        "lenses.total_decisions", int(agg["total_decisions"])
                    )

                    # Raised Eyebrows (flags) — item_flags joined to its financial
                    # item for display fields. Anomalies are NOT time-bound, so this
                    # is location-scoped only (no window filter).
                    flag_clauses: List[str] = []
                    flag_params: List[Any] = []
                    fidx = 1
                    if place_id:
                        flag_clauses.append(f"fi.analysis_id IN ({place_meeting_ids_sql(f'${fidx}')})")
                        flag_params.append(place_id)
                        fidx += 1
                    if state_code:
                        flag_clauses.append(f"fi.state_code = ${fidx}")
                        flag_params.append(state_code)
                        fidx += 1
                    if city and city.strip():
                        flag_clauses.append(f"fi.jurisdiction_name ILIKE ${fidx}")
                        flag_params.append(f"%{city.strip()}%")
                        fidx += 1
                    if q:
                        flag_clauses.append(
                            f"(fi.event_description ILIKE ${fidx} "
                            f"OR fi.jurisdiction_name ILIKE ${fidx} "
                            f"OR fi.amount_type ILIKE ${fidx})"
                        )
                        flag_params.append(f"%{q}%")
                        fidx += 1
                    flag_where = (" AND " + " AND ".join(flag_clauses)) if flag_clauses else ""
                    # Drill down to the flagged item's real MEETING record
                    # (/meetings/{event_meeting_id}), which lists the meeting's
                    # decisions + financial items and highlights this one via ?item.
                    # analysis_id IS the event_meeting_id (FK). Every flag has one, so
                    # every flag is a working drilldown — no fake slug, no mislink.
                    flag_sql = f"""
                        SELECT
                            fi.event_description, fi.jurisdiction_name,
                            fi.state_code, fi.state, fi.amount, fi.amount_type,
                            f.severity, f.evidence, f.anomaly_score,
                            fi.analysis_id, fi.financial_item_id
                        FROM item_flags f
                        JOIN event_financial_item fi
                          ON fi.event_financial_item_id = f.subject_ref
                        WHERE TRUE{flag_where}
                          AND (f.flag_type <> 'threshold_structuring' OR (
                            f.evidence ? 'source_url'
                            AND nullif(btrim(f.evidence->>'source_url'), '') IS NOT NULL
                            AND f.evidence ? 'approval_limit'
                          ))
                        ORDER BY f.anomaly_score DESC NULLS LAST
                        LIMIT ${fidx}
                    """
                    # item_flags is an optional, scaffolded anomaly table that may
                    # not be built in every warehouse. If it's absent, degrade the
                    # flags lens to an honest empty placeholder rather than 500-ing
                    # the whole feed.
                    # #4440: item_flags measures every contract against one default $50,000 limit, not the town's own, so
                    # "just under the approval limit" isn't a fact we hold. Not served until real limits exist (#4442).
                    if SERVE_THRESHOLD_FLAGS and await conn.fetchval("SELECT to_regclass('public.item_flags')"):
                        flag_rows = await conn.fetch(
                            flag_sql, *flag_params, limit_per_lens
                        )
                    else:
                        flag_rows = []

                    # Minutes-vs-AI-summary gaps (cached, on-demand analyses) also
                    # surface here as Raised Eyebrows — where the OFFICIAL record
                    # diverges from the AI recap. Location-scoped like the financial
                    # flags; only rows with a real mismatch (an error or omission).
                    # Cache table is runtime-owned & optional, so guard its presence.
                    gap_clauses: List[str] = []
                    gap_params: List[Any] = []
                    gidx = 1
                    if place_id:
                        gap_clauses.append(f"m.event_meeting_id IN ({place_meeting_ids_sql(f'${gidx}')})")
                        gap_params.append(place_id)
                        gidx += 1
                    if state_code:
                        gap_clauses.append(f"m.state_code = ${gidx}")
                        gap_params.append(state_code)
                        gidx += 1
                    if city and city.strip():
                        gap_clauses.append(f"m.jurisdiction_name ILIKE ${gidx}")
                        gap_params.append(f"%{city.strip()}%")
                        gidx += 1
                    if q:
                        # The omission text lives in gap_json; cast to text so a topic
                        # term ("fluoride") matches an omitted line, plus the meeting's
                        # jurisdiction / body name.
                        gap_clauses.append(
                            f"(m.jurisdiction_name ILIKE ${gidx} "
                            f"OR emd.body_name ILIKE ${gidx} "
                            f"OR c.gap_json::text ILIKE ${gidx})"
                        )
                        gap_params.append(f"%{q}%")
                        gidx += 1
                    gap_where = (" AND " + " AND ".join(gap_clauses)) if gap_clauses else ""
                    gap_sql = f"""
                        SELECT
                            c.event_meeting_id, c.document_type, c.gap_json,
                            m.jurisdiction_name, m.state_code, m.state, m.meeting_date,
                            emd.census_geoid, emd.doc_date, emd.body_name
                        FROM public.meeting_document_gap_cache c
                        JOIN public.event_meeting m
                          ON m.event_meeting_id = c.event_meeting_id
                        LEFT JOIN LATERAL (
                            SELECT census_geoid, doc_date, body_name
                            FROM public.event_meeting_document
                            WHERE event_meeting_id = c.event_meeting_id
                              AND document_url = c.document_url
                            LIMIT 1
                        ) emd ON TRUE
                        WHERE c.gap_json->>'status' = 'ok'
                          AND jsonb_array_length(
                                COALESCE(c.gap_json->'minutes_omissions', '[]'::jsonb)
                              ) > 0{gap_where}
                        ORDER BY
                            jsonb_array_length(COALESCE(c.gap_json->'minutes_omissions', '[]'::jsonb)) DESC,
                            c.created_at DESC
                        LIMIT ${gidx}
                    """
                    if await conn.fetchval(
                        "SELECT to_regclass('public.meeting_document_gap_cache')"
                    ):
                        gap_rows = await conn.fetch(gap_sql, *gap_params, limit_per_lens)
                    else:
                        gap_rows = []

                    flag_cards = [_build_flag_card(r) for r in flag_rows]
                    flag_cards += [c for c in (_build_gap_flag_card(r) for r in gap_rows) if c is not None]
                    flags_lens = Lens(
                        id="flags",
                        label="Minutes compared with our video summary",
                        placeholder=len(flag_cards) == 0,
                        cards=flag_cards,
                    )

        except HTTPException:
            raise
        except Exception as e:  # noqa: BLE001 — surface a clean 500
            span.record_exception(e)
            logger.error("Lenses query failed: {}", e)
            raise HTTPException(status_code=500, detail="Failed to load lenses")

        # flags lens (Raised Eyebrows) is built inside the query block above from
        # item_flags. soon lens: buried > 0 never matches today -> empty placeholder.
        soon_lens = Lens(id="soon", label="Moving Fast", placeholder=True, cards=[])

        # Fixed order: contested, money, flags, soon, next.
        by_id = {lens.id: lens for lens in lenses}
        ordered_lenses = [
            by_id["contested"],
            by_id["money"],
            flags_lens,
            soon_lens,
            by_id["next"],
        ]

        # Activity strip — every value serialized as a string (wire-format rule).
        activity = [
            ActivityCount(
                icon="\U0001F525",  # 🔥
                value=str(int(agg["contested_count"])),
                label="disputed decisions",
                query="contested",
            ),
            ActivityCount(
                icon="\U0001F4B2",  # 💲
                value=money_fmt(agg["tracked_spending"]),
                label="in tracked spending",
                query="budget",
            ),
            ActivityCount(
                icon="\U0001F5F3️",  # 🗳️
                value=str(int(agg["total_decisions"])),
                label="decisions analyzed",
                query="decisions",
            ),
            ActivityCount(
                icon="\U0001F4C5",  # 📅
                value=str(int(agg["coming_back_count"])),
                label="coming back for a vote",
                query="upcoming vote",
            ),
        ]

        # location_label for the UI header.
        if place_id:
            location_label = place_label or place_id
        elif city and city.strip() and state_code:
            location_label = f"{city.strip()}, {state_code}"
        elif state_code:
            location_label = state_code
        elif city and city.strip():
            location_label = city.strip()
        else:
            # No state and no city -> national scope (aggregate over all rows).
            # The frontend reads location_label for its heading, so give it a
            # real label instead of None for the "National" case.
            location_label = "the U.S."

        span.set_attribute(
            "lenses.card_total", sum(len(l.cards) for l in ordered_lenses)
        )
        logger.info(
            "🔭 Lenses -> {} cards (state={}, city={}, window={})",
            sum(len(l.cards) for l in ordered_lenses), state_code, city, window,
        )

        return await redact_response(LensesResponse(
            lenses=ordered_lenses,
            activity=activity,
            window=window,
            location_label=location_label,
        ), CARD_TEXT_FIELDS)
