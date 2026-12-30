"""Votes by name in a clerk's meeting record, by code rules only (#5632, after #3299's ``roll_call``).

Some clerks publish a short record of each meeting instead of a roll call per item: who was present, one line that says
"All votes are unanimous unless otherwise indicated", then each action with the initials of the members who moved and
seconded it, "(E/H)", and the names of anyone who voted no. Tuscaloosa's City Council Meeting Synopsis is the one we hold.

What a member is recorded as voting comes from those words, never from a count:

* yes: listed present, in the room, and the record says the vote was unanimous or names everyone who voted no;
* no: named as voting no, or the record says all members present voted no;
* nothing: absent, out of the room, came in later, or the record doesn't say which way (a motion denied with no names, an
  abstention, a vote written in a form these rules don't know). Such an item keeps its result and names no one.

The Mayor presides and isn't counted unless the record names the Mayor's vote. The text comes from
``bronze.bronze_meeting_document_text``; nothing is fetched here.

    python -m ingestion.meetings.clerk_record --dry-run      # counts only
    python -m ingestion.meetings.clerk_record                # writes the two bronze tables
"""

from __future__ import annotations

import argparse
import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from loguru import logger

from ingestion.meetings.roll_call import DDL as ROLL_CALL_DDL
from ingestion.meetings.roll_call import UPSERT_SQL as ROLL_CALL_UPSERT_SQL
from ingestion.meetings.roll_call import RollCallVote

# Raise it when the rules change what they read: staging keeps each record's rows from its newest reading only.
READER_VERSION = 2
BASIS = "clerk_record"
ITEM_TABLE = "bronze.bronze_meeting_roll_call_item"

ITEM_DDL = f"""
CREATE TABLE IF NOT EXISTS {ITEM_TABLE} (
    meeting_key     text        NOT NULL,
    item_key        text        NOT NULL,
    jurisdiction_id text        NOT NULL,
    state_code      text,
    body_name       text        NOT NULL,
    meeting_date    date        NOT NULL,
    item_title      text        NOT NULL,
    item_text       text        NOT NULL,
    result          text        NOT NULL,
    yes_count       integer,
    no_count        integer,
    names_known     boolean     NOT NULL,
    source_url      text        NOT NULL,
    reader_version  integer     NOT NULL,
    fetched_at      timestamptz NOT NULL,
    PRIMARY KEY (meeting_key, item_key)
)
"""

_ITEM_COLUMNS = (
    "meeting_key", "item_key", "jurisdiction_id", "state_code", "body_name", "meeting_date", "item_title", "item_text",
    "result", "yes_count", "no_count", "names_known", "source_url", "reader_version", "fetched_at",
)  # fmt: skip
ITEM_UPSERT_SQL = (
    f"INSERT INTO {ITEM_TABLE} ({', '.join(_ITEM_COLUMNS)}) VALUES ({', '.join(f'%({c})s' for c in _ITEM_COLUMNS)}) "
    "ON CONFLICT (meeting_key, item_key) DO UPDATE SET "
    + ", ".join(f"{c} = EXCLUDED.{c}" for c in _ITEM_COLUMNS[2:])
)

RECORDS_SQL = """
SELECT url_sha256, jurisdiction_id, state_code, url, meeting_date, content, extracted_at
FROM bronze.bronze_meeting_document_text
WHERE content ~ 'CITY COUNCIL MEETING SYNOPSIS' AND meeting_date IS NOT NULL
ORDER BY meeting_date, url_sha256
"""

_HEADER_RE = re.compile(r"\bCITY COUNCIL MEETING SYNOPSIS\b")
_UNANIMOUS_RE = re.compile(
    r"All votes are unanimous unless otherwise indicated", re.IGNORECASE
)
_PAGE_RE = re.compile(
    r"^\s*[A-Z][a-z]+ \d{1,2}, \d{4}, City Council Meeting Synopsis\s+\d+\s*$"
)
_HEADING_RE = re.compile(r"^\s*[A-Z][A-Z ,&/:-]{6,}$")
_INITIALS = r"[A-Z][A-Za-z]{0,2}\s*/\s*[A-Z][A-Za-z]{0,2}"
# "(E/H)", "(E/H; …", "(E/H: …", "(intro: L/E; unanimous: L/E)"
_VOTE_MARK_RE = re.compile(rf"\(\s*(?:intro:\s*)?{_INITIALS}\s*(?=[;:,)])")
_ACTION_RE = re.compile(
    r"^(Abandon|Accept|Acknowledg|Adopt|Amend|Appoint|Approv|Authoriz|Award|Conduct|Consent|Declar|Den[iy]|Establish"
    r"|Fail|Grant|Introduc|Order|Recommend|Renew|Request|Rescind|Select|Set\b|Tabl|Tentative)[a-z]*\b"
)
_MOVE_RE = re.compile(
    r"^(?:Councilmember|President Pro Tem|Council President|Mayor)\s+(?P<name>[A-Z][\w'’-]+(?: [A-Z][\w'’-]+)?)\s+"
    r"(?P<way>exited|left|entered|joined|arrived at)\s+the meeting\b"
)
_CAME_IN = ("entered", "joined", "arrived at")
_TITLES_RE = re.compile(
    r"^(?:President Pro Tem|Council President|Councilmembers?|Council Members?)\s+",
    re.IGNORECASE,
)
_NAME = r"[A-Z][\w'’-]+"
_NAMED_NO_RE = re.compile(
    rf"(?:Councilmembers?\s+)?(?P<names>{_NAME}(?:(?:,\s*(?:and\s+)?|\s+and\s+)(?:the\s+)?{_NAME})*)\s+voted\s+(?:NO|no|No)\b"
)
# "E, H, RH- NO": initials, read with the footer's key.
_INITIALS_NO_RE = re.compile(
    r"(?<=[;:,] )(?P<who>[A-Z][A-Za-z]?(?:\s*(?:,|&|\band\b)\s*[A-Z][A-Za-z]?)*)\s*[-–]\s*NO\b"
)
_ALL_NO_RE = re.compile(
    r"\ball\s+(?:members\s+)?(?:present\s+)?voted\s+no\b", re.IGNORECASE
)
# A sentence about who voted that the two forms above don't cover: the item then names no one.
_UNREAD_VOTE_RE = re.compile(
    r"\bvot(?:e|es|ed|ing)\b|\babstain|\babstention|\brecus|\bdissent|\b(?:nay|aye)s?\b",
    re.IGNORECASE,
)
# The clerk's file numbers, earlier dates, and who owns or asked for it: kept in item_text, not in the title.
_CODE_RE = re.compile(
    r"\s*\((?:(?:OCA|AN|A)\s*-?\s*\d|(?:tabled|introduced)\s+(?:on\s+)?\d|(?:Owners?|Petitioners?|Applicants?)\s*:)[^()]*\)",
    re.IGNORECASE,
)
# A rezoning ends with who applied ("from A-1 to B-2; Pat Sample"), and some print a house number without a street type
# ("at and around 12 Samplebrook"). Both stay in item_text and are cut from the title.
_LAND_RE = re.compile(r"\b(?:zoning\s+amendment|rezon|annex)", re.IGNORECASE)
_APPLICANT_RE = re.compile(r"(?<=[A-Z0-9])\s*;[^;]*$")
_HOUSE_NUMBER_RE = re.compile(r"\b\d{1,5}\s*(?:[–—-]\s*)?(?=[A-Z][a-z])")
_RESULTS = (
    ("tabl", "tabled"),
    ("den", "failed"),
    ("fail", "failed"),
    ("introduc", "introduced"),
)


@dataclass(frozen=True)
class RecordedItem:
    item_key: str
    title: str
    text: str
    result: str  # passed, failed, tabled or introduced
    yes_count: int | None
    no_count: int | None
    names_known: bool
    votes: tuple[RollCallVote, ...]


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _key(text: str) -> dict[str, str]:
    """The footer's key to initials ("E-Eatmon, H-Howard"). It also tells two members apart when a comma is missing."""
    key = re.search(r"seconded\s+the\s+matter:(.*?)(?:Only|$)", text, re.DOTALL)
    return (
        dict(re.findall(rf"\b([A-Z][A-Za-z]{{0,2}})-\s*({_NAME})", key.group(1)))
        if key
        else {}
    )


def _present(text: str) -> tuple[list[str], str | None]:
    """The members listed present, as printed without their title, and the Mayor."""
    block = re.search(
        r"MEMBERS PRESENT\s*\n(.*?)\n\s*(?:ABSENT|CONVENED|BUSINESS CONDUCTED)",
        text,
        re.DOTALL,
    )
    if not block:
        return [], None
    known, names, mayor = list(_key(text).values()), [], None
    for line in re.split(r"\n(?=\s*(?:Mayor|President|Council))", block.group(1)):
        line = _flat(line)
        if line.startswith("Mayor "):
            mayor = line
            continue
        if not _TITLES_RE.match(line):
            continue
        for part in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", _TITLES_RE.sub("", line)):
            part = part.strip(" .")
            several = [n for n in known if re.search(rf"\b{re.escape(n)}\b", part)]
            names += several if len(several) > 1 else [part] if part else []
    return list(dict.fromkeys(names)), mayor


def _cut_title(text: str) -> str:
    """The action itself: without the vote mark and all after it, staff reports, or the clerk's own file numbers."""
    title = text[: _VOTE_MARK_RE.search(text).start()]  # type: ignore[union-attr]
    report = re.search(
        r"\((?=[^()]*(?:departmental\s+report|spoke\s+in\s+favor|present\s+to\s+answer))",
        title,
    )
    title = title[: report.start()] if report else title
    title = _flat(_CODE_RE.sub("", _flat(title))).strip(" .:;,")
    if _LAND_RE.search(title):
        title = _HOUSE_NUMBER_RE.sub("", _APPLICANT_RE.sub("", title))
    return title


def _own_brackets(text: str) -> tuple[str, bool]:
    """The vote's own brackets, "(E/H; …)", and whether they close. Nothing outside them is about this vote."""
    start, depth = _VOTE_MARK_RE.search(text).start(), 0  # type: ignore[union-attr]
    for i, ch in enumerate(text[start:], start):
        depth += (ch == "(") - (ch == ")")
        if depth == 0:
            return text[start : i + 1], True
    return text[start:], False


def _who_voted_no(
    said: str,
    result: str,
    in_room: Sequence[str],
    mayor: str | None,
    key: dict[str, str],
) -> list[str] | None:
    """Everyone recorded as voting no; None when the record doesn't say, or says it in a form these rules don't know."""
    if m := _ALL_NO_RE.search(said):
        nos: list[str] = list(in_room)
    elif m := _NAMED_NO_RE.search(said):
        named = [
            w.removeprefix("the ").strip()
            for w in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", m.group("names"))
        ]
        nos = [mayor or "" if w == "Mayor" else w for w in named]
    elif m := _INITIALS_NO_RE.search(said):
        nos = [key.get(w.strip(), "") for w in re.split(r",|&|\band\b", m.group("who"))]
    elif result == "failed":
        return None  # unanimous, but on which side of the motion?
    else:
        nos = []
    if any(n not in in_room and (n != mayor or not n) for n in nos):
        return None  # someone the record doesn't list as present
    rest = said[: m.start()] + said[m.end() :] if m else said
    if _UNREAD_VOTE_RE.search(rest) or re.search(r"\bNO\b", rest):
        return None
    # "Birch opposed": a member's name beside the word, as against residents who spoke in opposition.
    if in_room and re.search(
        rf"\b(?:{'|'.join(map(re.escape, in_room))})\s+(?:was\s+)?opposed\b", rest
    ):
        return None
    return nos


def _item(
    n: int, text: str, in_room: Sequence[str], mayor: str | None, key: dict[str, str]
) -> RecordedItem:
    result = next(
        (r for stem, r in _RESULTS if text.lower().startswith(stem)), "passed"
    )
    nos = _who_voted_no(_flat(_own_brackets(text)[0]), result, in_room, mayor, key)
    title, whole = _cut_title(text), _flat(text)
    if nos is None or not in_room:
        return RecordedItem(f"{n:03d}", title, whole, result, None, None, False, ())
    voters = [*in_room, *([mayor] if mayor and mayor in nos else [])]
    votes = tuple(RollCallVote(v, "no" if v in nos else "yes", BASIS) for v in voters)
    no = sum(v.vote == "no" for v in votes)
    return RecordedItem(
        f"{n:03d}", title, whole, result, len(votes) - no, no, True, votes
    )


def _pieces(body: str) -> list[str]:
    """The body in order: each action with its vote, and each note that a member came or went. An action runs until its
    own brackets close, across line and page breaks; some records have no blank line between one action and the next."""
    out: list[str] = []
    pending, gap = "", False

    def close() -> None:
        nonlocal pending
        if pending and _VOTE_MARK_RE.search(pending):
            out.append(pending)
        pending = ""

    for line in body.split("\n"):
        if _PAGE_RE.match(line):
            continue
        if not line.strip():
            gap = True
            continue
        done = bool(
            pending and _VOTE_MARK_RE.search(pending) and _own_brackets(pending)[1]
        )
        if _MOVE_RE.match(line.strip()):
            close()
            out.append(line.strip())
        elif _HEADING_RE.match(line):
            close()
        elif _ACTION_RE.match(line.strip()) and (
            done
            or gap
            or not pending
            or not re.search(r"(?:\b(?:and|or|of|the|to|for|a)|,)\s*$", pending)
        ):
            close()
            pending = line.strip()
        elif done:
            close()
        elif pending:
            pending += "\n" + line.strip()
        gap = False
    close()
    return out


def read_clerk_record(text: str) -> list[RecordedItem]:
    """Each action with a vote in one record, in order. Empty when the document isn't this form of record."""
    text = (text or "").replace("\r", "").replace("\f", "\n")
    said = _UNANIMOUS_RE.search(text)
    if not (_HEADER_RE.search(text) and said):
        return []
    present, mayor = _present(text)
    key = _key(text)
    end = re.search(r"\n\s*ADJOURNED\b", text[said.end() :])
    pieces = _pieces(text[said.end() :][: end.start()] if end else text[said.end() :])

    def last(name: str) -> str:
        return name.split()[-1]

    # Someone whose first note in the record is coming in wasn't there from the start, even when listed present.
    in_room, noted = list(present), set()
    for p in pieces:
        if (m := _MOVE_RE.match(p)) and (who := last(m.group("name"))) not in noted:
            noted.add(who)
            if m.group("way") in _CAME_IN:
                in_room = [n for n in in_room if last(n) != who]

    items: list[RecordedItem] = []
    for p in pieces:
        if m := _MOVE_RE.match(p):
            if not p.startswith("Mayor"):
                who = last(m.group("name"))
                # "Exited at 5:06 and returned at 5:09" doesn't say which votes were missed: none is recorded after it.
                in_room = [n for n in in_room if last(n) != who]
                if m.group("way") in _CAME_IN:
                    in_room.append(next((n for n in present if last(n) == who), who))
            continue
        items.append(_item(len(items) + 1, p, in_room, mayor, key))
    return items


def write_items(
    cur: Any, *, meeting_key: str, jurisdiction_id: str, state_code: str | None, body_name: str, meeting_date: Any,
    source_url: str, fetched_at: datetime, items: Sequence[RecordedItem],
) -> int:  # fmt: skip
    """Upsert one record's items and their votes. Returns the votes written. Nothing is ever removed."""
    n = 0
    for it in items:
        cur.execute(
            ITEM_UPSERT_SQL,
            {
                "meeting_key": meeting_key, "item_key": it.item_key, "jurisdiction_id": jurisdiction_id,
                "state_code": state_code, "body_name": body_name, "meeting_date": meeting_date, "item_title": it.title,
                "item_text": it.text, "result": it.result, "yes_count": it.yes_count, "no_count": it.no_count,
                "names_known": it.names_known, "source_url": source_url, "reader_version": READER_VERSION,
                "fetched_at": fetched_at,
            },
        )  # fmt: skip
        for v in it.votes:
            cur.execute(
                ROLL_CALL_UPSERT_SQL,
                {
                    "meeting_key": meeting_key, "item_key": it.item_key, "official_name": v.official_name, "vote": v.vote,
                    "basis": v.basis, "source_url": source_url, "fetched_at": fetched_at,
                },
            )  # fmt: skip
            n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser(
        description="Read votes by name from the clerks' records we hold"
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="count what would be written, write nothing",
    )
    args = ap.parse_args()
    import psycopg2

    dsn = os.environ.get("NEON_DATABASE_URL_DEV")
    if not dsn:
        raise SystemExit("Set NEON_DATABASE_URL_DEV to the local warehouse")
    with psycopg2.connect(dsn) as conn, conn.cursor() as cur:
        cur.execute(RECORDS_SQL)
        records = cur.fetchall()
        if not args.dry_run:
            cur.execute(ITEM_DDL)
            cur.execute(ROLL_CALL_DDL)
        n_items = n_votes = 0
        now = datetime.now(UTC)
        for sha, jurisdiction_id, state_code, url, day, content, _ in records:
            items = read_clerk_record(content)
            if not items:
                logger.warning("No votes read from {}", url)
                continue
            n_items += len(items)
            if args.dry_run:
                n_votes += sum(len(i.votes) for i in items)
            else:
                n_votes += write_items(
                    cur, meeting_key=f"document:{sha.strip()}", jurisdiction_id=jurisdiction_id,
                    state_code=(state_code or "").strip() or None, body_name="City Council", meeting_date=day,
                    source_url=url, fetched_at=now, items=items,
                )  # fmt: skip
    logger.success(
        "{:,} records, {:,} items, {:,} votes by name{}",
        len(records),
        n_items,
        n_votes,
        " (dry run)" if args.dry_run else "",
    )


if __name__ == "__main__":
    main()
