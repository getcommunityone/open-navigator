"""Serve-time name redaction for meeting text (#1468).

Every endpoint that returns verbatim meeting text (transcript excerpts, public-comment quotes, search snippets,
decision statements, agenda passages) passes its response through ``redact_response`` before returning it. The
rewrite itself is ``core_lib.privacy.NameRedactor``: a probable private person's full name becomes "First L.", a
home address after "I live at" / "of <number> <street>" becomes "(address removed)" (a business's is kept, #4420), and ``<mark>`` highlighting survives.

Officials keep their names. They are loaded once an hour from the served tables: ``person_government`` (local
officials keyed by their government, state-level officials keyed by state) and ``body_membership`` (members of a
governing body, keyed by its jurisdiction). When the tables can't be read the redactor runs with no officials, which
shortens more names, never fewer.

Context: each object in the response that carries a text field is redacted with the officials of that object's own
``state_code`` and jurisdiction (``jurisdiction_name`` / ``jurisdiction``); a nested object inherits its parent's.

One record, one answer (#5543): an address taken out of one of an object's fields is taken out of its other text fields
too, so a decision's headline never shows the address its own sentence hides.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Iterable, Optional

from loguru import logger
from pydantic import BaseModel, Field

from core_lib.privacy import (
    ADDRESS_MASK,
    default_redactor,
    is_school_board,
    mask_addresses,
    official_name_key,
    place_key,
    shorten_full_name,
)
from core_lib.privacy.student_passages import redact_school_given_names

# Response fields that carry verbatim meeting text.
TEXT_FIELDS: frozenset[str] = frozenset(
    {
        "excerpt",
        "quote",
        "quote_highlighted",
        "evidence",
        "evidence_passage",
        "matched_text",
        "match_text",
        "detail",
        "meeting_summary",
        "agenda_summary",
        "decision_statement",
        "decision_headline",
        "shape_cue_text",
        "corrected_summary",
        "text",
        "answer",
        "company_evidence",
        "headline_title",
        "headline_summary",
        # #2457: a speaker's own words showing their side, verbatim from the transcript.
        "stance_evidence",
    }
)
# Fields that hold one person's name taken from a transcript (not a roster): shortened to "First L." unless an
# official of that place.
NAME_FIELDS: frozenset[str] = frozenset({"speaker_name", "possible_name"})

# Search results and decision cards put the snippet in ``description`` and AI text in ``headline``/``title``; those
# endpoints pass these too.
SNIPPET_FIELDS: frozenset[str] = TEXT_FIELDS | {"description", "headline", "title", "summary"}

# A decision's AI-written JSON blobs and parsed agenda/minutes: every string inside is redacted.
DECISION_JSON_FIELDS: frozenset[str] = frozenset(
    {"human_element", "competing_views", "smart_brevity", "meeting_record", "headline_decisions"}
)

_STATE_KEYS = ("state_code", "state")
_JURIS_KEYS = ("jurisdiction_name", "jurisdiction", "decision_jurisdiction", "match_place")

_TTL_S = 3600.0
_RETRY_S = 300.0
_LOAD_TIMEOUT_S = 5.0

_cache: dict[str, Any] = {"at": 0.0, "ok": False, "by_place": {}, "by_state": {}}
_lock = asyncio.Lock()

OFFICIALS_SQL = """
select state_code, jurisdiction, full_name, office from person_government
where full_name is not null and coalesce(is_current, true)
"""
MEMBERS_SQL = """
select j.state_code, j.name as jurisdiction, b.member_name as full_name
from body_membership b join jurisdictions j on j.jurisdiction_id = b.jurisdiction_id
where b.member_name is not null and coalesce(b.is_current, true)
"""


def build_official_index(
    official_rows: Iterable[Any], member_rows: Iterable[Any] = ()
) -> tuple[dict[str, frozenset[str]], dict[str, frozenset[str]]]:
    """({place_key: name keys}, {state_code: name keys of state-level officials})."""
    by_place: dict[str, set[str]] = {}
    by_state: dict[str, set[str]] = {}
    for r in official_rows:
        key = official_name_key(r["full_name"] or "")
        if not key:
            continue
        if (r.get("office") if isinstance(r, dict) else r["office"]) == "government":
            pk = place_key(r["state_code"], r["jurisdiction"])
            if pk:
                by_place.setdefault(pk, set()).add(key)
        elif r["state_code"]:
            by_state.setdefault(str(r["state_code"]).upper(), set()).add(key)
    for r in member_rows:
        key = official_name_key(r["full_name"] or "")
        pk = place_key(r["state_code"], r["jurisdiction"])
        if key and pk:
            by_place.setdefault(pk, set()).add(key)
    return ({k: frozenset(v) for k, v in by_place.items()}, {k: frozenset(v) for k, v in by_state.items()})


async def _read_officials() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    # Its own short-lived connection, not the shared pool: an hourly read, and never a pool tied to another loop.
    import asyncpg

    from api.database import DATA_SEARCH_PATH
    from api.routes.search_postgres import DATABASE_URL

    if not DATABASE_URL:
        raise RuntimeError("no database configured")
    conn = await asyncpg.connect(DATABASE_URL, server_settings={"search_path": DATA_SEARCH_PATH})
    try:
        officials = [dict(r) for r in await conn.fetch(OFFICIALS_SQL)]
        try:
            members = [dict(r) for r in await conn.fetch(MEMBERS_SQL)]
        except Exception as e:  # body_membership is newer than person_government
            logger.warning("redaction: body_membership unavailable ({}); local officials only", e)
            members = []
    finally:
        await conn.close()
    return officials, members


async def _load() -> None:
    # The time limit is for the database only: once the rows are here, a busy machine must not throw them away.
    officials, members = await asyncio.wait_for(_read_officials(), timeout=_LOAD_TIMEOUT_S)
    # About a second of work for every official in the country: in a thread, so other requests go on meanwhile.
    by_place, by_state = await asyncio.to_thread(build_official_index, officials, members)
    _cache.update(at=time.monotonic(), ok=True, by_place=by_place, by_state=by_state)
    logger.info("redaction: {:,} governments and {:,} states of officials loaded", len(by_place), len(by_state))


def officials_loaded() -> bool:
    """Whether we hold a list at all. Without one every official's name is shortened too."""
    return bool(_cache["by_place"] or _cache["by_state"])


def _fresh() -> bool:
    age = time.monotonic() - _cache["at"]
    return bool(_cache["ok"] and age < _TTL_S or (not _cache["ok"] and _cache["at"] and age < _RETRY_S))


_refreshing: Optional[asyncio.Task[None]] = None


async def ensure_officials() -> None:
    """Load the officials index, or refresh it. Only the first load is waited for: once we hold a list, the hourly refresh
    runs in the background and the answer uses the list we have (#5547). On failure keep it and retry in a few minutes."""
    global _refreshing
    if _fresh():
        return
    if not officials_loaded():
        await _refresh()
    elif _refreshing is None or _refreshing.done() or _refreshing.get_loop() is not asyncio.get_running_loop():
        _refreshing = asyncio.create_task(_refresh())


async def _refresh() -> None:
    async with _lock:
        if _fresh():
            return
        try:
            await _load()
        except Exception as e:
            logger.warning("redaction: officials not loaded ({}); keeping what we have", e or type(e).__name__)
            _cache.update(at=time.monotonic(), ok=False)


OfficialsSnapshot = tuple[dict[str, frozenset[str]], dict[str, frozenset[str]]]


def officials_for(
    state_code: Optional[str],
    jurisdiction: Optional[str],
    _officials: Optional[OfficialsSnapshot] = None,
) -> frozenset[str]:
    """Name keys kept as said for text from this place: its government's officials and its state's."""
    by_place, by_state = _officials if _officials is not None else (_cache["by_place"], _cache["by_state"])
    out: set[str] = set()
    if state_code:
        out |= by_state.get(str(state_code).upper(), frozenset())
        pk = place_key(state_code, jurisdiction)
        if pk:
            out |= by_place.get(pk, frozenset())
    return frozenset(out)


def redact_text(
    text: Optional[str],
    state_code: Optional[str] = None,
    jurisdiction: Optional[str] = None,
    school: Optional[bool] = None,
    *,
    _officials: Optional[OfficialsSnapshot] = None,
) -> Optional[str]:
    """One served string. ``school`` (default: the jurisdiction's name says school board) masks every private name
    as ``[name]``, because a resident at a school board may be a student. A school passage also loses each standalone
    given first name ("a student"), and comes back as "" when a religion word shares a sentence with a removed name
    (#2021)."""
    if not text or not isinstance(text, str):
        return text
    if school is None:
        school = is_school_board(jurisdiction)
    by_place = _officials[0] if _officials is not None else _cache["by_place"]
    officials = officials_for(state_code, jurisdiction, _officials=_officials)
    out = default_redactor().redact(text, official_names=officials, school=school)
    if school and out:
        # Only this government's own officials keep a bare first name; a state-level official's does not.
        pk = place_key(state_code, jurisdiction) if state_code else None
        keep = {k.split(" ", 1)[0] for k in by_place.get(pk, ())} if pk else set()
        place_words = re.findall(r"[A-Za-z]+", jurisdiction or "")
        out = redact_school_given_names(out, keep=keep, place_words=place_words) or ""
    return out


def shorten_name(
    name: Optional[str],
    state_code: Optional[str] = None,
    jurisdiction: Optional[str] = None,
    school: Optional[bool] = None,
    *,
    _officials: Optional[OfficialsSnapshot] = None,
) -> Optional[str]:
    if school is None:
        school = is_school_board(jurisdiction)
    official_names = officials_for(state_code, jurisdiction, _officials=_officials)
    if school and name and shorten_full_name(name, official_names=official_names) != name:
        return "[name]"
    return shorten_full_name(name, official_names=official_names)


Ctx = tuple[Optional[str], Optional[str], bool]
_SCHOOL_KEYS = ("jurisdiction_type", "meeting_title", "event_title", "body_name")


def _redact_value(
    key: str, v: str, fields: frozenset[str], ctx: Ctx, deep: bool,
    name_fields: frozenset[str],
    _officials: Optional[OfficialsSnapshot] = None,
) -> str:
    if key in name_fields:
        return shorten_name(v, *ctx, _officials=_officials) or v
    if deep or key in fields:
        new = redact_text(v, *ctx, _officials=_officials)
        return v if new is None else new
    return v


def _get(obj: Any, key: str) -> Any:
    if isinstance(obj, dict):
        return obj.get(key)
    return getattr(obj, key, None)


def _context(obj: Any, inherited: Ctx) -> Ctx:
    state, juris, school = inherited
    meta = _get(obj, "metadata")
    sources = [obj] + ([meta] if isinstance(meta, dict) else [])
    for src in sources:
        for k in _STATE_KEYS:
            v = _get(src, k)
            if isinstance(v, str) and len(v) == 2:
                state = v
                break
        for k in _JURIS_KEYS:
            v = _get(src, k)
            if isinstance(v, str) and v:
                juris = v
                break
        school = school or is_school_board(juris, *(_get(src, k) for k in _SCHOOL_KEYS))
    return state, juris, school


class WithDecisionSentence(BaseModel):
    """For an answer that serves a decision's headline without its sentence (#5543).

    The sentence often says what the headline doesn't: that the address is a home. It is read so the filter can compare
    the two (``hide_same_addresses``), and never served.
    """

    decision_statement: Optional[str] = Field(default=None, exclude=True)


def redact_headline(
    headline: Optional[str], sentence: Optional[str], state_code: Optional[str], jurisdiction: Optional[str], school: bool = False
) -> Optional[str]:
    """A decision's headline as its own page serves it, for a route that doesn't use ``redact_response``."""
    said = {k: v for k, v in (("headline", headline), ("sentence", sentence)) if v}
    served = {k: redact_text(v, state_code, jurisdiction, school) or v for k, v in said.items()}
    return {**served, **hide_same_addresses(said, served)}.get("headline")


def hide_same_addresses(said: dict[str, str], served: dict[str, str]) -> dict[str, str]:
    """The fields of one object that still show an address the filter took out of another of its fields, without it.

    ``said``: the object's text fields before redaction; ``served``: after it.
    """
    if len(served) < 2 or not any(ADDRESS_MASK in v for v in served.values()):
        return {}
    gone: set[str] = set()
    for k, v in said.items():
        if ADDRESS_MASK in served[k]:
            gone.update(default_redactor().removed_addresses(v))
    if not gone:
        return {}
    return {k: new for k, v in served.items() if (new := mask_addresses(v, gone) or v) != v}


def redact_payload(
    payload: Any,
    fields: frozenset[str] = TEXT_FIELDS,
    _ctx: Ctx = (None, None, False),
    *,
    deep_fields: frozenset[str] = frozenset(),
    name_fields: frozenset[str] = NAME_FIELDS,
    _deep: bool = False,
    _officials: Optional[OfficialsSnapshot] = None,
) -> Any:
    """Redact, in place, every string in ``fields`` anywhere in ``payload`` (dicts, lists, pydantic models).

    ``NAME_FIELDS`` are shortened as names. Under a key in ``deep_fields`` (a JSON blob such as a decision's
    ``competing_views``) every string is redacted, whatever its key.
    """
    if isinstance(payload, list):
        for i, item in enumerate(payload):
            if isinstance(item, str) and _deep:
                new = redact_text(item, *_ctx, _officials=_officials)
                payload[i] = item if new is None else new
            else:
                redact_payload(
                    item, fields, _ctx, deep_fields=deep_fields, name_fields=name_fields,
                    _deep=_deep, _officials=_officials,
                )
        return payload
    if isinstance(payload, BaseModel):
        ctx = _context(payload, _ctx)
        said: dict[str, str] = {}
        served: dict[str, str] = {}
        for name in type(payload).model_fields:
            v = getattr(payload, name, None)
            deep = _deep or name in deep_fields
            if isinstance(v, str):
                new = _redact_value(name, v, fields, ctx, deep, name_fields, _officials=_officials)
                if new is not v:
                    setattr(payload, name, new)
                if deep or name in fields:
                    said[name], served[name] = v, new
            elif isinstance(v, (list, dict, BaseModel)):
                redact_payload(
                    v, fields, ctx, deep_fields=deep_fields, name_fields=name_fields,
                    _deep=deep, _officials=_officials,
                )
        for name, new in hide_same_addresses(said, served).items():
            setattr(payload, name, new)
        return payload
    if isinstance(payload, dict):
        ctx = _context(payload, _ctx)
        said, served = {}, {}
        for k, v in list(payload.items()):
            deep = _deep or k in deep_fields
            if isinstance(v, str):
                payload[k] = _redact_value(k, v, fields, ctx, deep, name_fields, _officials=_officials)
                if deep or k in fields:
                    said[k], served[k] = v, payload[k]
            elif isinstance(v, (list, dict, BaseModel)):
                redact_payload(
                    v, fields, ctx, deep_fields=deep_fields, name_fields=name_fields,
                    _deep=deep, _officials=_officials,
                )
        payload.update(hide_same_addresses(said, served))
        return payload
    return payload


def current_officials_snapshot() -> OfficialsSnapshot:
    """Return the currently cached officials snapshot for callers running ``redact_text`` in a worker thread."""
    return (_cache["by_place"], _cache["by_state"])


async def redact_response(
    payload: Any,
    fields: frozenset[str] = TEXT_FIELDS,
    *,
    deep_fields: frozenset[str] = frozenset(),
    name_fields: frozenset[str] = NAME_FIELDS,
    state_code: Optional[str] = None,
    jurisdiction: Optional[str] = None,
) -> Any:
    """``redact_payload`` after making sure the officials index is loaded. Returns ``payload``.

    ``state_code``/``jurisdiction`` give the place when the payload itself doesn't carry one. Pass
    ``name_fields=frozenset()`` when name fields were already shortened with their place (job claims).

    Runs the regex-heavy redaction pass in a worker thread (#3479) so large quote lists (240–950 ms CPU per
    response on a quiet host, seconds under load) never block the event loop or starve uvicorn's health check.
    """
    await ensure_officials()
    ctx: Ctx = (state_code, jurisdiction, is_school_board(jurisdiction))
    snapshot: OfficialsSnapshot = (_cache["by_place"], _cache["by_state"])
    return await asyncio.to_thread(
        redact_payload,
        payload,
        fields,
        ctx,
        deep_fields=deep_fields,
        name_fields=name_fields,
        _officials=snapshot,
    )
