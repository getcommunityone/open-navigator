"""Find the votes spoken in meeting transcripts, without AI (#1999).

Reads each government meeting's transcript DB-first (``bronze.bronze_event_youtube_transcript``: ``segments``, then
``caption_text_timed``, then ``raw_text``), finds every vote with the same vote-call and vote-close patterns the item
episodes use (``llm.typesafe.episodes``), and writes one row per vote to ``bronze.bronze_meeting_vote``.

Deterministic and conservative. A result is ``carried`` or ``failed`` only when a strict phrase says so ("the motion
carries", "motion failed", "ayes have it", "passes unanimously"); otherwise ``not_stated``. A tally is read only when it
is spoken next to a result word ("approved five to two") ("5-2", "five to two", "4 ayes 1 nay", or a roll call that counts reliably); otherwise null. ``unanimous`` is
true only when the word is said. Text kept (motion, call, passage) is a verbatim slice of the transcript and passes the
episode privacy pre-screen (``llm.typesafe.episodes._privacy_reasons``).

Writes are an upsert on (video_id, vote_no): a re-run replaces that video's rows in place. A re-run that finds fewer
votes leaves the old higher-numbered rows behind with an older ``extracted_at``; the staging model keeps only each
video's latest ``extracted_at``, so they are never served.

CLI: ``python -m llm.votes.extract_votes [--video-id ID ...] [--state XX] [--limit N] [--dry-run]``.
"""

from __future__ import annotations

import argparse
import bisect
import os
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import Any

from core_lib.db.lock_safe import ensure_columns
from loguru import logger

from llm.typesafe.episodes import (
    _NUMBER_WORDS,
    _VOTE_CALL,
    _VOTE_CLOSE,
    _privacy_reasons,
)

EXTRACTOR_VERSION = "votes-v3"
TABLE = "bronze.bronze_meeting_vote"
MOTION_MAX = 600
CALL_MAX = 400
PASSAGE_MAX = 1500
MOTION_LOOKBACK = 1500  # how far before a vote's first cue a motion is looked for
CLUSTER_GAP = 500  # cues further apart than this are different votes
CONTEXT = 200  # passage context before and after the vote

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id          text        NOT NULL,
    vote_no           integer     NOT NULL,
    start_seconds     numeric,
    motion_text       text,
    result            text        NOT NULL CHECK (result IN ('carried', 'failed', 'not_stated')),
    ayes              integer,
    nays              integer,
    abstentions       integer,
    unanimous         boolean,
    no_opposition     boolean,
    call_text         text        NOT NULL,
    passage           text        NOT NULL,
    extractor_version text        NOT NULL,
    extracted_at      timestamptz NOT NULL,
    PRIMARY KEY (video_id, vote_no)
)
"""
NEW_COLUMNS = {"no_opposition": "boolean"}  # added lock-safe (#2345)
UPSERT_SQL = f"""
INSERT INTO {TABLE} (video_id, vote_no, start_seconds, motion_text, result, ayes, nays, abstentions, unanimous,
                     no_opposition, call_text, passage, extractor_version, extracted_at)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
ON CONFLICT (video_id, vote_no) DO UPDATE SET
    start_seconds = EXCLUDED.start_seconds, motion_text = EXCLUDED.motion_text, result = EXCLUDED.result,
    ayes = EXCLUDED.ayes, nays = EXCLUDED.nays, abstentions = EXCLUDED.abstentions,
    unanimous = EXCLUDED.unanimous, no_opposition = EXCLUDED.no_opposition, call_text = EXCLUDED.call_text, passage = EXCLUDED.passage,
    extractor_version = EXCLUDED.extractor_version, extracted_at = EXCLUDED.extracted_at
"""

# A government meeting: the same rule screen_propositions reads (LocalView unless junk, or a government channel).
READ_RULE = (
    "((e.datasource = 'localview' AND c.is_junk IS NOT TRUE)"
    " OR (c.is_government IS TRUE AND c.is_junk IS NOT TRUE))"
)

_NUM_WORD = "|".join(k for k in _NUMBER_WORDS if k != "zero") + "|zero|none"
_N = rf"(\d{{1,2}}|{_NUM_WORD})"
_UNITS = (
    r"(?!\s*(?:minutes?|mins?|hours?|days?|years?|months?|weeks?|percent|%|feet|foot|miles?|acres?|stories|story"
    r"|units?|inches|dollars?|million|thousand|pm|am|o'clock))"
)

# A spoken result tally sits right after a result word: "approved five to two", "passes 6 to 1", "carried 4-0".
_RESULT_TALLY_TAIL = rf"\s+(?:by\s+)?(?:a\s+)?(?:vote\s+of\s+)?{_N}\s*(?:to|-|–)\s*{_N}\b{_UNITS}"
_MOTION = re.compile(
    r"\b(?:make a motion|move (?:to|that|for|approval|adoption|we|the)|moved to|motion to|motion that|motion for"
    r"|i move)\b",
    re.IGNORECASE,
)
_SO_MOVED = re.compile(r"\bso move[d]?\b", re.IGNORECASE)
_MOTION_END = re.compile(
    r"\b(?:second(?:ed)?|any (?:further )?discussion|is there (?:a|any) second|do i hear a second|all (?:those )?in favor"
    r"|those in favor|roll call|call the (?:question|roll))\b",
    re.IGNORECASE,
)
_CARRIED = re.compile(
    r"\b(?:(?:the\s+)?motion\s+(?:carries|carried|passes|passed|is approved|is adopted)"
    r"|(?:the\s+)?ayes\s+have\s+it"
    r"|(?:passes|passed|carries|carried|approved|adopted)\s+unanimously"
    r"|unanimously\s+(?:passes|passed|carries|carried|approved|adopted)"
    rf"|(?:passes|passed|carries|carried|approved|adopted){_RESULT_TALLY_TAIL})",
    re.IGNORECASE,
)
_FAILED = re.compile(
    r"\b(?:(?:the\s+)?motion\s+(?:fails|failed|dies|died|is denied|is defeated)"
    r"|(?:the\s+)?(?:nays|noes)\s+have\s+it"
    rf"|(?:fails|failed|denied|defeated|rejected){_RESULT_TALLY_TAIL})",
    re.IGNORECASE,
)
_UNANIMOUS = re.compile(r"\bunanimous(?:ly)?\b", re.IGNORECASE)
_NOT_UNANIMOUS = re.compile(
    r"\b(?:not|isn'?t|wasn'?t|non)[\s-]+unanimous", re.IGNORECASE
)
_TALLY_TO = re.compile(rf"\b{_N}\s*(?:to|-|–)\s*{_N}\b{_UNITS}", re.IGNORECASE)
_RESULT_TALLY = re.compile(
    rf"\b(?:passes|passed|carries|carried|approved|adopted|fails|failed|denied|defeated|rejected){_RESULT_TALLY_TAIL}",
    re.IGNORECASE,
)
_TALLY_WORDS = re.compile(
    rf"\b{_N}\s+(?:ayes?|yeas?|yays?|yes|in favor|for)\b[\s,]*(?:and\s+)?{_N}\s+(?:nays?|noes?|nos?|opposed|against)\b",
    re.IGNORECASE,
)
# Athens AL clerk style (#3230): Whisper often hears "Four yeas, zero nays" as "For yay, zero nays".
_TALLY_FOR_YAY = re.compile(
    rf"\b(for|four)\s+yays?\b[\s,]*(?:and\s+)?{_N}\s+(?:nays?|noes?|nos?|opposed|against)\b",
    re.IGNORECASE,
)
_ABSTAIN = re.compile(
    rf"\b{_N}\s+(?:abstentions?|abstain(?:ed|ing)?|abstaining)\b|\babstentions?\s*(?:of|:)?\s*{_N}\b",
    re.IGNORECASE,
)
_ROLL = re.compile(r"\b(?:roll call|call (?:the )?roll)\b", re.IGNORECASE)
_AYE = re.compile(r"\b(?:aye|yes|yea)\b", re.IGNORECASE)
_NAY = re.compile(
    r"\b(?:nay|no(?!\s+(?:further|one|other|discussion|comments?|questions?|objections?|public|problem|more"
    r"|additional|change|action|opposition|speakers?|second|issue|conflict)\b))\b",
    re.IGNORECASE,
)
_ABST_WORD = re.compile(r"\b(?:abstain(?:s|ed)?|abstention|present)\b", re.IGNORECASE)

# Opposition explicitly asked for, with the "say nay" words that belong to the ask itself.
_OPPOSE_ASK = re.compile(
    r"\b(?:any|all|those)\s+(?:opposed|opposition)(?:\s*,?\s*(?:say|signify(?:\s+by\s+saying)?|by\s+saying|same\s+sign)"
    r"(?:\s+(?:by\s+saying\s+)?(?:nay|no))?)?|\bany\s+(?:nays?|objections?)\b|\bopposed\s*,?\s*(?:say|same\s+sign)"
    r"(?:\s+(?:nay|no))?",
    re.IGNORECASE,
)
_NONE_HEARD = re.compile(r"\b(?:hearing\s+none|seeing\s+none|none)\b", re.IGNORECASE)
_MOTION_CARRIES = re.compile(r"\bmotion\s+(?:carries|carried|passes|passed)\b", re.IGNORECASE)
NO_OPPOSITION_WINDOW = 100  # chars after the ask in which "none" or a nay is read

# A roll the chair calls with "voting", where each answer is heard and the result follows (#5821): "Voting, Mr. P. >> Yes.
# >> No. >> Yes. >> Yes. >> No. >> Petition fails." Only answers, titles with a name and caption marks may stand between.
_ANSWER = r"(?:yes|no|aye|yea|nay)"
_BETWEEN = r"(?:[\s.,>:;-]|\[[^\]]{0,30}\]|\b(?:mr|mrs|ms|miss|dr|chairman|chair|member)\b\.?\s+[a-z'-]+)*"
_ANSWERED_ROLL = re.compile(
    rf"\bvoting\b(?:\s+(?:with|on|for))?{_BETWEEN}(?P<answers>\b{_ANSWER}\b(?:{_BETWEEN}\b{_ANSWER}\b){{2,14}}){_BETWEEN}"
    r"\b(?:the\s+)?(?:petition|motion|request|variance|application|item|case)\s+(?:is\s+|has\s+|was\s+)?"
    r"(?:(?P<carried>approved|granted|passes|passed|carries|carried)|(?P<failed>fails|failed|denied|defeated))\b",
    re.IGNORECASE,
)

_Cue = tuple[int, int, str]


@dataclass(frozen=True)
class Vote:
    vote_no: int
    start_seconds: float | None
    motion_text: str | None
    result: str
    ayes: int | None
    nays: int | None
    abstentions: int | None
    unanimous: bool | None
    call_text: str
    passage: str
    no_opposition: bool | None = None


def _num(token: str) -> int | None:
    t = token.lower()
    if t.isdigit():
        return int(t)
    if t in ("none", "zero"):
        return 0
    v = _NUMBER_WORDS.get(t)
    return int(v) if v is not None else None


def _trim_words(text: str, limit: int, *, keep_end: bool = False) -> str:
    """At most ``limit`` chars, cut on a word boundary (from the end with keep_end, else from the start)."""
    text = text.strip()
    if len(text) <= limit:
        return text
    if keep_end:
        cut = text[-limit:]
        sp = cut.find(" ")
        return cut[sp + 1 :].strip() if 0 <= sp < 40 else cut.strip()
    cut = text[:limit]
    sp = cut.rfind(" ")
    return cut[:sp].strip() if sp > limit - 40 else cut.strip()


class _Text:
    """The transcript as one string, with the caption start second of every character offset."""

    def __init__(
        self, segments: Sequence[dict[str, Any]], *, timed: bool = True
    ) -> None:
        parts: list[str] = []
        self._offsets: list[int] = []
        self._starts: list[float | None] = []
        pos = 0
        for seg in segments:
            t = " ".join(str(seg.get("text") or "").split())
            if not t:
                continue
            self._offsets.append(pos)
            s = seg.get("start")
            self._starts.append(float(s) if s is not None else None)
            parts.append(t)
            pos += len(t) + 1
        self.text = " ".join(parts)
        known = {s for s in self._starts if s is not None}
        self.timed = (
            timed and len(known) > 1
        )  # one start (e.g. raw_text at 0 s) is not a timeline

    def seconds(self, offset: int) -> float | None:
        if not self.timed or not self._offsets:
            return None
        i = max(bisect.bisect_right(self._offsets, offset) - 1, 0)
        return self._starts[i]


def _cues(text: str) -> list[_Cue]:
    """Every vote cue as (start, end, kind): call, close (any _VOTE_CLOSE hit) or result (a strict result phrase)."""
    out: list[_Cue] = [(m.start(), m.end(), "call") for m in _VOTE_CALL.finditer(text)]
    out += [(m.start(), m.end(), "close") for m in _VOTE_CLOSE.finditer(text)]
    # Spoken tallies close the roll-call window so names after "roll call" stay in the vote (#3230).
    out += [(m.start(), m.end(), "close") for m in _TALLY_WORDS.finditer(text)]
    out += [(m.start(), m.end(), "close") for m in _TALLY_FOR_YAY.finditer(text)]
    out += [(m.start(), m.end(), "result") for m in _CARRIED.finditer(text)]
    out += [(m.start(), m.end(), "result") for m in _FAILED.finditer(text)]
    return sorted(out)


def _clusters(text: str, cues: list[_Cue]) -> list[list[_Cue]]:
    """Group cues into votes: a vote ends once its result is said, or when the next cue is far or follows a new motion.

    A call and the result spoken after it are one vote. A group with no call and no strict result phrase (a bare
    "passed" in discussion) is not a vote."""
    groups: list[list[_Cue]] = []
    cur: list[_Cue] = []
    for cue in cues:
        if cur:
            prev_end = max(c[1] for c in cur)
            gap = cue[0] - prev_end
            new_motion = bool(_MOTION.search(text[prev_end : cue[0]]))
            closed = any(c[2] == "result" for c in cur)
            if (
                gap > CLUSTER_GAP
                or new_motion
                or (closed and gap > 120 and cue[2] == "call")
            ):
                groups.append(cur)
                cur = []
        cur.append(cue)
    if cur:
        groups.append(cur)
    return [g for g in groups if any(c[2] in ("call", "result") for c in g)]


def _motion(text: str, first: int) -> tuple[int, str] | None:
    """The nearest motion before ``first``: (offset, verbatim text up to its second or the call, at most 600 chars)."""
    lo = max(first - MOTION_LOOKBACK, 0)
    window = text[lo:first]
    found = list(_MOTION.finditer(window))
    start: int | None = None
    if found:
        start = lo + found[-1].start()
    else:
        so = list(_SO_MOVED.finditer(window))
        if so:  # "so moved": the item the chair just put to the room, the 250 chars before it
            before = lo + so[-1].start()
            start = max(before - 250, lo)
            sp = text.find(" ", start)
            start = sp + 1 if 0 <= sp < before else start
    if start is None:
        return None
    end = first
    stop = _MOTION_END.search(text, start + 15, first)
    if stop:
        end = stop.start()
    body = _trim_words(text[start:end], MOTION_MAX)
    return (start, body) if body else None


def _tally(
    text: str, lo: int, hi: int, result: str
) -> tuple[int | None, int | None, int | None]:
    seg = text[lo:hi]
    ayes = nays = abst = None
    spoken = _RESULT_TALLY.search(seg)  # a tally said next to the result wins over any counted answers
    if spoken:
        ayes, nays = _num(spoken.group(1)), _num(spoken.group(2))
    for_yay = None if spoken else _TALLY_FOR_YAY.search(seg)
    if for_yay:
        # "For yay" / "four yay" is Whisper of "four yeas" (#3230). Prefer the roll-call Yes count when present.
        nays = _num(for_yay.group(2))
        roll = _ROLL.search(seg)
        body = seg[roll.end() : for_yay.start()] if roll else ""
        ay = len(_AYE.findall(body))
        ayes = ay if 3 <= ay <= 15 else 4
    m = None if spoken or for_yay else _TALLY_WORDS.search(seg) or _TALLY_TO.search(seg)
    # With no result said, a bare "8 to 8" is too easily a caption fragment: it needs "vote" just before it.
    if m and (
        result != "not_stated"
        or re.search(r"\bvote\W+(?:\w+\W+){0,4}$", seg[: m.start()])
    ):
        ayes, nays = _num(m.group(1)), _num(m.group(2))
    a = _ABSTAIN.search(seg)
    if a:
        abst = _num(a.group(1) or a.group(2))
    if not spoken and not for_yay and (ayes is None or nays is None):
        ayes = nays = None
        roll = _ROLL.search(seg)
        if roll:
            body = seg[roll.end() :]
            ay, ny = len(_AYE.findall(body)), len(_NAY.findall(body))
            ab = len(_ABST_WORD.findall(body))
            # A roll call counts only when it holds together: enough voices, and the count agrees with the result.
            plausible = 3 <= ay + ny + ab <= 15
            if result == "carried" and ay <= ny:
                plausible = False
            if result == "failed" and ay >= ny:
                plausible = False
            if plausible:
                ayes, nays = ay, ny
                abst = ab or abst
    contradicts = (
        ayes is not None
        and nays is not None
        and (
            (result == "carried" and ayes < nays)
            or (result == "failed" and ayes > nays)
        )
    )
    if contradicts:
        ayes = nays = None  # contradicts the result said: not this vote's tally
    return ayes, nays, abst


def _no_opposition(zone: str) -> bool | None:
    """True when opposition was asked for and "none" (or "motion carries") follows with no nay; false on a heard nay.

    ``None`` when opposition was never asked for, or the answer is not in the words. Silence alone is never true."""
    asks = list(_OPPOSE_ASK.finditer(zone))
    if not asks:
        return None
    after = zone[asks[-1].end() : asks[-1].end() + NO_OPPOSITION_WINDOW]
    cues = [m.start() for m in (_NONE_HEARD.search(after), _MOTION_CARRIES.search(after)) if m]
    cut = min(cues) if cues else len(after)
    if _NAY.search(after[:cut]):
        return False
    return True if cues else None


def _answered_rolls(t: _Text) -> list[tuple[int, int, Vote]]:
    """The votes called with "voting" and answered one by one: (start, end, vote), numbered later.

    Each answer was heard, so the count stands even when a motion with more yes votes than no failed: some boards need
    more than a simple majority."""
    out: list[tuple[int, int, Vote]] = []
    for m in _ANSWERED_ROLL.finditer(t.text):
        said = re.findall(rf"\b{_ANSWER}\b", m.group("answers"), re.IGNORECASE)
        nays = sum(a.lower() in ("no", "nay") for a in said)
        ayes = len(said) - nays
        if m.group("carried") and ayes <= nays:
            continue  # the answers were not heard right
        call = _trim_words(m.group(0), CALL_MAX, keep_end=True)
        if _privacy_reasons(call):
            continue
        passage = _trim_words(t.text[max(m.start() - CONTEXT, 0) : m.end()], PASSAGE_MAX, keep_end=True)
        out.append((m.start(), m.end(), Vote(
            vote_no=0, start_seconds=t.seconds(m.start()), motion_text=None,
            result="carried" if m.group("carried") else "failed", ayes=ayes, nays=nays, abstentions=None, unanimous=None,
            call_text=call, passage=call if _privacy_reasons(passage) else passage,
        )))  # fmt: skip
    return out


def extract_votes(
    segments: Sequence[dict[str, Any]], *, timed: bool = True
) -> list[Vote]:
    """The votes spoken in a transcript, in order, numbered 1..n. Pure: no database, no network."""
    t = _Text(segments, timed=timed)
    text = t.text
    rolls = _answered_rolls(t)
    votes: list[tuple[int, Vote]] = [(start, vote) for start, _end, vote in rolls]
    for group in _clusters(text, _cues(text)):
        first = min(c[0] for c in group)
        last = max(c[1] for c in group)
        if any(first < end and last > start for start, end, _vote in rolls):
            continue  # the same vote, already read answer by answer
        results = [c for c in group if c[2] == "result"]
        carried = any(_CARRIED.match(text, c[0]) for c in results)
        failed = any(_FAILED.match(text, c[0]) for c in results)
        # Never guess: both a carried and a failed phrase in one vote is unclear, so no result.
        result = (
            "carried"
            if carried and not failed
            else "failed"
            if failed and not carried
            else "not_stated"
        )
        zone_hi = min(last + 60, len(text))
        zone = text[first:zone_hi]
        unanimous: bool | None = (
            True
            if _UNANIMOUS.search(zone) and not _NOT_UNANIMOUS.search(zone)
            else None
        )
        ayes, nays, abst = _tally(text, first, zone_hi, result)
        no_opposition = _no_opposition(zone)
        if unanimous and nays:
            unanimous = (
                None  # said "unanimous" but a split count was also said: unclear
            )
        motion = _motion(text, first)
        mstart = motion[0] if motion else None
        call_text = _trim_words(zone, CALL_MAX, keep_end=True)
        p_lo = max(min(first, mstart if mstart is not None else first) - CONTEXT, 0)
        p_hi = min(zone_hi + CONTEXT, len(text))
        passage = _trim_words(text[p_lo:p_hi], PASSAGE_MAX, keep_end=True)
        # Privacy pre-screen on every kept text: a flagged window falls back to the bare call; a flagged call drops the vote.
        motion_text = motion[1] if motion else None
        if motion_text and _privacy_reasons(motion_text):
            motion_text = None
        if _privacy_reasons(passage):
            passage = call_text
        if _privacy_reasons(call_text):
            logger.debug("vote dropped: privacy pre-screen")
            continue
        pos = mstart if motion_text and mstart is not None else first
        votes.append((
            first,
            Vote(
                vote_no=0,
                start_seconds=t.seconds(pos),
                motion_text=motion_text,
                result=result,
                ayes=ayes,
                nays=nays,
                abstentions=abst,
                unanimous=unanimous,
                no_opposition=no_opposition,
                call_text=call_text,
                passage=passage,
            ),
        ))
    votes.sort(key=lambda v: v[0])
    return [replace(v, vote_no=n) for n, (_at, v) in enumerate(votes, start=1)]


MEETINGS_SQL = f"""
    SELECT video_id FROM (
        SELECT DISTINCT ON (t.video_id) t.video_id, e.published_at
        FROM bronze.bronze_event_youtube_transcript t
        JOIN bronze.bronze_event_youtube e ON e.video_id = t.video_id
        LEFT JOIN bronze.bronze_youtube_channel_classification c ON c.channel_id = e.channel_id
        WHERE t.has_transcript IS TRUE
          AND {READ_RULE}
          {{extra}}
        ORDER BY t.video_id, e.published_at DESC NULLS LAST
    ) v ORDER BY published_at DESC NULLS LAST, video_id {{limit}}
"""
TRANSCRIPT_SQL = """
    SELECT t.video_id, t.language, t.is_auto_generated, t.segments, t.caption_text_timed, t.raw_text
    FROM bronze.bronze_event_youtube_transcript t
    WHERE t.video_id = %s AND t.has_transcript IS TRUE
    LIMIT 1
"""


def select_meetings(
    conn: Any, video_ids: Sequence[str], state: str | None, limit: int | None
) -> list[str]:
    """Government meetings with a transcript: the given videos, or the newest of a state (or of all)."""
    extra: list[str] = []
    params: list[Any] = []
    if video_ids:
        extra.append("AND t.video_id = ANY(%s)")
        params.append(list(video_ids))
    if state:
        extra.append("AND e.state_code = %s")
        params.append(state.upper())
    sql = MEETINGS_SQL.format(extra=" ".join(extra), limit="LIMIT %s" if limit else "")
    if limit:
        params.append(limit)
    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = [r[0] for r in cur.fetchall()]
    conn.rollback()
    return rows


def load_segments(conn: Any, video_id: str) -> tuple[list[dict[str, Any]], bool] | None:
    """DB-first transcript segments and whether they are timed; ``None`` without usable text."""
    from psycopg2.extras import RealDictCursor

    from llm.gemini.transcript_db import normalize_transcript_row

    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(TRANSCRIPT_SQL, [video_id])
        row = cur.fetchone()
    conn.rollback()
    yt = normalize_transcript_row(dict(row)) if row else None
    if not yt:
        return None
    return yt["segments"], not str(yt["transcript_source"]).endswith("(raw_text)")


def write_votes(conn: Any, video_id: str, votes: Iterable[Vote]) -> None:
    """Upsert this video's votes in one transaction. Other videos are never touched."""
    with conn.cursor() as cur:
        cur.execute(CREATE_SQL)
    conn.commit()
    ensure_columns(conn, TABLE, NEW_COLUMNS)
    with conn.cursor() as cur:
        for v in votes:
            cur.execute(
                UPSERT_SQL,
                [
                    video_id, v.vote_no, v.start_seconds, v.motion_text, v.result, v.ayes, v.nays,
                    v.abstentions, v.unanimous, v.no_opposition, v.call_text, v.passage, EXTRACTOR_VERSION,
                ],
            )  # fmt: skip
    conn.commit()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    p.add_argument(
        "--video-id", action="append", default=[], help="a video to read (repeatable)"
    )
    p.add_argument("--state", help="2-letter state code")
    p.add_argument("--limit", type=int, help="most meetings to read (newest first)")
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="print what would be written; write nothing",
    )
    p.add_argument("--database-url", default=None, help="default: $DATABASE_URL")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2

    args = build_parser().parse_args(argv)
    url = args.database_url or os.environ.get("DATABASE_URL", "")
    if not url:
        raise SystemExit("Set DATABASE_URL (or pass --database-url)")
    conn = psycopg2.connect(url)
    totals: Counter[str] = Counter()
    try:
        videos = select_meetings(conn, args.video_id, args.state, args.limit)
        logger.info("{} government meetings with a transcript selected", len(videos))
        for vid in videos:
            loaded = load_segments(conn, vid)
            if not loaded:
                totals["no_transcript"] += 1
                continue
            votes = extract_votes(loaded[0], timed=loaded[1])
            totals["meetings"] += 1
            totals["meetings_with_votes"] += bool(votes)
            totals["votes"] += len(votes)
            for v in votes:
                totals[f"result:{v.result}"] += 1
                totals["with_motion"] += v.motion_text is not None
                totals["with_tally"] += v.ayes is not None and v.nays is not None
                totals["timed"] += v.start_seconds is not None
            if args.dry_run:
                for v in votes:
                    logger.info(
                        "{} #{} t={} result={} tally={}-{}-{} unanimous={} no_opposition={} motion={!r} call={!r}",
                        vid, v.vote_no, v.start_seconds, v.result, v.ayes, v.nays, v.abstentions, v.unanimous, v.no_opposition,
                        (v.motion_text or "")[:120], v.call_text[:120],
                    )  # fmt: skip
            elif votes:
                write_votes(conn, vid, votes)
    finally:
        conn.close()
    logger.success(
        "{} meetings read, {} with votes, {} votes; {}{}",
        totals["meetings"],
        totals["meetings_with_votes"],
        totals["votes"],
        dict(sorted(totals.items())),
        " (dry run: nothing written)" if args.dry_run else "",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
