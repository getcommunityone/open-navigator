"""The other actions a meeting took, for its page (#5821).

``event_decision`` holds the decisions people argued over. A meeting also decides things nobody argues about, and those
are in two other tables:

- ``event_uncontested_item``: what our own reading of the recording lists as passed without debate.
- ``openpublica_meeting_vote``: the outcomes in Open Publica's summary of the same meeting, used only when our reading
  lists none.

Only results are kept (approved, denied, put off, sent on). An item that was heard, noted or announced decided nothing,
and neither did approving the minutes. A case that is already one of the meeting's decisions is not listed twice.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Any, Literal

from pydantic import BaseModel

UNCONTESTED_SQL = """
    SELECT event_uncontested_item_id, headline, outcome, vote
    FROM event_uncontested_item
    WHERE event_meeting_id = $1
    ORDER BY item_id, event_uncontested_item_id
"""
OPENPUBLICA_VOTES_SQL = """
    SELECT openpublica_meeting_vote_id, item_label, item_key, outcome, yes_count, no_count, is_unanimous, outcome_text
    FROM openpublica_meeting_vote
    WHERE meeting_id = $1
    ORDER BY vote_index
"""
# The same outcomes for a page that knows only the recording: Open Publica's copy of it, as the meeting's page finds it.
OPENPUBLICA_VOTES_BY_VIDEO_SQL = """
    SELECT v.item_key, v.outcome, v.yes_count, v.no_count
    FROM openpublica_meeting_vote v
    WHERE v.meeting_id = (
        SELECT o.meeting_id
        FROM meeting_source_map k
        JOIN meeting_openpublica o ON o.meeting_id = substr(k.source_id, length('openpublica:') + 1)
        WHERE k.meeting_key = (SELECT meeting_key FROM meeting_source_map WHERE source_id = $1)
          AND k.source = 'openpublica' AND NULLIF(btrim(o.summary), '') IS NOT NULL
        ORDER BY CASE k.match_rule WHEN 'same_recording' THEN 0 WHEN 'same_clip' THEN 1 ELSE 2 END,
                 k.match_score DESC NULLS LAST, o.meeting_id
        LIMIT 1
    )
"""
# Votes the recording answers one by one ("Voting, Mr. P. Yes. Yes. No. ... Petition is approved"), in order.
SPOKEN_VOTES_SQL = """
    SELECT result, ayes, nays
    FROM meeting_vote
    WHERE video_id = $1 AND call_text ~* '^voting' AND ayes IS NOT NULL AND nays IS NOT NULL
    ORDER BY vote_no
"""

VoteWords = Literal["Unanimous", "Voice vote"]

TITLE_MAX = 220
_OUTCOME_WORDS = {"approved": "Approved", "failed": "Denied", "postponed": "Postponed", "referred": "Referred"}
_RESULT = re.compile(
    r"\b(approved|passed|passes|adopted|granted|carried|confirmed|accepted|authorized|awarded|appointed|reappointed|elected"
    r"|ratified|denied|failed|rejected|defeated|vetoed|tabled|deferred|postponed|continued|held over|laid over"
    r"|referred|recommended)\b",
    re.IGNORECASE,
)
# Runs the meeting and decides nothing: its minutes, its agenda, opening and closing it.
_HOUSEKEEPING = re.compile(
    r"^(?:(?:adopt|approve|accept)\w*|(?:adoption|approval|acceptance) of)\b.{0,90}\b(?:minutes|agenda)\b(?!\s+(?:items?|bills?)\b)"
    r"|^(?:minutes|agenda)\b(?!\s+(?:items?|bills?)\b)|\bmeeting minutes\W*$|^(?:call to order|adjourn|roll call|invocation|pledge of allegiance|motion to adjourn)",
    re.IGNORECASE,
)
# A result that more no votes than yes votes can give. Any other result with such a count contradicts itself.
_NOT_PASSED = re.compile(r"\b(denied|denial|disapprov\w*|failed|rejected|defeated|vetoed|tabled|deferred|postponed|continued|held over|laid over)\b", re.IGNORECASE)
_TALLY = re.compile(r"(?<![\d/.-])(\d{1,2})\s*(?:-|–|to)\s*(\d{1,2})(?![\d/-])")
_ITEM_KEY = re.compile(r"\b(\d{3,4}-\d{1,5}|\d{2}-\d{2,5})\b")
_BULLET = re.compile(r"^\s*[-*]\s+(.*)$")
_SENTENCE_END = re.compile(r"(?<=[a-z0-9)%])[.;](?=\s+[A-Z]|\s*$)")


class MeetingAction(BaseModel):
    """One thing the meeting decided that isn't one of its debated decisions."""

    action_id: str
    title: str
    outcome: str
    # How the vote went when the record gives no count; null when it says nothing. One of our own two labels, never the
    # record's words, so it can't carry a person's name.
    vote_text: VoteWords | None = None
    vote_yes: int | None = None
    vote_no: int | None = None
    source: Literal["recording", "openpublica"]


def _tally(text: str | None) -> tuple[int | None, int | None]:
    m = _TALLY.search(text or "")
    if not m:
        return None, None
    yes, no = int(m.group(1)), int(m.group(2))
    return (yes, no) if 2 <= yes + no <= 60 else (None, None)


def _vote_words(text: str | None) -> VoteWords | None:
    t = (text or "").lower()
    if "unanimous" in t:
        return "Unanimous"
    return "Voice vote" if "voice" in t else None


def item_keys(*texts: str | None) -> set[str]:
    """The case and item numbers named in the texts ("ZBA-118-26" gives "118-26")."""
    return {k for t in texts for k in _ITEM_KEY.findall(t or "")}


def _first_sentence(text: str) -> str:
    end = _SENTENCE_END.search(text)
    text = (text[: end.start()] if end else text).strip()
    if len(text) <= TITLE_MAX:
        return text
    return text[:TITLE_MAX].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def summary_titles(summary: str | None) -> dict[str, str]:
    """What each numbered case is about, from the summary's "Discussion Items": its bullet's first sentence.

    A bare result ("ZBA-116-26: Approved") doesn't say what was approved. A bullet naming several cases is skipped."""
    out: dict[str, str] = {}
    section = ""
    for line in (summary or "").splitlines():
        if line.lstrip().startswith("#"):
            section = line.strip("# *:").lower()
            continue
        bullet = _BULLET.match(line)
        if not bullet or not section.startswith("discussion"):
            continue
        text = bullet.group(1).replace("**", "").strip()
        head = text.split(":", 1)[0]
        keys = item_keys(head)
        if ":" in text and len(keys) == 1:
            out.setdefault(keys.pop(), _first_sentence(text))
    return out


def from_recording(rows: Iterable[Mapping[str, Any]]) -> list[MeetingAction]:
    out = []
    for r in rows:
        title, outcome = (r["headline"] or "").strip(), (r["outcome"] or "").strip()
        if not title or not _RESULT.search(outcome) or _HOUSEKEEPING.search(title):
            continue
        yes, no = _tally(r["vote"])
        if yes is not None and no > yes and not _NOT_PASSED.search(outcome):
            yes = no = None  # "Adopted, 1-5": the record is wrong somewhere, so we show the result and no count.
        out.append(MeetingAction(
            action_id=str(r["event_uncontested_item_id"]), title=title, outcome=outcome,
            vote_text=None if yes is not None else _vote_words(r["vote"]), vote_yes=yes, vote_no=no, source="recording",
        ))
    return out


def from_openpublica(
    rows: Iterable[Mapping[str, Any]], summary: str | None, decided: set[str], has_decisions: bool,
) -> list[MeetingAction]:
    """Open Publica's outcomes. With decisions of ours on the page, only an outcome with its own case number is listed:
    without one we can't tell whether it is a decision the page already shows."""
    titles = summary_titles(summary)
    out = []
    for r in rows:
        key, text = r["item_key"], (r["outcome_text"] or r["item_label"] or "").replace("**", "").strip()
        if (has_decisions and (not key or item_keys(text) & decided)) or _HOUSEKEEPING.search(text):
            continue
        out.append(MeetingAction(
            action_id=str(r["openpublica_meeting_vote_id"]), title=titles.get(key) or _first_sentence(text),
            outcome=_OUTCOME_WORDS.get(r["outcome"], r["outcome"]),
            vote_text="Unanimous" if r["is_unanimous"] and r["yes_count"] is None else None,
            vote_yes=r["yes_count"], vote_no=r["no_count"], source="openpublica",
        ))
    return out


def with_spoken_counts(rows: Iterable[Mapping[str, Any]], spoken: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The outcomes with the counts heard in the recording, where Open Publica gives none.

    The recording says a vote but not which case number it belongs to, so the two lists are paired in order, and only
    when they are the same length and agree on every result and every count they both give. Otherwise nothing is added."""
    out, votes = [dict(r) for r in rows], list(spoken)
    cases = [r for r in out if r["item_key"]]
    if len(cases) != len(votes) or len(cases) != len(out):
        return out
    for case, vote in zip(cases, votes, strict=True):
        said = "approved" if vote["result"] == "carried" else "failed"
        counted = case["yes_count"] is not None
        if case["outcome"] != said or (counted and (case["yes_count"], case["no_count"]) != (vote["ayes"], vote["nays"])):
            return out
    for case, vote in zip(cases, votes, strict=True):
        case["yes_count"], case["no_count"] = vote["ayes"], vote["nays"]
    return out


def openpublica_count(
    rows: Iterable[Mapping[str, Any]], outcome: str | None, *texts: str | None,
) -> tuple[int | None, int | None]:
    """The vote Open Publica counted on one of our decisions, matched by its case number; (None, None) without a match.

    Used only when our record gives no count. Both must name the same single case and agree on the result."""
    keys = item_keys(*texts)
    hits = [r for r in rows if r["item_key"] in keys and r["yes_count"] is not None and r["no_count"] is not None]
    if len(keys) != 1 or len(hits) != 1:
        return None, None
    failed = bool(re.search(r"\b(denied|fail(?:s|ed)|rejected|defeated)\b", outcome or "", re.IGNORECASE))
    return (hits[0]["yes_count"], hits[0]["no_count"]) if failed == (hits[0]["outcome"] == "failed") else (None, None)
