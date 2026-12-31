"""What is on an agenda, in its own words (#5814): up to three items for a meeting's card.

``doctext`` keeps the text of the agendas and minutes governments post. This module picks the items a neighbour would look
for out of an agenda's text (an ordinance, a public hearing, a rezoning, a contract) with plain rules, no model:

1. The text is split into items at its own numbering ("8.", "E.1.", "(a)") and blank lines.
2. An item is kept only when it names something to decide or hear. Roll call, minutes, reports, public comment, closed
   sessions, bills to pay and anything about one person's job are left out.
3. An item the shared privacy filter would change (a person's name, a home address), or that touches health or another
   sensitive matter, is left out whole. The full text stays in bronze; only what passes is written here.

An agenda whose items can't be told apart gives none. Nothing is guessed, summed up or filled in: words are only taken off the
front ("Discuss and take action on") and the end, and an item in capitals is set in title case.

    python -m scrapers.platforms.agenda_items [--limit N] [--redo] [--workers N]

SOURCE : bronze.bronze_meeting_document_text (doc_type 'agenda').
TARGET : bronze.bronze_meeting_agenda_item, one row per agenda read (PK url_sha256); ``items`` is empty when none was found.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from typing import Any

from core_lib.privacy.given_names import given_names
from core_lib.privacy.names import default_redactor
from core_lib.privacy.sensitive import is_sensitive
from loguru import logger

from scrapers.suiteone.scrape import _resolve_dsn
from scrapers.youtube.schema_guard import is_base_table, set_local_lock_timeout

#: Raise it when a rule changes: every agenda is then read again.
RULES_VERSION = 5
MAX_ITEMS = 3
MAX_CHARS = 150
MIN_CHARS = 18
#: The agenda itself; what follows in a long packet is staff reports and exhibits.
READ_CHARS = 20_000

_MARK = r"(?:\(?(?:\d{1,3}|[A-Za-z]|[ivxIVX]{1,5})(?:[.\-]\d{1,3}|\.[A-Za-z](?=[.)\s]))*[.)]|\d{1,2}(?:\.\d{1,2})+|[•▪●○◦‣*\-–])"
_MARK_ALONE = re.compile(rf"^{_MARK}$")
_MARK_FIRST = re.compile(rf"^{_MARK}\s+(?=\S)")

#: Something to decide or hear, best first. The number is its place when an agenda has more than three.
_SUBSTANCE: tuple[tuple[int, re.Pattern[str]], ...] = tuple(
    (rank, re.compile(pattern, re.IGNORECASE))
    for rank, pattern in (
        (1, r"\b(?:moratorium|data cent(?:er|re)s?|short[- ]term rentals?|eminent domain|annex(?:ation|ing)?|re-?zon(?:e|ing)|millage|"
            r"property tax|tax (?:rate|levy|increase)|bond (?:issue|issuance|election|sale|ordinance|resolution)|surveillance|"
            r"license plate|affordable housing|homeless\w*|rate (?:increase|study|change)s?|tax (?:increment|abatement)|(?:fy|fiscal year|annual|"
            r"20\d\d) ?[\w\-/ ]{0,12}budget)\b"),
        (2, r"\b(?:public hearing (?:on|for|to|regarding|concerning|and)|ordinance|zoning|text amendment|comprehensive plan|master plan|"
            r"general plan|subdivision|preliminary plat|site plan|development agreement|(?:conditional|special) use|variance|"
            r"right[- ]of[- ]way)\b"),
        (3, r"\b(?:resolution|contracts?|agreements?|memorandum of understanding|award(?:ing)? (?:of )?(?:the )?bid|bids? for|purchase|"
            r"grant (?:application|agreement|award|funding)|lease (?:of|with|agreement)|construction (?:of|contract|services|project)|improvements? (?:project|program|plan|grant)|(?:roof|bridge|sewer|water|pipe|playground|equipment) \w* ?replacement|policy|franchise|"
            r"budget (?:amendment|adjustment|workshop|hearing))\b"),
        # Everyday matters with no ordinance or contract in their words ("Parking times on Lane Park Road").
        (4, r"\b(?:parking|streets?|roads?|sidewalks?|crosswalks?|traffic|speed limits?|stop signs?|bike|trails?|parks?|playgrounds?|library|"
            r"trash|recycling|garbage|stormwater|drainage|flood\w*|sewer|water|noise|trees?|remote work|fire station|police|ambulance|"
            r"schools?|housing|surplus property|liquor license|fees?|taxes|budget|solar|broadband|cemetery|airport|transit|bus)\b"),
    )
)
_ROUTINE = re.compile(
    r"\b(?:minutes|roll call|pledge|invocation|moment of silence|call(?:ed)? to order|adjourn\w*|quorum|"
    r"(?:public|citizens?'?|audience|visitor|resident) (?:comments?|input|participation|forum|to be heard)|open forum|"
    r"approv\w+ (?:of )?(?:the )?(?:consent |meeting |regular |amended )*agenda|agenda (?:approval|amendments?|changes)|consent (?:agenda|calendar) ?$|"
    r"closed (?:session|meeting)|executive session|attorney[- ]client|litigation|legal counsel|"
    r"real property|real estate|exchange,|claims|accounts payable|payroll|warrants?|vouchers?|check register|pay(?:ment of)? (?:the )?bills|treasurer'?s|financial (?:report|statement)s?|"
    r"proclamations?|recogni\w+|presentation of (?:colors|awards?)|swear\w*|oath|"
    r"personnel|confirm\w*|classifications?|certif(?:y|ies|ied)|employ(?:ee|ment)s?|resignations?|retirements?|retire[ed]*|hir(?:e|ed|ing)|appoint\w*|re-?appoint\w*|nominat\w*|interviews?|"
    r"leave of absence|terminations?|transfers? of (?:personnel|staff)|volunteers?|substitutes?|stipends?|salar(?:y|ies) (?:of|for)|"
    r"students?|expulsions?|suspensions?|field trips?|scholarships?|"
    r"damages?|invoices?|code of conduct|americans with disabilities|accommodations?|pursuant to (?:the )?(?:texas|open)|livestream|zoom|webinar|"
    r"gov(?:ernment|['’]?t)\.? code|related actions|following (?:zoning )?(?:cases|items)|voter registration|"
    r"next (?:regular )?meeting|future agenda|email|https?|www)\b|@",
    re.IGNORECASE,
)
#: A sentence of the notice around the agenda ("All items under the consent agenda are ..."), not an item on it.
_NOTICE = re.compile(
    r"\b(?:will be (?:held|enacted|considered|limited|heard)|may (?:be|address|attend|submit|speak|contact)|members of the public|"
    r"any(?:one|person| person| member)|persons? (?:wishing|desiring|with)|please|you |your |shall be|is posted|are (?:considered|available|welcome)|"
    r"in accordance with|if you|(?:is|are|was|were|has|have|had|can|must|should|will|does|did|said|says|explained|reported|stated|noted|asked|indicated|"
    r"provided|reviewed|discussed|informed|told|seconded|moved|motioned|carried) (?!vote\b)|\.(?:pdf|docx?|xlsx?|pptx?)|to be placed|copies of|speakers?)\b",
    re.IGNORECASE,
)
#: One household's or one owner's case. The person asking is often named in a way no filter can tell from a firm
#: ("Scott and Lee Doe - Variance"), so these are left out whole.
_ONE_PERSONS_CASE = re.compile(
    r"\b(?:variances?|applicants?|petition(?:er|ed)?s?|appellants?|claimants?|appeal(?:s|ing)? (?:of|by|from)|filed by|submitted by|"
    r"appli(?:cation|ed) (?:from|of|by)|request(?:s|ed|ing)? (?:of|by|from)|on behalf of|property owners?|owners?:|owned by|"
    r"home occupation|setbacks?|easements?|demoli\w+|nuisances?|liens?|code enforcement|abatement of)\b",
    re.IGNORECASE,
)
#: "... by Jane Roe" and "Zoning update - Jane Roe" end in the name of whoever asked or speaks.
_ENDS_IN_A_NAME = re.compile(r"(?:\bby|[-–—:,(])\s*([A-Z][a-z]+)(?: [A-Z]\.)? [A-Z][A-Za-z'’\-]+\)?$")
#: Who put the item on the list ("submitted by Jane Roe, City Manager, on 5/20/2026,"): a clerk's note, not the item.
_CLERKS_NOTE = re.compile(r",?\s*\(?submitted by [^,]{3,40}, [A-Za-z ]{3,40},(?: (?:on|dated))? \d{1,2}/\d{1,2}/\d{2,4},?", re.IGNORECASE)
_AFTER_THE_ITEM = re.compile(r"\s+(?:[\w-]+\s+)?Sponsors?:.*$|\s+Page \d+ .*$", re.DOTALL)
#: The file's own number in front of the words ("25 - 407 ", "260974 ", "26-1316 ", "191 PH-"). A year, a size or a time stays.
_FILE_NUMBER = re.compile(
    r"^(?:(?!(?:19|20)\d\d(?:\s?[-–/]\s?(?:19|20)?\d\d)?\s)(?!(?:19|20)\d\d\s?[-–/])(?:\d{4,}|\d{2,4}(?:\s?[-–]\s?\d{2,})+)|"
    r"\d{1,3}(?=\s+(?:consider|resolution|ordinance|public hearing|a resolution|an ordinance|an act|(?:ph|res|reso|ord|act|ima|local law)\b)))"
    r"\s*[-–:]?\s*(?:(?:PH|RESO?|ORD|ACT)\s?-\s?)?(?=[A-Za-z])",
    re.IGNORECASE,
)
#: Where the agenda ends and the papers behind it start: a resolution's text, or the last meeting's minutes.
_PAPERS_BEHIND = re.compile(r"\bWHEREAS\b|^\s*MINUTE BOOK\b|^\s*(?:DRAFT )?MINUTES OF THE\b|\bmet (?:informally |in (?:regular|special) )", re.MULTILINE)
#: Written afterwards, about what happened: minutes, not an agenda.
_AFTERWARDS = re.compile(r"^(?:requested|discussed|approved|suggested|presented|stated|explained|this (?:ordinance|resolution|policy))\b|\b(?:suggested|requested|recommended|agreed) that\b", re.IGNORECASE)
#: "- Steve Doe, City Manager" at the end: who presents the item.
_PRESENTER = re.compile(r"\s*[-–—(]\s*([A-Z][a-z]+)(?: [A-Z]\.?)? [A-Z][A-Za-z'’\-]+(?:, [A-Z][A-Za-z ]{2,40})?\)?$")
#: How an item with no number of its own begins. Other loose lines are headings, menus and notices.
_OPENS = re.compile(
    r"^(?:(?:an?|the|first|second|third|final|proposed) )*(?:ordinance|resolution|public hearing|hearing on|approv|adopt|consider|discuss|award|amend|"
    r"authoriz|accept|contract with|agreement|memorandum|re-?zon|annex|purchase|request (?:for|to|by|from)|recommend|presentation|introduction|"
    r"zoning|conditional use|special use|variance|site plan|(?:preliminary |final )?plat|budget|establish|\d{4}[- ]?(?:\d{2,4})? budget|fy ?\d)",
    re.IGNORECASE,
)
#: Only the name of a group or a department, or a heading with nothing under it.
_HEADING = re.compile(r"(?:committee|commission|subcommittee|council|board|department|division|authority|report|update|workshop|documents?|ordinances|resolutions|policy|zoning|plan)$|(?:board|commission|committee) of [a-z ]+$|^zoning cases", re.IGNORECASE)
_WEBSITE_MENU = re.compile(r"skip to (?:main )?(?:content|menu|navigation)", re.IGNORECASE)
_LEAD = re.compile(
    r"^(?:[/,&]\s*|(?:recommend(?:ation|ed|s)?|introduction of|presentation|review|discussion?|discuss|consider(?:ation)?|hold|conduct|receive|deliberat\w+|possible|and|or|"
    r"(?:possible |take |any |appropriate |potential )*(?:action|vote)|take|approval|approve|adopt(?:ion)?|motion to|request(?: for)?|"
    r"staff recommends)(?![A-Za-z])\s*)*"
    r"(?:(?:regarding|relating to|concerning|related to|on|of|to|for)\b|[:\-–])?\s*(?:(?:the approval of|approving|approval of|approve|the adoption of|adoption of|adopting|a|an|the)\b)?\s*",
    re.IGNORECASE,
)
_CASE_NUMBER_ONLY = re.compile(r"^(?:ordinance|resolution|bill|case|contract|agreement)s?\s*(?:no\.?|number|#)?\s*[\w\-./]*\.?$", re.IGNORECASE)
_SMALL = frozenset(["a", "an", "and", "as", "at", "by", "for", "from", "in", "into", "nor", "of", "on", "or", "per", "the", "to", "via", "with"])
_CAPS_KEPT = frozenset(
    ["ada", "arpa", "cdbg", "cip", "cup", "dot", "ems", "epa", "fema", "fy", "hoa", "hud", "hvac", "id", "ii", "iii", "iv", "it", "llc", "lp", "mou", "moa", "pud", "rfp", "rfq", "row", "suv", "tif", "tiff", "us", "usa", "usda", "vfw", "wwtp"]
)


def _lines(text: str) -> list[str]:
    return [re.sub(r"[ \t\u00a0\u00ad]+", " ", line).strip() for line in text.split("\n")]


def split_items(text: str) -> list[tuple[bool, str]]:
    """The agenda's items: each starts at its own number or letter (True), or after a blank line (False), and runs until the next."""
    out: list[tuple[bool, str]] = []
    current: list[str] = []
    numbered = False

    def close() -> None:
        if current:
            out.append((numbered, re.sub(r"(?<=[a-z])- (?=[a-z])", "", " ".join(current))))
            current.clear()

    after_mark = False
    for line in _lines(text[:READ_CHARS]):
        if _MARK_ALONE.match(line):
            close()
            after_mark = True
            continue
        if not line:
            # A number on its own line is often followed by a blank one, then its words.
            # A long line with no full stop goes on after a page break or a stray blank line.
            if not after_mark and not (numbered and current and len(current[-1]) >= 70 and current[-1][-1] not in ".;:"):
                close()
            continue
        if _MARK_FIRST.match(line):
            close()
            line = _MARK_FIRST.sub("", line)
            numbered = True
        elif after_mark:
            numbered = True
        elif not current:
            numbered = False
        elif _starts_anew(current, line, numbered):
            close()
            numbered = False
        after_mark = False
        current.append(line)
    close()
    return out


def _starts_anew(current: list[str], line: str, numbered: bool) -> bool:
    """A line with no number that is not the rest of the one before it."""
    before = current[-1]
    if before.endswith((",", "-", ";", "&", "/")) or re.search(r"\b(?:and|or|of|the|to|for|in|on|with|by|at|from|a|an|no\.?)$", before, re.IGNORECASE):
        return False
    if before.isupper() != line.isupper() and any(c.isalpha() for c in line):
        return True
    ended = before.endswith(":") or re.search(r"[a-z0-9)]{3}\.$", before) is not None
    return ended or (not numbered and len(before) < 60 and line[:1].isupper())


def _title_case(text: str) -> str:
    """An item in capitals, readable. Which words are names can't be told from capitals, so every main word keeps one."""

    def word(m: re.Match[str]) -> str:
        w, low = m.group(0), m.group(0).lower()
        if low in _CAPS_KEPT or (len(w) > 1 and not re.search(r"[aeiouy]", low) and low not in {"st", "mr", "ms", "dr", "nd", "rd", "th"}):
            return w
        if low in _SMALL and m.start() > 0 and text[m.end() : m.end() + 1] != ".":
            return low
        return w[0] + low[1:]

    return re.sub(r"[A-Z][A-Z'’]*", word, text)


def tidy(item: str) -> str:
    """The item's own words, without the opening every item on the list shares, cut at a word when long."""
    said = re.sub(r"\s+", " ", item).strip(" .;:-–/")
    said = re.sub(r"\s*\([A-Z]{2,5}-\s?\d{2,4}-\d+\)(?:\.? P\d+)?", "", said)  # a clerk's file code
    who = _PRESENTER.search(said)
    if who and who.group(1).lower() in given_names():
        said = said[: who.start()]
    said = _FILE_NUMBER.sub("", re.sub(r"\.{4,}.*$", "", said).strip(" .;:-–/"))
    short = re.sub(r"^(?:an?|the) ", "", _LEAD.sub("", said).strip(), flags=re.IGNORECASE)
    if len(short) >= MIN_CHARS:
        said = short
    # "Resolution No. 2026-12, a Resolution adopting ..." says it twice.
    said = re.sub(r"^(resolution|ordinance)\s*(?:no\.?|number|#)?\s*[#\w.\-]*\d[\w.\-]*\s*[-–:,.]*\s*(?:an?\s+)?(?=\1\b)", "", said, flags=re.IGNORECASE)
    letters = [c for c in said if c.isalpha()]
    if letters and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        said = _title_case(said)
    said = said[:1].upper() + said[1:]
    if len(said) > MAX_CHARS:
        first = re.match(rf"^(.{{40,{MAX_CHARS}}}?[^A-Z. ]{{3}})[.;] ", said)
        said = first.group(1) if first else said[: MAX_CHARS - 1].rsplit(" ", 1)[0].rstrip(" ,;:-–") + "…"
    return re.sub(r"[\s,;]+(?:and|or|of|the|to|for|with|by|in|on)?$", "", said)


def _rank(item: str) -> int | None:
    if len(item) < MIN_CHARS or len(item) > 900 or _ROUTINE.search(item) or _NOTICE.search(item[:300]):
        return None
    words = len(re.findall(r"[A-Za-z]{3,}", item))
    if item.count("(") < item.count(")") or item.startswith("("):
        return None
    if _AFTERWARDS.search(item) or re.search(r"^zoning district:|\bbeing a resurvey|property line|square feet$|^[\w ]+ \((?:\w+ \d{1,2}, )?\d{4}\)$", item, re.IGNORECASE):
        return None
    if _ONE_PERSONS_CASE.search(item) or len(re.findall(r"\d", item)) > len(item) * 0.3:
        return None
    if words < 3 or _CASE_NUMBER_ONLY.match(item) or (words < 6 and _HEADING.search(item)) or re.search(r"\d [NSEW]$", item):
        return None
    return next((rank for rank, pattern in _SUBSTANCE if pattern.search(item)), None)


def is_private(item: str) -> bool:
    """The shared filter would take something out of it, or it touches a sensitive matter. Read as written and, for an item in
    capitals, in title case too: a name in capitals doesn't look like one."""
    couple = re.search(r"\b([A-Z][a-z]+) (?:and|&) ([A-Z][a-z]+) [A-Z]", item)
    if couple and any(name.lower() in given_names() for name in couple.groups()):
        return True
    ends = _ENDS_IN_A_NAME.search(item)
    if ends and (ends.group(0).lower().startswith("by") or ends.group(1).lower() in given_names()):
        return True
    redactor = default_redactor()
    for said in {item, _title_case(item) if item.upper() == item else item}:
        if is_sensitive(said) or redactor.redact(said) != said:
            return True
    return False


def agenda_items(text: str | None) -> list[str]:
    """Up to three items, in the agenda's order; empty when none can be told from the notices around them."""
    whole = text or ""
    behind = _PAPERS_BEHIND.search(whole)
    # The agenda first; what is behind it only when the agenda itself gives nothing.
    return (behind and _pick_items(whole[: behind.start()])) or _pick_items(whole)


def _pick_items(text: str) -> list[str]:
    found: list[tuple[int, int, str]] = []
    seen: set[str] = set()
    menu = bool(_WEBSITE_MENU.search(text[:3000]))
    for i, (numbered, item) in enumerate(split_items(text)):
        item = _AFTER_THE_ITEM.sub("", _CLERKS_NOTE.sub("", item)).strip()
        said = tidy(item)
        rank = _rank(said)
        if rank is None or _rank(item) is None or (not numbered and (rank == 4 or menu or not _OPENS.match(item))):
            continue
        key = re.sub(r"\W+", "", said.lower())[:60]
        if any(key.startswith(k[:35]) for k in seen) or is_private(said):
            continue
        seen.add(key)
        found.append((rank, i, said))
    best = sorted(found)[:MAX_ITEMS]
    return [said for _, _, said in sorted(best, key=lambda f: f[1])]


_TABLE = "bronze.bronze_meeting_agenda_item"
_DDL = f"""
CREATE TABLE IF NOT EXISTS {_TABLE} (
    jurisdiction_id text NOT NULL,
    url_sha256      char(64) NOT NULL,
    url             text NOT NULL,
    items           text[] NOT NULL,
    rules_version   integer NOT NULL,
    read_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (jurisdiction_id, url_sha256)
);
COMMENT ON TABLE {_TABLE} IS
    'Up to three items per agenda, in its own words, picked by rules and passed by the privacy filter (#5814)';
"""
# An agenda whose text was read again since, or read under older rules, is picked again. Under 200 characters is a blank page.
_TODO_SQL = f"""
SELECT t.jurisdiction_id, t.url_sha256, t.url, t.content
FROM bronze.bronze_meeting_document_text t
LEFT JOIN {_TABLE} i USING (jurisdiction_id, url_sha256)
WHERE t.doc_type = 'agenda' AND t.content_length >= 200
  AND (%(redo)s OR i.url_sha256 IS NULL OR i.rules_version <> %(version)s OR i.read_at < t.extracted_at)
ORDER BY t.meeting_date DESC NULLS LAST
"""
_SAVE_SQL = f"""
INSERT INTO {_TABLE} (jurisdiction_id, url_sha256, url, items, rules_version) VALUES %s
ON CONFLICT (jurisdiction_id, url_sha256) DO UPDATE SET
    url = EXCLUDED.url, items = EXCLUDED.items, rules_version = EXCLUDED.rules_version, read_at = now()
"""


def _pick(row: tuple[str, str, str, str]) -> tuple[str, str, str, list[str], int]:
    jurisdiction_id, sha, url, content = row
    return jurisdiction_id, sha, url, agenda_items(content), RULES_VERSION


def _rows(cur: Any, workers: int) -> Iterator[tuple[str, str, str, list[str], int]]:
    if workers == 1:
        yield from map(_pick, cur)
        return
    with ProcessPoolExecutor(workers) as pool:
        while rows := cur.fetchmany(500):  # a batch at a time, so the texts don't pile up in memory
            yield from pool.map(_pick, rows, chunksize=25)


def run(dsn: str, limit: int | None = None, redo: bool = False, workers: int = 1) -> tuple[int, int]:
    """(agendas read, agendas with items). Nothing is fetched: the text is already in the warehouse."""
    import psycopg2
    from psycopg2.extras import execute_values

    read = found = 0
    started = time.monotonic()
    reading, writing = psycopg2.connect(dsn), psycopg2.connect(dsn)
    try:
        if not is_base_table(writing, _TABLE):  # no DDL on a table others are reading (#5725)
            with writing, writing.cursor() as w:
                set_local_lock_timeout(w)
                w.execute(_DDL)
        with reading.cursor("agenda_text") as cur:
            cur.itersize = 200
            cur.execute(_TODO_SQL + (" LIMIT %(limit)s" if limit else ""), {"redo": redo, "version": RULES_VERSION, "limit": limit})
            batch: list[tuple[str, str, str, list[str], int]] = []

            def save() -> None:
                if batch:
                    with writing, writing.cursor() as w:
                        execute_values(w, _SAVE_SQL, batch, template="(%s, %s, %s, %s::text[], %s)")
                    batch.clear()

            for row in _rows(cur, workers):
                read += 1
                found += bool(row[3])
                batch.append(row)
                if len(batch) >= 500:
                    save()
                    logger.info("{:,} agendas read, {:,} with items, {:.0f} s", read, found, time.monotonic() - started)
            save()
    finally:
        reading.close()
        writing.close()
    return read, found


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Pick up to three items from each agenda's text, by rules; nothing is fetched.")
    p.add_argument("--limit", type=int, default=None, help="cap agendas this run")
    p.add_argument("--redo", action="store_true", help="read every agenda again, not only new or changed ones")
    p.add_argument("--workers", type=int, default=1, help="agendas picked at once (default 1)")
    p.add_argument("--dsn", default=None, help="Postgres DSN (default: the local warehouse)")
    args = p.parse_args(argv)
    read, found = run(args.dsn or _resolve_dsn(), args.limit, args.redo, max(args.workers, 1))
    logger.success("Read {:,} agendas; items from {:,} ({:.0f}%).", read, found, 100.0 * found / read if read else 0.0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
