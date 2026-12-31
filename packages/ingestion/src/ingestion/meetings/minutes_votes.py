"""Votes by name in a council's own minutes, by code rules only (#5826).

Some clerks write each vote out: "Ayes:" with one member per line, then "Nays:" and "Abstained:", then "adopted by a vote
of 4-1". Mountain Brook, Alabama is the first place read this way. Its minutes are scanned pictures, so they are read
with Tesseract on this machine (free, no model), and the words come out with small mistakes: "S—0" for "5-0", "IIT" for
"III". So nothing is taken on trust:

* a name counts only when its last name is one the minutes list as present, and it is kept as the list prints it;
* the names must add up to the count the minutes state, or, when no count can be read, to everyone on the council there;
* a vote that doesn't add up keeps its result and names no one.

The Mayor is listed as present but isn't a voter unless a vote names the Mayor. A vote to go into a closed session, or to
take an ordinance up at once, runs the meeting and is left out: the vote on the ordinance itself is the next one.

    python -m ingestion.meetings.minutes_votes --jurisdiction-id mountain_brook_0151696 --state AL \\
        --page https://www.mtnbrook.org/AgendaCenter --since 2026-01-01 --dry-run

It opens the government's own list of minutes, then each file it hasn't read, one at a time and slowly, as
``open-navigator``. A 403, a 429 or a bot check stops it. The text goes to ``bronze.bronze_meeting_document_text`` and the
votes to the two tables ``ingestion.meetings.clerk_record`` writes.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import time
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any

from loguru import logger

from ingestion.meetings.clerk_record import ITEM_DDL, RecordedItem, write_items
from ingestion.meetings.roll_call import DDL as ROLL_CALL_DDL
from ingestion.meetings.roll_call import RollCallVote

BASIS = "minutes"
PAUSE_SECONDS = 3.0
USER_AGENT = "open-navigator (civic research; https://github.com/getcommunityone/open-navigator)"

# A page's own header and footer, in the middle of a list of names: the file's path, its date, "214 MINUTE BOOK 95".
_PAGE_LINE = re.compile(
    r"\\Council\\|\.docx\b|^\W*(?:\d+\s+)?MINUTE BOOK \d+(?:\s+\d+)?\W*$|^\s*\d{1,3}\s*$|^\s*[A-Z][a-z]+ \d{1,2}, 20\d\d\s*$",
    re.IGNORECASE,
)
# Tesseract gives a label or an item's number a line of its own, or not, depending on how the page is laid out.
_ALONE = re.compile(
    r"^[ \t]*((?:Present|Ayes|Yeas|Nays|Noes|Abstained|Recused|Absent):|\d{1,2}\.)[ \t]*\n\s*(?=\S)"
    r"(?!(?:Present|Ayes|Yeas|Nays|Noes|Abstained|Recused|Absent):)", re.MULTILINE
)
_LIST = re.compile(r"^\s*(Ayes|Yeas|Nays|Noes|Abstained|Abstentions?|Recused|Absent)\s*:\s*(.*)$", re.IGNORECASE)
_NOBODY = re.compile(r"^\W*(?:none|n/?a|0)?\W*$", re.IGNORECASE)
_HEADING = re.compile(r"^\s*(\d{1,2})\.?\s+([A-Z][A-Z0-9 ,.&'’()/:#-]{5,})$")
_CAPS = re.compile(r"^[A-Z0-9 ,.&'’()/:#$%-]+$")
_ROMAN = re.compile(r",?\s*[\[(|]*[IVl1T]{1,3}[\])|]*\s*$")
_QUOTED = re.compile(r"\s*[“\"‘'][A-Z][\w. -]*[”\"’']")
# OCR writes the 5 of "5-0" as S and the 0 as O, and sometimes drops the dash.
_COUNT = re.compile(r"\bvote\s+of\s+([0-9SO])\s*[-–—]?\s*([0-9SO])\b")
_PROCEDURE = re.compile(
    r"\bexecutive\s+session\b|\brules\s+and\s+regulations\b.*\bsuspended\b|\bimmediate\s+consideration\b", re.IGNORECASE | re.DOTALL
)
_FORMAL = re.compile(r"\bMINUTES OF THE (?:REGULAR|SPECIAL|CALLED)\b.*?\bMEETING\b", re.DOTALL)
_EXHIBIT = re.compile(r"\s*\((?:EXHIBITS?|APPENDI(?:X|CES))\b[^)]*\)|\s*\b(?:Exhibits?|Appendix)\s+\d+,?", re.IGNORECASE)
_LEAD = re.compile(r"^(?:CONSIDERATION|PUBLIC HEARING)\s*:\s*", re.IGNORECASE)
_NUMBERS = re.compile(r"\(Nos?\.\s*([^)]+)\)")
_SMALL = {"a", "an", "and", "at", "by", "for", "from", "in", "of", "on", "or", "the", "to", "with", "within"}


def _flat(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _digit(c: str) -> int:
    return {"S": 5, "O": 0}.get(c) if c in "SO" else int(c)  # type: ignore[return-value]


def _last(name: str) -> str:
    words = _ROMAN.sub("", _flat(name)).strip(" ,.").split()
    return re.sub(r"\W", "", words[-1]).lower() if words else ""


def members_present(text: str) -> tuple[list[str], list[str]]:
    """(council members, mayor) in the last "Present:" list before the votes, as printed, without a quoted nickname."""
    m = re.search(r"^\s*Present:\s*(.*?)^\s*Absent:", text, re.DOTALL | re.MULTILINE)
    council: list[str] = []
    mayor: list[str] = []
    for line in (m.group(1) if m else "").splitlines():
        name, _, role = line.strip().partition(", ")
        if len(name.split()) < 2 or len(name.split()) > 6:
            continue
        name = _flat(_QUOTED.sub("", name))
        (mayor if re.match(r"mayor\b", role, re.IGNORECASE) else council).append(name)
    return council, mayor


def _title_case(caps: str) -> str:
    """A capital-letter heading in ordinary letters. A word with a digit or in brackets keeps its own."""
    out = []
    for i, w in enumerate(caps.split()):
        bare = re.sub(r"\W", "", w)
        if w in ("(NO.", "(NOS."):
            out.append("(No." if w == "(NO." else "(Nos.")
        elif re.fullmatch(r"\d+-[A-Z]{4,}", w):
            out.append(w.lower())  # "700-SPECIALTY"
        elif w.startswith("(") or any(c.isdigit() for c in w) or bare in {"LLC", "ABC", "II", "III", "IV", "US", "USA"}:
            out.append(w)
        else:
            out.append(w.lower() if i and bare.lower() in _SMALL else w[:1] + w[1:].lower())
    return " ".join(out)


def _heading_before(lines: Sequence[str], at: int) -> str | None:
    """The numbered heading the vote at line ``at`` is under, with its following capital-letter lines."""
    for i in range(at - 1, -1, -1):
        m = _HEADING.match(lines[i])
        if not m:
            continue
        words = [m.group(2)]
        for line in lines[i + 1 : at]:
            if not line.strip():
                continue
            if not _CAPS.match(line.strip()):
                break
            words.append(line.strip())
        return _flat(" ".join(words))
    return None


def _title(heading: str | None, before: str) -> str | None:
    if heading and re.search(r"\bCONSENT AGENDA\b", heading):
        numbers = [n for n in _NUMBERS.findall(before) if "through" in n or "and" in n]
        return f"Consent agenda (Nos. {_flat(numbers[-1])})" if numbers else "Consent agenda"
    if heading:
        return _title_case(_LEAD.sub("", _flat(_EXHIBIT.sub("", heading))).strip(" .,:"))
    return None


def _names(lines: Sequence[str], start: int, known: dict[str, str]) -> tuple[dict[str, list[str]], int, bool]:
    """The lists that begin at line ``start``: vote -> names, the line after them, and whether every name was known."""
    out: dict[str, list[str]] = {}
    vote, i, clean = "", start, True
    while i < len(lines):
        line = lines[i].strip()
        if not line or _PAGE_LINE.search(line):
            i += 1
            continue
        label = _LIST.match(line)
        if label:
            kind = label.group(1).lower()
            if kind in ("ayes", "yeas") and "yes" in out:
                break  # the next vote's list
            vote = {"ayes": "yes", "yeas": "yes", "nays": "no", "noes": "no", "recused": "recused", "absent": "absent"}.get(
                kind, "abstain"
            )
            out.setdefault(vote, [])
            line = label.group(2).strip()
            if _NOBODY.match(line):
                i += 1
                continue
        name = known.get(_last(line)) if len(line.split()) <= 6 else None
        if name is None:
            clean = clean and not label  # a list whose first name isn't a member's
            break
        out[vote].append(name)
        i += 1
    return out, i, clean


def read_minutes_votes(text: str) -> list[RecordedItem]:
    """Each vote written out by name in one set of minutes, in order. Empty when it isn't this form of minutes."""
    text = _ALONE.sub(r"\1 ", (text or "").replace("\r", "").replace("\f", "\n"))
    formal = _FORMAL.search(text)
    text = text[formal.start() :] if formal else text
    council, mayor = members_present(text)
    if len(council) < 3:
        return []
    known = {_last(n): n for n in [*council, *mayor]}
    if len(known) != len(council) + len(mayor):
        return []  # two members with one last name: a vote couldn't be told apart
    lines = text.splitlines()
    items: list[RecordedItem] = []
    i = prev_end = 0
    while i < len(lines):
        first = _LIST.match(lines[i])
        if not first or first.group(1).lower() not in ("ayes", "yeas"):
            i += 1
            continue
        lists, end, clean = _names(lines, i, known)
        heading = _heading_before(lines, i)
        asked = "\n".join(lines[prev_end:i])
        after = _flat(" ".join(x for x in lines[end : end + 9] if not _PAGE_LINE.search(x)))
        start, i, prev_end = i, max(end, i + 1), end
        title = _title(heading, asked)
        if not title or _PROCEDURE.search(asked.rsplit("following results", 1)[-1] if "called for vote" in asked else asked):
            adopting = "moved for the adoption" in _flat(asked) or "motion for their immediate adoption" in _flat(asked)
            if not title or not adopting:
                continue
        votes = tuple(RollCallVote(n, v, BASIS) for v, names in lists.items() for n in names)
        yes, no = len(lists.get("yes", [])), len(lists.get("no", []))
        stated = _COUNT.search(after[:400])
        voters = {v.official_name for v in votes if v.official_name in council}
        agrees = (
            (yes, no) == (_digit(stated.group(1)), _digit(stated.group(2)))
            if stated else voters == set(council)
        )  # fmt: skip
        known_vote = bool(clean and agrees and votes and len({v.official_name for v in votes}) == len(votes))
        failed = bool(re.search(r"\b(?:motion|resolution|ordinance)\b[^.]{0,60}\b(?:failed|fails|defeated|denied)\b", after[:300]))
        items.append(RecordedItem(
            item_key=f"{len(items) + 1:03d}", title=title,
            text=_flat("\n".join(x for x in lines[max(start - 40, 0) : end] if not _PAGE_LINE.search(x)))[-4000:],
            result="failed" if failed or (known_vote and no >= yes) else "passed",
            yes_count=yes if known_vote else None, no_count=no if known_vote else None, names_known=known_vote,
            votes=votes if known_vote else (),
        ))  # fmt: skip
    return items


def _document(client: Any, url: str) -> tuple[str, int, str]:
    """(text, pages, method) of one PDF: its own words, or Tesseract's when it is a scan."""
    from scrapers.meetings.doctext import ocr_method, tesseract_pdf_text
    from scrapers.net.direct import get_with_direct_fallback

    resp = get_with_direct_fallback(client, url)
    resp.raise_for_status()
    import pymupdf

    with pymupdf.open(stream=resp.content, filetype="pdf") as doc:
        own, pages = "\n".join(p.get_text() for p in doc).strip(), doc.page_count
    if len(own) > 200:
        return own, pages, "pymupdf_text"
    text, pages = tesseract_pdf_text(resp.content)
    return text, pages, ocr_method(text)


TEXT_SQL = """
INSERT INTO bronze.bronze_meeting_document_text
    (jurisdiction_id, census_geoid, state_code, url, url_sha256, doc_type, meeting_date, content, content_length,
     word_count, page_count, extraction_method)
VALUES (%s, %s, %s, %s, %s, 'minutes', %s, %s, %s, %s, %s, %s)
ON CONFLICT (jurisdiction_id, url_sha256) DO NOTHING
"""
HELD_SQL = """
SELECT url_sha256, content FROM bronze.bronze_meeting_document_text
WHERE jurisdiction_id = %s AND doc_type = 'minutes' AND content IS NOT NULL
"""


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Read votes by name from a council's own minutes")
    ap.add_argument("--jurisdiction-id", required=True)
    ap.add_argument("--state", required=True, help="2-letter state code")
    ap.add_argument("--page", required=True, help="the government's own CivicPlus Agenda Center page")
    ap.add_argument("--body", default="City Council", help="the board's name in the list, and on our pages")
    ap.add_argument("--since", type=date.fromisoformat, default=date(2026, 1, 1))
    ap.add_argument("--limit", type=int, default=10, help="most new files to open")
    ap.add_argument("--dry-run", action="store_true", help="show the votes, write nothing")
    args = ap.parse_args(argv)
    import httpx
    import psycopg2
    from scrapers.net.direct import get_with_direct_fallback
    from scrapers.platforms.public_portals import meetings_from_agenda_center

    dsn = os.environ.get("NEON_DATABASE_URL_DEV")
    if not dsn:
        raise SystemExit("Set NEON_DATABASE_URL_DEV to the local warehouse")
    n_votes = opened = 0
    with psycopg2.connect(dsn) as conn, httpx.Client(
        follow_redirects=True, timeout=60.0, headers={"User-Agent": USER_AGENT}
    ) as client:  # fmt: skip
        with conn.cursor() as cur:
            cur.execute(HELD_SQL, [args.jurisdiction_id])
            held = {sha.strip(): content for sha, content in cur.fetchall()}
            if not args.dry_run:
                cur.execute(ITEM_DDL)
                cur.execute(ROLL_CALL_DDL)
        conn.commit()
        page = get_with_direct_fallback(client, args.page)
        page.raise_for_status()
        listed = [
            m for m in meetings_from_agenda_center(page.text, args.page, since=args.since)
            if m.minutes_url and m.meeting_date and (not m.body_name or args.body.lower() in m.body_name.lower())
        ]  # fmt: skip
        logger.info("{} sets of minutes listed since {}", len(listed), args.since)
        for m in sorted(listed, key=lambda m: str(m.meeting_date), reverse=True):
            sha = hashlib.sha256(m.minutes_url.encode()).hexdigest()
            text = held.get(sha)
            if text is None:
                if opened >= args.limit:
                    break
                time.sleep(PAUSE_SECONDS)
                opened += 1
                text, pages, method = _document(client, m.minutes_url)
                if not args.dry_run:
                    with conn.cursor() as cur:
                        cur.execute(TEXT_SQL, [
                            args.jurisdiction_id, args.jurisdiction_id.rsplit("_", 1)[-1], args.state.upper(), m.minutes_url,
                            sha, m.meeting_date, text, len(text), len(text.split()), pages, method,
                        ])  # fmt: skip
                    conn.commit()
            items = read_minutes_votes(text)
            for it in items:
                nos = [v.official_name for v in it.votes if v.vote == "no"]
                logger.info("{} {} {}-{} {} no={}", m.meeting_date, it.result, it.yes_count, it.no_count, it.title[:90], nos)
            if not args.dry_run:
                with conn.cursor() as cur:
                    n_votes += write_items(
                        cur, meeting_key=f"document:{sha}", jurisdiction_id=args.jurisdiction_id, state_code=args.state.upper(),
                        body_name=args.body, meeting_date=m.meeting_date, source_url=m.minutes_url,
                        fetched_at=datetime.now(UTC), items=items,
                    )  # fmt: skip
                conn.commit()
    logger.success("{} files opened, {} votes by name written{}", opened, n_votes, " (dry run)" if args.dry_run else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
