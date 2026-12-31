"""Serve-time name redaction for meeting text (#1468).

Every endpoint that returns verbatim meeting text (transcript excerpts, public-comment quotes, search snippets,
decision statements, agenda passages) passes its response through ``redact_response`` before returning it. The
rewrite itself is ``core_lib.privacy.NameRedactor`` (shared with the emails through ``core_lib.privacy.served``, #5551): a probable private person's full name becomes "First L.", a
home address after "I live at" / "of <number> <street>" becomes "(address removed)" (a business's is kept, #4420), and ``<mark>`` highlighting survives.

Officials keep their names. They are loaded once an hour from the served tables: ``person_government`` (local
officials keyed by their government, state-level officials keyed by state) and ``body_membership`` (members of a
governing body, keyed by its jurisdiction). When the tables can't be read the redactor runs with no officials, which
shortens more names, never fewer.

Context: each object in the response that carries a text field is redacted with the officials of that object's own
``state_code`` and jurisdiction (``jurisdiction_name`` / ``jurisdiction``); a nested object inherits its parent's.

One record, one answer (#5543): an address taken out of one of an object's fields is taken out of its other text fields
too, so a decision's headline never shows the address its own sentence hides. ``redact_response(one_record=True)`` does the
same across a whole answer about one meeting: its summary, its headline and each of its decisions (#5559).
"""

from __future__ import annotations

import asyncio
import re
import time
from collections.abc import Callable
from typing import Any, Optional

from loguru import logger
from pydantic import BaseModel, Field

from core_lib.privacy import is_school_board, shorten_full_name
from core_lib.privacy import served as shared
from core_lib.privacy.names import ADDRESS_MASK
from core_lib.privacy.served import build_official_index, hide_same_addresses, read_officials

__all__ = [
    "DECISION_CARD_FIELDS",
    "DECISION_JSON_FIELDS",
    "LEGISLATION_FIELDS",
    "NAME_FIELDS",
    "SNIPPET_FIELDS",
    "TEXT_FIELDS",
    "OfficialsSnapshot",
    "WithDecisionSentence",
    "address_may_show",
    "build_official_index",
    "current_officials_snapshot",
    "ensure_officials",
    "hide_same_addresses",
    "officials_for",
    "officials_loaded",
    "redact_headline",
    "redact_payload",
    "redact_response",
    "redact_text",
    "shorten_name",
]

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
# A decision's card also gives its result in the record's own words, which can name a person or an address (#5595).
DECISION_CARD_FIELDS: frozenset[str] = SNIPPET_FIELDS | {"event_description", "outcome"}

# A decision's AI-written JSON blobs and parsed agenda/minutes: every string inside is redacted. The two labels are what the
# decision timeline takes out of competing_views (#5560).
DECISION_JSON_FIELDS: frozenset[str] = frozenset(
    {
        "human_element", "competing_views", "smart_brevity", "meeting_record", "headline_decisions",
        "prevailing_label", "counter_labels",
    }
)  # fmt: skip

# Local legislation (event_bill): the note on why it matters, and a number that is sometimes a street address (#5551).
LEGISLATION_FIELDS: frozenset[str] = SNIPPET_FIELDS | {"relevance", "official_number"}

_STATE_KEYS = ("state_code", "state")
_JURIS_KEYS = ("jurisdiction_name", "jurisdiction", "decision_jurisdiction", "match_place")

_TTL_S = 3600.0
_RETRY_S = 300.0
_LOAD_TIMEOUT_S = 5.0
_REFRESH_TIMEOUT_S = 15.0
# The longest a list may be used while its hourly refresh fails: as long as a stored answer may be kept (#5947). Past it
# the list is dropped, the next answer waits for a new one, and without one every name is shortened.
_MAX_AGE_S = 6 * 3600.0

# at: the last try. loaded_at: when the lists were read.
_cache: dict[str, Any] = {"at": 0.0, "ok": False, "by_place": {}, "by_state": {}, "loaded_at": 0.0}
_generation = 0  # goes up when the lists are dropped, so a read begun before that is not kept
_lock = asyncio.Lock()


async def _read_officials() -> tuple[list[Any], list[Any]]:
    # Fetch officials and body members concurrently on short-lived connections so a refresh takes max(t1, t2)
    # instead of t1 + t2, and never ties a connection pool to another event loop.
    import asyncpg

    from api.database import DATA_SEARCH_PATH
    from api.routes.search_postgres import DATABASE_URL

    if not DATABASE_URL:
        raise RuntimeError("no database configured")

    async def _fetch(sql: str, *, optional: bool = False) -> list[Any]:
        conn = await asyncpg.connect(DATABASE_URL, server_settings={"search_path": DATA_SEARCH_PATH})
        try:
            return list(await conn.fetch(sql))
        except Exception as e:  # noqa: BLE001
            if optional:
                logger.warning("redaction: body_membership unavailable ({}); local officials only", e)
                return []
            raise
        finally:
            await conn.close()

    officials, members = await asyncio.gather(
        _fetch(shared.OFFICIALS_SQL),
        _fetch(shared.MEMBERS_SQL, optional=True),
    )
    return officials, members


async def _load(timeout: float | None = None) -> None:
    # The time limit is for the database only: once the rows are here, a busy machine must not throw them away.
    limit = _LOAD_TIMEOUT_S if timeout is None else timeout
    while True:
        generation, started = _generation, time.monotonic()
        officials, members = await asyncio.wait_for(_read_officials(), timeout=limit)
        # About a second of work for every official in the country: in a thread, so other requests go on meanwhile.
        by_place, by_state = await asyncio.to_thread(build_official_index, officials, members)
        if generation == _generation:
            break
        # The data changed while the old list was being read: read it again.
    _cache.update(at=time.monotonic(), ok=True, by_place=by_place, by_state=by_state, loaded_at=started)
    logger.info("redaction: {:,} governments and {:,} states of officials loaded", len(by_place), len(by_state))


def clear_officials() -> int:
    """Drop the lists when the data changes (#3551, #5947): a name that may have left them is never shown in full from the old
    ones. The next answer waits for the new list. Returns how many entries were dropped."""
    global _generation
    _generation += 1
    dropped = len(_cache["by_place"]) + len(_cache["by_state"])
    _cache.update(at=0.0, ok=False, by_place={}, by_state={}, loaded_at=0.0)
    return dropped


def officials_loaded() -> bool:
    """Whether we hold a list at all. Without one every official's name is shortened too."""
    return bool(_cache["by_place"] or _cache["by_state"])


def _fresh() -> bool:
    age = time.monotonic() - _cache["at"]
    return bool(_cache["ok"] and age < _TTL_S or (not _cache["ok"] and _cache["at"] and age < _RETRY_S))


_refreshing: Optional[asyncio.Task[None]] = None


async def ensure_officials() -> None:
    """Load the officials index, or refresh it. Only the first load is waited for: once we hold a list, the hourly refresh
    runs in the background and the answer uses the list we have (#5547). On failure keep it, up to ``_MAX_AGE_S``, and retry in
    a few minutes. A data change drops the list (``clear_officials``), so it is never refreshed this way."""
    global _refreshing
    if officials_loaded() and time.monotonic() - _cache["loaded_at"] > _MAX_AGE_S:
        logger.warning("redaction: the officials list is too old to use; names are shortened until it loads")
        clear_officials()
    if _fresh():
        return
    if not officials_loaded():
        await _refresh()
    elif _refreshing is None or _refreshing.done() or _refreshing.get_loop() is not asyncio.get_running_loop():
        _refreshing = asyncio.create_task(_refresh(background=True))


async def _refresh(*, background: bool = False) -> None:
    async with _lock:
        if _fresh():
            return
        try:
            await _load(timeout=_REFRESH_TIMEOUT_S if background else None)
        except Exception as e:
            logger.warning("redaction: officials not loaded ({}); keeping what we have", e or type(e).__name__)
            _cache.update(at=time.monotonic(), ok=False)


OfficialsSnapshot = shared.Officials


def officials_for(
    state_code: Optional[str],
    jurisdiction: Optional[str],
    _officials: Optional[OfficialsSnapshot] = None,
) -> frozenset[str]:
    """Name keys kept as said for text from this place: its government's officials and its state's."""
    return shared.officials_for(state_code, jurisdiction, _officials if _officials is not None else current_officials_snapshot())


def redact_text(
    text: Optional[str],
    state_code: Optional[str] = None,
    jurisdiction: Optional[str] = None,
    school: Optional[bool] = None,
    *,
    _officials: Optional[OfficialsSnapshot] = None,
) -> Optional[str]:
    """One served string (``core_lib.privacy.served.redact_text``), with the officials this API has loaded."""
    snapshot = _officials if _officials is not None else current_officials_snapshot()
    return shared.redact_text(text, state_code, jurisdiction, school, officials=snapshot)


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
_SCHOOL_KEYS = ("jurisdiction_type", "meeting_title", "event_title", "body_name", "meeting_name")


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
    return shared.redact_headline(headline, sentence, state_code, jurisdiction, school, officials=current_officials_snapshot())


def _names_address(text: str, address: str) -> bool:
    """Whether ``text`` says this house number and street: "1571 West Samford Avenue" for "1571 West Samford Ave, Auburn"."""
    number, *street = [re.escape(w.rstrip(".")) for w in address.split(",", 1)[0].split() if w.strip(".")] or [""]
    if not number[:1].isdigit() or not street:
        return False
    # The street's type may be shortened (Ave, Blvd, Pkwy), so its first letter is enough. A one-word street has none.
    if len(street) > 1:
        street[-1] = rf"{street[-1][0]}\w*"
    said = r"\s+".join([number, *street])
    return re.search(rf"(?<![\w.\-]){said}\b", text, re.IGNORECASE) is not None


def address_may_show(
    headline: Optional[str],
    address: str,
    state_code: Optional[str],
    jurisdiction: Optional[str],
    *,
    statement: Optional[str] = None,
) -> bool:
    """Whether a decision's address may be served in a field of its own, beside its headline (#5529).

    No when the filter masks an address in the headline, or would mask this one in the headline's sentence: the field must
    not give back what the headline hides. An address the headline is served with is no secret. No, too, when the decision's
    sentence (``statement``) hides that same address (#5543). A road or a crossing without a house number is no address to
    the filter, so it stays.
    """

    def filtered(text: str) -> str:
        return redact_text(text, state_code, jurisdiction, school=False) or ""

    said = filtered(headline or "")
    if ADDRESS_MASK in said:
        return False
    if not _names_address(said, address) and ADDRESS_MASK in (filtered(f"{headline or ''} at {address}") or ADDRESS_MASK):
        return False
    if not statement:
        return True
    return not hide_same_addresses({"statement": statement}, {"statement": filtered(statement), "address": address})


def _compared(said: dict[str, str], served: dict[str, str]) -> dict[str, Optional[str]]:
    """What changes once one object's fields are read together: an address goes from all of them (#5543), and a piece of
    legislation's number that was an address goes altogether, since what is left is no number (#5551)."""
    out: dict[str, Optional[str]] = dict(hide_same_addresses(said, served))
    if ADDRESS_MASK in (out.get("official_number") or served.get("official_number") or ""):
        out["official_number"] = None
    return out


#: One object of an answer, its text fields before the filter, and the same fields after it.
_Read = tuple[Any, dict[str, str], dict[str, str]]


def _keep(read: Optional[list[_Read]], obj: Any, said: dict[str, str], served: dict[str, str]) -> None:
    if read is not None and said:
        now = {k: _get(obj, k) for k in served}
        read.append((obj, said, {k: v for k, v in now.items() if isinstance(v, str)}))


def _hide_across(read: list[_Read]) -> None:
    """An address taken out of any object of one record goes from all of them (#5559), by the rule for one object's fields."""
    said = {f"{n}.{k}": v for n, (_, before, after) in enumerate(read) for k, v in before.items() if k in after}
    served = {f"{n}.{k}": v for n, (_, _, after) in enumerate(read) for k, v in after.items()}
    for where, new in hide_same_addresses(said, served).items():
        n, key = where.split(".", 1)
        obj = read[int(n)][0]
        if isinstance(obj, dict):
            obj[key] = new
        else:
            setattr(obj, key, new)


def redact_payload(
    payload: Any,
    fields: frozenset[str] = TEXT_FIELDS,
    _ctx: Ctx = (None, None, False),
    *,
    deep_fields: frozenset[str] = frozenset(),
    name_fields: frozenset[str] = NAME_FIELDS,
    _deep: bool = False,
    _officials: Optional[OfficialsSnapshot] = None,
    _read: Optional[list[_Read]] = None,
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
                    _deep=_deep, _officials=_officials, _read=_read,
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
                    _deep=deep, _officials=_officials, _read=_read,
                )
        for name, new in _compared(said, served).items():
            setattr(payload, name, new)
        _keep(_read, payload, said, served)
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
                    _deep=deep, _officials=_officials, _read=_read,
                )
        payload.update(_compared(said, served))
        _keep(_read, payload, said, served)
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
    then: Optional[Callable[[Any], Any]] = None,
    one_record: bool = False,
) -> Any:
    """``redact_payload`` after making sure the officials index is loaded. Returns ``payload``.

    ``state_code``/``jurisdiction`` give the place when the payload itself doesn't carry one. Pass
    ``name_fields=frozenset()`` when name fields were already shortened with their place (job claims). ``then`` is a last
    step on the filtered payload, in the same thread (a decision's speaker ids, #5610). ``one_record`` says the whole
    payload is about one meeting, so an address hidden in any part of it is hidden in every part (#5559). Never set it for
    a list of different records.

    Runs the regex-heavy redaction pass in a worker thread (#3479) so large quote lists (240–950 ms CPU per
    response on a quiet host, seconds under load) never block the event loop or starve uvicorn's health check.
    """
    await ensure_officials()
    ctx: Ctx = (state_code, jurisdiction, is_school_board(jurisdiction))
    snapshot: OfficialsSnapshot = (_cache["by_place"], _cache["by_state"])

    def work() -> Any:
        read: Optional[list[_Read]] = [] if one_record else None
        served = redact_payload(
            payload, fields, ctx, deep_fields=deep_fields, name_fields=name_fields, _officials=snapshot, _read=read
        )
        if read:
            _hide_across(read)
        return then(served) if then else served

    return await asyncio.to_thread(work)
