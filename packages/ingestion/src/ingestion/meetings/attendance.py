"""Who was at a meeting, from its minutes' attendance list and its transcript's roll call (#2482).

Rosters go stale; meetings show who is serving now. This module reads the two places a meeting names its members,
with regular expressions only (no model, no network, no database):

* **Minutes attendance lists** (``source = 'minutes'``): "Present: Mayor Ann Cole, Council Members Bo Diaz and
  Cy Ford". A title carries over to the names after it until the next title, so "Council Members A, B and C" gives
  three council members. Only the ``Present`` list is read; ``Absent``, ``Staff present`` and ``Also present`` are not.
* **Transcript roll calls** (``source = 'transcript'``): the clerk calls a title and name and the next words are
  "here" or "present": "Councilmember Casey? >> Here."

Privacy (AGENTS.md "Privacy and data ethics"): a name is kept only when it is said with an official title. A name in
an attendance list with no title, a self-introduced speaker or a resident is never returned, so nothing here can
make a private person an official.

Rows follow the contract for ``bronze.bronze_meeting_attendance`` (one row per meeting x named member, PK
``(meeting_id, member_name_key)``); the caller adds ``meeting_id``. (The issue first named it
``bronze_meeting_roll_call``; that name went to the roll-call votes of #3299 in ``ingestion.meetings.roll_call``.) Design:
``web_docs/docs/development/officials-seen-in-meetings.md``.

``write_attendance`` lands one meeting's rows in bronze, and ``python -m ingestion.meetings.attendance --meeting-id ID
--minutes FILE --transcript FILE [--write]`` runs the extractor over the files it is given (a dry run by default).
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from loguru import logger

EXTRACTOR_VERSION = "attendance_v1"

#: Official titles, longest first so "Vice Mayor" wins over "Mayor". Each maps to the title we store.
_TITLES: tuple[tuple[str, str], ...] = (
    (r"mayor\s+pro[\s-]+tem(?:pore)?", "Mayor Pro Tem"),
    (r"vice[\s-]+mayor", "Vice Mayor"),
    (r"deputy\s+mayor", "Deputy Mayor"),
    (r"mayor", "Mayor"),
    (r"vice[\s-]+chair(?:man|woman|person)?", "Vice Chair"),
    (r"chair(?:man|woman|person)?", "Chair"),
    (r"vice[\s-]+president", "Vice President"),
    (r"president", "President"),
    (r"council\s*(?:members?|m[ae]n|wom[ae]n|persons?|ors?)", "Council Member"),
    (r"alder(?:man|men|woman|women|persons?)", "Alder"),
    (r"commissioners?", "Commissioner"),
    (r"supervisors?", "Supervisor"),
    (r"select(?:men|man|woman|women|\s*board\s+members?)", "Select Board Member"),
    (r"trustees?", "Trustee"),
    (r"board\s+members?", "Board Member"),
    (r"directors?", "Director"),
    (r"legislators?", "Legislator"),
    (r"freeholders?", "Freeholder"),
)
_TITLE_RE = "|".join(f"(?:{p})" for p, _ in _TITLES)
_TITLE_START = re.compile(rf"^\s*(?P<title>{_TITLE_RE})\b\.?\s*", re.IGNORECASE)

#: A person's name as written in a list: two to four capitalised words (initials, hyphens and apostrophes allowed),
#: or a single capitalised surname in a roll call.
_WORD = r"(?:[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)*|[A-Z]\.|Mc[A-Z][a-z]+|O'[A-Z][a-z]+)"
_FULL_NAME = re.compile(rf"^(?P<name>{_WORD}(?:\s+{_WORD}){{1,3}})$")
#: Staff job words. An item holding one is a staff member ("Planner Joe Smith"), never a carried-over member.
_STAFF_WORDS = re.compile(
    r"\b(?:planner|engineer|attorney|counsel|manager|clerk|administrator|treasurer|secretary|chief|officer|"
    r"assistant|coordinator|superintendent|staff|recorder|auditor|deputy|inspector|librarian)\b",
    re.IGNORECASE,
)
_SUFFIX = re.compile(r",?\s+(?:Jr|Sr|II|III|IV)\.?$")
_SURNAME = re.compile(rf"^(?P<name>{_WORD}(?:\s+{_WORD}){{0,2}})$")

_PRESENT = re.compile(
    r"(?im)^[ \t]*(?:(?:members?|council(?:\s+members)?|commissioners?|board(?:\s+members)?)\s+)?present"
    r"(?:\s+were)?\s*[:\-–—]\s*(?P<list>.+?)(?=^[ \t]*(?:absent|excused|staff|also|others?|guests?|"
    r"call\s+to\s+order|approval|minutes)\b|\n[ \t]*\n|\Z)",
    re.DOTALL,
)
_SPLIT = re.compile(r"\s*(?:;|,|\band\b|&|\n)\s*")
_ROLL = re.compile(
    rf"\b(?P<title>{_TITLE_RE})\.?\s+(?P<name>{_WORD}(?:\s+{_WORD}){{0,2}})\s*[?.,]?\s*(?:>>\s*)?"
    r"(?P<answer>here|present)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class RollCallMember:
    """One named member at one meeting (a ``bronze_meeting_attendance`` row, without ``meeting_id``)."""

    member_name: str
    member_name_key: str
    title: str
    source: str  # 'minutes' | 'transcript'
    matched_text: str
    char_offset: int
    extractor_version: str = EXTRACTOR_VERSION


def name_key(name: str) -> str:
    """Lowercase letters and single spaces: the key members are matched on across meetings."""
    return re.sub(r"\s+", " ", re.sub(r"[^a-z\s]", "", (name or "").lower())).strip()


def _canonical_title(raw: str) -> str:
    for pattern, title in _TITLES:
        if re.fullmatch(pattern, raw.strip(), re.IGNORECASE):
            return title
    return raw.strip().title()


def from_minutes(text: str) -> list[RollCallMember]:
    """Members in the minutes' ``Present`` list, each with an official title (carried over a run of names)."""
    out: dict[str, RollCallMember] = {}
    for block in _PRESENT.finditer(text or ""):
        title: str | None = None
        list_start = block.start("list")
        body = block.group("list")
        cursor = 0
        for sep in [*_SPLIT.finditer(body), None]:
            end = sep.start() if sep else len(body)
            part, offset = body[cursor:end], list_start + cursor
            cursor = sep.end() if sep else len(body)
            item = part.strip().strip(".")
            if not item:
                continue
            m = _TITLE_START.match(item)
            if m:
                title = _canonical_title(m.group("title"))
                item = item[m.end() :].strip()
                if not item:
                    continue
            if title is None:
                continue  # a name with no title is never taken (privacy)
            if _STAFF_WORDS.search(item):
                continue
            nm = _FULL_NAME.match(_SUFFIX.sub("", item))
            if not nm:
                continue
            name = nm.group("name")
            key = name_key(name)
            if key and key not in out:
                out[key] = RollCallMember(
                    name, key, title, "minutes", part.strip(), offset
                )
    return list(out.values())


def from_transcript(text: str) -> list[RollCallMember]:
    """Members a clerk calls by title and name who answer "here" or "present"."""
    out: dict[str, RollCallMember] = {}
    for m in _ROLL.finditer(text or ""):
        nm = _SURNAME.match(m.group("name"))
        if not nm:
            continue
        name = nm.group("name")
        key = name_key(name)
        if key and key not in out:
            out[key] = RollCallMember(
                name,
                key,
                _canonical_title(m.group("title")),
                "transcript",
                m.group(0),
                m.start(),
            )
    return list(out.values())


# --- bronze writer and per-file loader ---------------------------------------------------------------------------

TABLE = "bronze.bronze_meeting_attendance"

DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    meeting_id        text        NOT NULL,
    member_name_key   text        NOT NULL,
    member_name       text        NOT NULL,
    title             text        NOT NULL,
    source            text        NOT NULL CHECK (source IN ('minutes', 'transcript')),
    matched_text      text        NOT NULL,
    char_offset       integer     NOT NULL,
    extractor_version text        NOT NULL,
    source_url        text,
    fetched_at        timestamptz NOT NULL,
    PRIMARY KEY (meeting_id, member_name_key)
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (meeting_id, member_name_key, member_name, title, source, matched_text, char_offset,
                     extractor_version, source_url, fetched_at)
VALUES (%(meeting_id)s, %(member_name_key)s, %(member_name)s, %(title)s, %(source)s, %(matched_text)s,
        %(char_offset)s, %(extractor_version)s, %(source_url)s, %(fetched_at)s)
ON CONFLICT (meeting_id, member_name_key) DO UPDATE SET
    member_name = EXCLUDED.member_name, title = EXCLUDED.title, source = EXCLUDED.source,
    matched_text = EXCLUDED.matched_text, char_offset = EXCLUDED.char_offset,
    extractor_version = EXCLUDED.extractor_version, source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at
"""

SOURCES = ("minutes", "transcript")


def members_for_meeting(minutes: str | None = None, transcript: str | None = None) -> list[RollCallMember]:
    """One row per member for one meeting, from its minutes and its transcript.

    The minutes win when both name the same member: a minutes list prints the full name, a roll call often only the
    surname. A roll-call surname that matches the last word of a minutes name is the same member, not a new row.
    """
    out: dict[str, RollCallMember] = {m.member_name_key: m for m in from_minutes(minutes or "")}
    surnames = {key.rsplit(" ", 1)[-1] for key in out}
    for m in from_transcript(transcript or ""):
        if m.member_name_key in out or m.member_name_key in surnames:
            continue
        out[m.member_name_key] = m
    return list(out.values())


def write_attendance(
    conn: Any,
    *,
    meeting_id: str,
    members: Sequence[RollCallMember],
    source_url: str | None,
    fetched_at: datetime,
    create: bool = True,
) -> int:
    """Upsert one meeting's members into ``bronze.bronze_meeting_attendance``. Returns the rows written."""
    if not (meeting_id or "").strip():
        raise ValueError("meeting_id is required")
    cur = conn.cursor()
    try:
        if create:
            cur.execute(DDL)
        for m in members:
            if m.source not in SOURCES:
                raise ValueError(f"unknown source {m.source!r}")
            cur.execute(
                UPSERT_SQL,
                {
                    "meeting_id": meeting_id,
                    "member_name_key": m.member_name_key,
                    "member_name": m.member_name,
                    "title": m.title,
                    "source": m.source,
                    "matched_text": m.matched_text,
                    "char_offset": m.char_offset,
                    "extractor_version": m.extractor_version,
                    "source_url": source_url,
                    "fetched_at": fetched_at,
                },
            )
    finally:
        cur.close()
    conn.commit()
    return len(members)


def main(argv: Sequence[str] | None = None) -> int:
    """Read one meeting's minutes and/or transcript files and print, or with ``--write`` store, who was present.

    It reads only the files it is given (finding and fetching minutes is a separate step under the AGENTS.md scraping
    rules), so it never touches the network. Without ``--write`` nothing is written: the rows are printed as JSON lines.
    """
    parser = argparse.ArgumentParser(prog="python -m ingestion.meetings.attendance", description=main.__doc__)
    parser.add_argument("--meeting-id", required=True, help="The meeting's id in our tables (bronze PK part).")
    parser.add_argument("--minutes", type=Path, help="A plain-text minutes file.")
    parser.add_argument("--transcript", type=Path, help="A plain-text transcript file.")
    parser.add_argument("--source-url", help="Where the minutes or transcript came from (kept on every row).")
    parser.add_argument("--write", action="store_true", help="Upsert into bronze.bronze_meeting_attendance.")
    parser.add_argument("--database-url", help="Local warehouse DSN (default OPEN_NAVIGATOR_DATABASE_URL).")
    args = parser.parse_args(argv)
    if not args.minutes and not args.transcript:
        parser.error("give --minutes, --transcript or both")

    def _read(path: Path | None) -> str | None:
        return path.read_text(encoding="utf-8", errors="replace") if path else None

    members = members_for_meeting(_read(args.minutes), _read(args.transcript))
    if not args.write:
        for m in members:
            print(json.dumps({"meeting_id": args.meeting_id, **asdict(m)}, ensure_ascii=False))
        logger.info("{} member(s) found for {} (dry run; pass --write to store)", len(members), args.meeting_id)
        return 0

    import psycopg2

    from ingestion.youtube.speaker_intros import database_url

    with psycopg2.connect(database_url(args.database_url)) as conn:
        n = write_attendance(
            conn,
            meeting_id=args.meeting_id,
            members=members,
            source_url=args.source_url,
            fetched_at=datetime.now(timezone.utc),
        )
    logger.success("Wrote {} member(s) for {} to {}", n, args.meeting_id, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
