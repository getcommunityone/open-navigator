"""The words of a record as we serve them, for everything that shows or sends them (#5551).

The API (``api.privacy_redaction``), the weekly email and the alerts (``core_lib.notify``) share these functions, so a
decision's title says the same thing on its page, in the weekly edition and in a reader's inbox: a private name is
"First L.", a home address "(address removed)", and the place's own officials keep their names. ``home_area`` then says that
mark in words, as the last step before a reader sees it (#5560).

``Officials`` is an index of who keeps a name, built by ``build_official_index`` or read by ``load_officials``. Without one
(``NO_OFFICIALS``) more names are shortened, never fewer.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterable, Mapping
from typing import Any

from loguru import logger

from core_lib.privacy.names import (
    ADDRESS_MASK,
    default_redactor,
    is_school_board,
    mask_addresses,
    official_name_key,
    place_key,
)
from core_lib.privacy.student_passages import redact_school_given_names

#: ({place_key: name keys}, {state_code: name keys of state-level officials})
Officials = tuple[Mapping[str, frozenset[str]], Mapping[str, frozenset[str]]]
NO_OFFICIALS: Officials = ({}, {})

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
    # Each name and each place is worked out once: a government has dozens of rows, and every request waits for the first
    # list after a start or a data change (#6054).
    name_of = functools.cache(official_name_key)
    place_of = functools.cache(place_key)
    for r in official_rows:
        key = name_of(r["full_name"] or "")
        if not key:
            continue
        if (r.get("office") if isinstance(r, dict) else r["office"]) == "government":
            pk = place_of(r["state_code"], r["jurisdiction"])
            if pk:
                by_place.setdefault(pk, set()).add(key)
        elif r["state_code"]:
            by_state.setdefault(str(r["state_code"]).upper(), set()).add(key)
    for r in member_rows:
        key = name_of(r["full_name"] or "")
        pk = place_of(r["state_code"], r["jurisdiction"])
        if key and pk:
            by_place.setdefault(pk, set()).add(key)
    return ({k: frozenset(v) for k, v in by_place.items()}, {k: frozenset(v) for k, v in by_state.items()})


async def read_officials(conn: Any) -> tuple[list[Any], list[Any]]:
    """The rows ``build_official_index`` takes, from the serving database (an asyncpg connection). ``body_membership`` is
    newer than ``person_government``: without it, local officials only. Raises when ``person_government`` can't be read."""
    officials = await conn.fetch(OFFICIALS_SQL)
    try:
        members = await conn.fetch(MEMBERS_SQL)
    except Exception as e:  # noqa: BLE001
        logger.warning("redaction: body_membership unavailable ({}); local officials only", e)
        members = []
    return list(officials), list(members)


async def load_officials(conn: Any) -> Officials:
    """The index, for a job with nothing else to do meanwhile. The API builds it in a thread (``api.privacy_redaction``)."""
    return build_official_index(*await read_officials(conn))


def officials_for(
    state_code: str | None, jurisdiction: str | None, officials: Officials = NO_OFFICIALS
) -> frozenset[str]:
    """Name keys kept as said for text from this place: its government's officials and its state's."""
    by_place, by_state = officials
    out: set[str] = set()
    if state_code:
        out |= by_state.get(str(state_code).upper(), frozenset())
        pk = place_key(state_code, jurisdiction)
        if pk:
            out |= by_place.get(pk, frozenset())
    return frozenset(out)


def redact_text(
    text: str | None,
    state_code: str | None = None,
    jurisdiction: str | None = None,
    school: bool | None = None,
    *,
    officials: Officials = NO_OFFICIALS,
) -> str | None:
    """One served string. ``school`` (default: the jurisdiction's name says school board) masks every private name
    as ``[name]``, because a resident at a school board may be a student. A school passage also loses each standalone
    given first name ("a student"), and comes back as "" when a religion word shares a sentence with a removed name
    (#2021)."""
    if not text or not isinstance(text, str):
        return text
    if school is None:
        school = is_school_board(jurisdiction)
    out = default_redactor().redact(
        text, official_names=officials_for(state_code, jurisdiction, officials), school=school
    )
    return _without_students([out], state_code, jurisdiction, officials)[0] if school and out else out


def _without_students(
    texts: list[str], state_code: str | None, jurisdiction: str | None, officials: Officials
) -> list[str]:
    """Texts from a school's meeting without a standalone given first name; "" when one shares a sentence with a religion."""
    # Only this government's own officials keep a bare first name; a state-level official's does not.
    pk = place_key(state_code, jurisdiction) if state_code else None
    keep = {k.split(" ", 1)[0] for k in officials[0].get(pk, ())} if pk else set()
    place_words = re.findall(r"[A-Za-z]+", jurisdiction or "")
    return [redact_school_given_names(t, keep=keep, place_words=place_words) or "" for t in texts]


def redact_cues(
    texts: list[str],
    state_code: str | None = None,
    jurisdiction: str | None = None,
    school: bool | None = None,
    *,
    officials: Officials = NO_OFFICIALS,
) -> list[str]:
    """A timed transcript's lines by the rules of ``redact_text``, one string per line (#5911). They are read as one text, so
    a name split over two lines is still found."""
    if school is None:
        school = is_school_board(jurisdiction)
    out = default_redactor().redact_segments(
        texts, official_names=officials_for(state_code, jurisdiction, officials), school=school
    )
    return _without_students(out, state_code, jurisdiction, officials) if school else out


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


def redact_headline(
    headline: str | None,
    sentence: str | None,
    state_code: str | None,
    jurisdiction: str | None,
    school: bool | None = None,
    *,
    officials: Officials = NO_OFFICIALS,
) -> str | None:
    """A decision's headline as its own page serves it: an address its sentence hides goes from the headline too (#5543)."""
    said = {k: v for k, v in (("headline", headline), ("sentence", sentence)) if v}
    served: dict[str, str] = {}
    for k, v in said.items():
        new = redact_text(v, state_code, jurisdiction, school, officials=officials)
        served[k] = v if new is None else new
    return {**served, **hide_same_addresses(said, served)}.get("headline", headline)
