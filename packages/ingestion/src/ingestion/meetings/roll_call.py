"""Officials' roll-call votes from clerk minutes and spoken roll calls, by code rules only (#3299).

Many councils vote on an electronic board, so the transcript says only "item 43 passes" and the names are on screen.
Who voted how is in the clerk's minutes. Where a council votes aloud, the transcript has the roll call itself
("Councilor Williams?" "No."). This module reads both with rules, with no paid model (owner: "rules, then a Jev gate"):

* ``parse_minutes_roll_call(text)``: labelled lists ("AYES: Councilors Abbott, Smith and Lee. NAYS: Williams.
  ABSENT: None.") and one-name-per-line rolls ("Councilor Williams ...... No").
* ``parse_spoken_roll_call(turns)``: a clerk calling each name and the member answering, across caption turns or inside
  one turn.

Each vote is one ``RollCallVote``: the official's name as printed, with the title words in front removed ("Councilor
Williams" -> "Williams"), and the vote: yes, no, abstain, absent or recused. Officials acting in their role are public
record (AGENTS.md, Privacy), so their names and votes may be stored and shown.

``write_roll_call`` lands the rows in ``bronze.bronze_meeting_roll_call`` (one row per meeting, item and official).
Finding and fetching the minutes is a separate step (AGENTS.md scraping rules); this module reads text it is given.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

VOTES = ("yes", "no", "abstain", "absent", "recused")

TABLE = "bronze.bronze_meeting_roll_call"

DDL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    meeting_key   text        NOT NULL,
    item_key      text        NOT NULL,
    official_name text        NOT NULL,
    vote          text        NOT NULL CHECK (vote IN ('yes', 'no', 'abstain', 'absent', 'recused')),
    basis         text        NOT NULL,
    source_url    text,
    fetched_at    timestamptz NOT NULL,
    PRIMARY KEY (meeting_key, item_key, official_name)
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (meeting_key, item_key, official_name, vote, basis, source_url, fetched_at)
VALUES (%(meeting_key)s, %(item_key)s, %(official_name)s, %(vote)s, %(basis)s, %(source_url)s, %(fetched_at)s)
ON CONFLICT (meeting_key, item_key, official_name) DO UPDATE SET
    vote = EXCLUDED.vote, basis = EXCLUDED.basis, source_url = EXCLUDED.source_url, fetched_at = EXCLUDED.fetched_at
"""

# Words that open a list label, mapped to the vote they mean. Longest first so "NOT PRESENT" beats "PRESENT".
_LABELS: tuple[tuple[str, str], ...] = (
    ("not present", "absent"),
    ("not voting", "abstain"),
    ("in favor", "yes"),
    ("in favour", "yes"),
    ("abstentions", "abstain"),
    ("abstention", "abstain"),
    ("abstaining", "abstain"),
    ("abstained", "abstain"),
    ("abstains", "abstain"),
    ("abstain", "abstain"),
    ("recusals", "recused"),
    ("recusal", "recused"),
    ("recused", "recused"),
    ("opposed", "no"),
    ("against", "no"),
    ("absent", "absent"),
    ("excused", "absent"),
    ("nays", "no"),
    ("noes", "no"),
    ("nay", "no"),
    ("no", "no"),
    ("ayes", "yes"),
    ("yeas", "yes"),
    ("aye", "yes"),
    ("yea", "yes"),
    ("yes", "yes"),
)

# A spoken or per-line answer, mapped to the vote it means.
_ANSWERS: dict[str, str] = {
    "yes": "yes",
    "yeah": "yes",
    "yep": "yes",
    "aye": "yes",
    "yea": "yes",
    "affirmative": "yes",
    "no": "no",
    "nay": "no",
    "nope": "no",
    "negative": "no",
    "abstain": "abstain",
    "abstaining": "abstain",
    "abstains": "abstain",
    "absent": "absent",
    "excused": "absent",
    "recuse": "recused",
    "recused": "recused",
    "recusing": "recused",
}

_TITLE_WORDS = (
    "council president pro tem",
    "council president",
    "president pro tem",
    "vice president",
    "vice mayor",
    "vice chair",
    "vice-chair",
    "council members",
    "council member",
    "councilmembers",
    "councilmember",
    "councilwomen",
    "councilwoman",
    "councilmen",
    "councilman",
    "councilors",
    "councilor",
    "councillors",
    "councillor",
    "commissioners",
    "commissioner",
    "aldermen",
    "alderman",
    "alderpersons",
    "alderperson",
    "alderwoman",
    "supervisors",
    "supervisor",
    "trustees",
    "trustee",
    "selectmen",
    "selectman",
    "selectwoman",
    "legislators",
    "legislator",
    "members",
    "member",
    "president",
    "chairman",
    "chairwoman",
    "chairperson",
    "chair",
    "mayor",
    "dr.",
    "dr",
    "mr.",
    "mr",
    "mrs.",
    "mrs",
    "ms.",
    "ms",
    "miss",
    "honorable",
    "hon.",
)
_TITLE_RE = re.compile(
    r"^(?:(?:" + "|".join(re.escape(t) for t in _TITLE_WORDS) + r")\s+)+", re.IGNORECASE
)
_NONE_RE = re.compile(r"^(?:none|n/a|-?0-?|nil|zero|—|-)$", re.IGNORECASE)
_NAME_RE = re.compile(
    r"^[A-Z][A-Za-z'’.\-]*(?:\s+(?:[A-Z][A-Za-z'’.\-]*|de|la|van|von|del|da|di))*$"
)

_LABEL_ALT = "|".join(re.escape(lbl) for lbl, _ in _LABELS)
# "AYES: a, b and c" up to the next label or the end of the sentence block.
_LIST_RE = re.compile(
    r"(?<![A-Za-z])("
    + _LABEL_ALT
    + r")\s*(?:\(\s*\d+\s*\))?\s*[:\-–—]\s*(.*?)(?=(?:(?<![A-Za-z])(?:"
    + _LABEL_ALT
    + r")\s*(?:\(\s*\d+\s*\))?\s*[:\-–—])|\n\s*\n|$)",
    re.IGNORECASE | re.DOTALL,
)
_ANSWER_ALT = "|".join(sorted((re.escape(a) for a in _ANSWERS), key=len, reverse=True))
# "Councilor Williams ...... No" / "Williams: Aye" / "Commissioner Smith  Yes", one per line.
_LINE_RE = re.compile(
    r"^\s*(?P<name>[A-Z][A-Za-z'’.\- ]{1,60}?)\s*(?:[:\-–—.]+|\s{2,}|\t)\s*(?P<ans>"
    + _ANSWER_ALT
    + r")\s*\.?\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_SPOKEN_TITLE = (
    r"(?:"
    + "|".join(
        re.escape(t)
        for t in _TITLE_WORDS
        if not t.endswith("s") or t in ("mrs", "mrs.", "ms", "ms.")
    )
    + r")"
)
# "Councilor Williams? No." inside one caption text.
_SPOKEN_INLINE_RE = re.compile(
    r"(?P<title>"
    + _SPOKEN_TITLE
    + r")\s+(?P<name>[A-Z][A-Za-z'’\-]+(?:\s+[A-Z][A-Za-z'’\-]+)?)\s*[?.:]\s*"
    r"(?P<ans>" + _ANSWER_ALT + r")\s*[.!]?\s*(?=$|" + _SPOKEN_TITLE + r"\s)",
    re.IGNORECASE,
)
# A clerk's turn that is only a title and a name ("Councilor Williams?").
_CALL_RE = re.compile(
    r"^\s*(?P<title>"
    + _SPOKEN_TITLE
    + r")\s+(?P<name>[A-Z][A-Za-z'’\-]+(?:\s+[A-Z][A-Za-z'’\-]+)?)\s*[?.,:]?\s*$",
    re.IGNORECASE,
)
# An honorific's or an initial's full stop ("Mr. Park", "J. Smith", "Lee, Jr.") doesn't end a list.
_HONORIFIC_DOT_RE = re.compile(r"\b(Mr|Mrs|Ms|Dr|Hon|Jr|Sr|St|[A-Z])\.")
# An answer turn is only the answer ("Yes." "Aye, sir."), never a sentence that starts with one ("No, I disagree").
_ANSWER_TURN_RE = re.compile(
    r"^\s*(?P<ans>"
    + _ANSWER_ALT
    + r")\s*(?:,?\s*(?:sir|ma'?am|madam clerk|mr\.? clerk))?\s*[.!]?\s*$",
    re.IGNORECASE,
)
_SUFFIX_RE = re.compile(r"^(?:Jr|Sr|II|III|IV)\.?$")
# Words that make a line an agenda or attendance line, never an official's name ("Public Comment: No").
_NOT_A_NAME = {
    "motion",
    "second",
    "seconded",
    "public",
    "comment",
    "comments",
    "item",
    "items",
    "agenda",
    "consent",
    "vote",
    "votes",
    "roll",
    "call",
    "resolution",
    "ordinance",
    "minutes",
    "approved",
    "approval",
    "carried",
    "failed",
    "total",
    "council",
    "city",
    "county",
    "board",
    "commission",
    "action",
    "adjourn",
    "adjourned",
    "quorum",
    "present",
    "staff",
    "attorney",
    "clerk",
    "manager",
    "budget",
    "report",
    "discussion",
    "hearing",
    "amendment",
}
# A list label counts only where a record starts one: a line start, or after a sentence's end.
_LABEL_START_RE = re.compile(r"(?:^|[\n.;:)]\s*|\d\.\s*)$")


@dataclass(frozen=True)
class RollCallVote:
    official_name: str
    vote: str
    basis: str  # minutes_list, minutes_line, spoken_inline or spoken_turns


def clean_name(raw: str) -> str | None:
    """The name as printed with leading titles, stray punctuation and a trailing role note removed; None if not a name."""
    s = re.sub(r"\s+", " ", raw).strip(" \t\r\n.,;:*•-–—")
    s = re.sub(r"\s*\((?:[^)]*)\)\s*$", "", s)  # "Williams (via phone)"
    s = _TITLE_RE.sub("", s).strip(" .,;:")
    if not s or _NONE_RE.match(s) or not _NAME_RE.match(s) or len(s) > 60:
        return None
    if s.lower() in _ANSWERS or any(s.lower() == lbl for lbl, _ in _LABELS):
        return None
    if any(w.lower().strip(".") in _NOT_A_NAME for w in s.split()):
        return None
    return s


def split_names(block: str) -> list[str]:
    """Names in a list block: commas, semicolons, "and" and line breaks separate them."""
    block = re.sub(r"\s+", " ", block).strip()
    if not block or _NONE_RE.match(block.strip(" .")):
        return []
    parts = re.split(r"\s*(?:,|;|\band\b|&|\n)\s*", block)
    joined: list[str] = []
    for p in parts:
        if joined and _SUFFIX_RE.match(p.strip(" .")):
            joined[-1] = f"{joined[-1]}, {p.strip()}"  # "Lee, Jr." is one official
        else:
            joined.append(p)
    names: list[str] = []
    for p in joined:
        base, _, suffix = p.partition(", ")
        n = clean_name(base)
        if n and suffix:
            n = f"{n}, {suffix.strip(' .')}"
        if n and n not in names:
            names.append(n)
    return names


def _label_vote(label: str) -> str:
    lab = label.lower()
    for key, vote in _LABELS:
        if lab == key:
            return vote
    raise ValueError(label)


def _dedupe(votes: Iterable[RollCallVote]) -> list[RollCallVote]:
    """One vote per official. A name listed twice with the same vote counts once; a name with two different votes is
    dropped (the record contradicts itself, so neither vote is shown)."""
    first: dict[str, RollCallVote] = {}
    conflicted: set[str] = set()
    for v in votes:
        key = v.official_name.lower()
        if key in first and first[key].vote != v.vote:
            conflicted.add(key)
        first.setdefault(key, v)
    return [v for k, v in first.items() if k not in conflicted]


def parse_minutes_roll_call(text: str) -> list[RollCallVote]:
    """Votes in one item's roll call in clerk minutes. Labelled lists first; if none, one name per line."""
    votes: list[RollCallVote] = []
    text = text or ""
    for m in _LIST_RE.finditer(text):
        if not _LABEL_START_RE.search(text[: m.start()]):
            continue  # "voted in favor: ..." in prose is not a roll-call list
        vote = _label_vote(m.group(1))
        # Keep an honorific's or initial's full stop out of the sentence split, then put it back in the name.
        body = _HONORIFIC_DOT_RE.sub("\\1\u2024", m.group(2))
        body = body.split(".")[0].replace("\u2024", ".")
        lines = body.split("\n")
        kept = lines[0]
        for nxt in lines[1:]:
            if re.search(r"(?:,|\band|&)\s*$", kept):
                kept = f"{kept} {nxt}"
            else:
                break
        for name in split_names(kept):
            votes.append(RollCallVote(name, vote, "minutes_list"))
    if votes:
        return _dedupe(votes)
    for m in _LINE_RE.finditer(text or ""):
        name = clean_name(m.group("name"))
        if name:
            votes.append(
                RollCallVote(name, _ANSWERS[m.group("ans").lower()], "minutes_line")
            )
    return _dedupe(votes)


def parse_spoken_roll_call(turns: Sequence[str]) -> list[RollCallVote]:
    """Votes in a roll call read aloud: inside one caption turn, or a call turn followed by an answer turn."""
    votes: list[RollCallVote] = []
    for i, text in enumerate(turns):
        found = False
        for m in _SPOKEN_INLINE_RE.finditer(text or ""):
            name = clean_name(m.group("name"))
            if name:
                votes.append(
                    RollCallVote(
                        name, _ANSWERS[m.group("ans").lower()], "spoken_inline"
                    )
                )
                found = True
        if found:
            continue
        call = _CALL_RE.match(text or "")
        if call and i + 1 < len(turns):
            ans = _ANSWER_TURN_RE.match(turns[i + 1] or "")
            name = clean_name(call.group("name"))
            if ans and name:
                votes.append(
                    RollCallVote(
                        name, _ANSWERS[ans.group("ans").lower()], "spoken_turns"
                    )
                )
    return _dedupe(votes)


def tally(votes: Iterable[RollCallVote]) -> tuple[int, int]:
    """(yes, no) counts, to check a parsed roll call against the tally the record states."""
    vs = list(votes)
    return sum(v.vote == "yes" for v in vs), sum(v.vote == "no" for v in vs)


def matches_tally(
    votes: Iterable[RollCallVote], ayes: int | None, nays: int | None
) -> bool:
    """True when the parsed roll call agrees with a stated tally (a missing count is not checked)."""
    y, n = tally(votes)
    return (ayes is None or y == ayes) and (nays is None or n == nays)


def write_roll_call(
    conn: Any,
    *,
    meeting_key: str,
    item_key: str,
    votes: Sequence[RollCallVote],
    source_url: str | None,
    fetched_at: datetime,
    create: bool = True,
) -> int:
    """Upsert one item's roll call into bronze. Returns the rows written."""
    cur = conn.cursor()
    try:
        if create:
            cur.execute(DDL)
        for v in votes:
            if v.vote not in VOTES:
                raise ValueError(f"unknown vote {v.vote!r}")
            cur.execute(
                UPSERT_SQL,
                {
                    "meeting_key": meeting_key,
                    "item_key": item_key,
                    "official_name": v.official_name,
                    "vote": v.vote,
                    "basis": v.basis,
                    "source_url": source_url,
                    "fetched_at": fetched_at,
                },
            )
    finally:
        cur.close()
    conn.commit()
    return len(votes)
