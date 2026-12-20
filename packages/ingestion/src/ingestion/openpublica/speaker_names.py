"""
Names for Open Publica speaker numbers, from what was said on the record (#4892).

Open Publica labels each transcript segment with a speaker number (``raw -> 'segments'[].speaker``) and, for some
meetings, sends a ``speaker_names`` map from number to name. In about 11,700 of the 18,849 diarized meetings (local
warehouse, 2026-12-20) that map is empty, so every speaker in them stays ``op:S<n>``. The names are usually in the
words: "my name is Jane Doe", the chair's "our next speaker is Jane Doe", the roll call ("Councilmember Smith?" /
"Here."). This module ties those words to speaker numbers with rules only: no model, no network.

Rules, per meeting (``name_speakers``):

1. Open Publica's own ``speaker_names`` entry always wins (``openpublica``).
2. A self-introduction inside a speaker's turn names that speaker (``self_intro``). The patterns are the ones
   ``ingestion.youtube.speaker_intros`` uses (#1231).
3. A chair call ("next speaker is Jane Doe", "Jane Doe, you have three minutes") names the next different speaker who
   starts within ``CALL_WINDOW_SECONDS`` (``chair_call``).
4. A turn that ends with a title and surname ("Councilmember Smith?") followed by a short answer (here, present, aye,
   yes, no) from a different speaker names that speaker by title and surname (``roll_call``).
5. Evidence that disagrees (two different names for one speaker number: Open Publica often gives the podium microphone
   one number for every resident) leaves the speaker unnamed (``conflict``). A speaker whose turn says they are a
   student or a minor is never named (``suppressed``). A speaker with no evidence is ``none``.

The tokens stay in bronze (private warehouse). Where a name is served, ``llm.openpublica.turns`` shortens everyone who
isn't an official to "First L." and drops derived names of residents at school board meetings (AGENTS.md, Privacy).

Run (local warehouse only; reads ``OPEN_NAVIGATOR_DATABASE_URL``)::

    python -m ingestion.openpublica.speaker_names                 # meetings not yet done at this version, newest first
    python -m ingestion.openpublica.speaker_names --limit 200 --dry-run
    python -m ingestion.openpublica.speaker_names --meeting-id 6ac9f8e6d9748db49fa8ce14
    python -m ingestion.openpublica.speaker_names --all           # redo every diarized meeting

The batch launcher runs it as the ``speaker-names`` step, and before ``analyze-full``; the 3 a.m. Open Publica pull
runs it on the night's new transcripts.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from llm.openpublica.turns import (
    MAX_TURN_SECONDS,
    RawTurn,
    derived_display,
    merge_segments,
    speaker_name_map,
)
from loguru import logger

from ingestion.youtube.speaker_intros import (
    STOPWORDS,
    TITLES,
    database_url,
    find_intros,
    mentions_minor,
)

EXTRACTOR_VERSION = "openpublica_speaker_names/1"
BRONZE_TABLE = "bronze.bronze_openpublica_speaker_name"

#: A chair call names the next different speaker only when that speaker starts this soon after the calling turn.
CALL_WINDOW_SECONDS = 120
#: Characters of the named speaker's own words checked for a student or minor.
MINOR_CHECK_CHARS = 500
#: A chair call skips short interjections by others ("Thank you, madam chair") to reach the person called.
CALLED_MIN_WORDS = 6
#: A roll call is a short turn ("Councilmember Smith?"), unless the turn says "roll".
ROLL_CALL_MAX_WORDS = 8

SELF_PATTERNS = frozenset(
    {"my_name_is", "i_am_live", "this_is_from", "greeting_name", "i_am_name"}
)
CHAIR_PATTERNS = frozenset({"next_speaker"})

NAME_SOURCES = (
    "openpublica",
    "self_intro",
    "chair_call",
    "roll_call",
    "conflict",
    "suppressed",
    "none",
)
_SOURCE_RANK = {"self_intro": 0, "chair_call": 1, "roll_call": 2}

_ROLL_TITLE = (
    r"(?:council\s?member|councilman|councilwoman|councilor|councillor|commissioner|alderman|alderwoman|"
    r"supervisor|trustee|selectman|selectwoman|legislator|director|member|mayor|mr|mrs|ms|miss|dr)"
)
#: The calling turn ends with "<title> <surname>" and maybe a question mark: the clerk calling the roll.
_ROLL_CALL = re.compile(
    rf"\b(?P<title>{_ROLL_TITLE})\.?\s+(?P<surname>[A-Za-z][A-Za-z'’\-]{{1,24}})\W*$",
    re.IGNORECASE,
)
#: "motion by Commissioner Jones", "seconded by Mr. Smith", "thank you, Mr. Smith": a name said, not a roll call.
_NOT_A_ROLL_CALL = re.compile(
    r"\b(?:by|motion|moved?|second(?:ed)?|thanks?|thank\s+you)\b[^.?!]{0,30}$",
    re.IGNORECASE,
)
_ROLL_CUE = re.compile(r"\broll\b", re.IGNORECASE)
_ROLL_ANSWER = re.compile(
    r"^\W*(?:here|present|aye|yes|yea|yeah|no|nay|abstain)\W*(?:here\W*)?$",
    re.IGNORECASE,
)
#: Words that follow a title without being a surname ("Mr. Chairman", "Madam Mayor", "Member present").
_NOT_ROLL_SURNAME = frozenset(
    [
        "chair",
        "chairman",
        "chairwoman",
        "chairperson",
        "president",
        "vice",
        "clerk",
        "secretary",
        "attorney",
        "manager",
        "present",
        "here",
    ]
)


@dataclass(frozen=True)
class Evidence:
    """One piece of evidence that a speaker number is a named person."""

    speaker: int
    source: str  # self_intro | chair_call | roll_call
    name_tokens: tuple[str, ...]
    title_token: str | None
    seconds: int
    text: str
    minor: bool


@dataclass(frozen=True)
class SpeakerName:
    """The name decided for one speaker number of one meeting."""

    speaker_number: int
    name_source: str
    name_tokens: tuple[str, ...] = ()
    title_token: str | None = None
    evidence_seconds: int | None = None
    evidence_text: str | None = None

    @property
    def display(self) -> str | None:
        """The name as heard, title-cased ("Jane Doe", "Councilmember Smith"); None when unnamed."""
        if (
            self.name_source
            not in ("openpublica", "self_intro", "chair_call", "roll_call")
            or not self.name_tokens
        ):
            return None
        return derived_display(self.name_tokens, self.title_token, self.name_source)


# --------------------------------------------------------------------------------------------------------------------
# Evidence
# --------------------------------------------------------------------------------------------------------------------


def _next_other(turns: Sequence[RawTurn], i: int) -> int | None:
    """Index of the first turn after ``i`` by a different speaker, or None."""
    for j in range(i + 1, len(turns)):
        if turns[j].speaker != turns[i].speaker:
            return j
    return None


def _window_start(turns: Sequence[RawTurn], i: int) -> int:
    """About when turn ``i`` ended: the next turn's start, but never past the 90-second cap of a merged turn."""
    cap = turns[i].start + MAX_TURN_SECONDS
    return min(turns[i + 1].start, cap) if i + 1 < len(turns) else turns[i].start


def _called_speaker(turns: Sequence[RawTurn], i: int) -> int | None:
    """Index of the turn of the person a chair call in turn ``i`` hands the floor to: the first different speaker who
    says at least ``CALLED_MIN_WORDS`` words within ``CALL_WINDOW_SECONDS``, skipping short interjections. None if no
    one does."""
    base = _window_start(turns, i)
    for j in range(i + 1, len(turns)):
        if turns[j].start - base > CALL_WINDOW_SECONDS:
            return None
        if (
            turns[j].speaker != turns[i].speaker
            and len(turns[j].text.split()) >= CALLED_MIN_WORDS
        ):
            return j
    return None


def _is_roll_call(turn: RawTurn, m: re.Match[str]) -> bool:
    """A short turn that ends with a title and surname, not after "motion by", "seconded by" or "thank you"."""
    if _NOT_A_ROLL_CALL.search(turn.text[: m.start("title")]):
        return False
    return len(turn.text.split()) <= ROLL_CALL_MAX_WORDS or bool(
        _ROLL_CUE.search(turn.text)
    )


def _own_words(turns: Sequence[RawTurn], j: int) -> str:
    """The first ``MINOR_CHECK_CHARS`` of speaker ``turns[j]``'s words from turn ``j`` on, while they keep speaking."""
    out: list[str] = []
    size = 0
    for t in turns[j:]:
        if t.speaker != turns[j].speaker:
            break
        out.append(t.text)
        size += len(t.text) + 1
        if size >= MINOR_CHECK_CHARS:
            break
    return " ".join(out)[:MINOR_CHECK_CHARS]


def find_evidence(turns: Sequence[RawTurn]) -> list[Evidence]:
    """Every self-introduction, chair call and roll-call answer, tied to the speaker number it names. Pure."""
    found: list[Evidence] = []
    for i, turn in enumerate(turns):
        for intro in find_intros("", turn.text):
            if intro.pattern_id == "i_am_name" and len(intro.name_tokens) < 2:
                # "hey, I'm official", "I'm Rachel": the loose "I'm ..." form names someone only with a first and last
                # name (the served intro mart checks a given-name list instead, which this step doesn't have).
                continue
            if intro.pattern_id in SELF_PATTERNS:
                found.append(
                    Evidence(
                        turn.speaker,
                        "self_intro",
                        intro.name_tokens,
                        intro.title_token,
                        turn.start,
                        intro.matched_text,
                        intro.mentions_minor or mentions_minor(_own_words(turns, i)),
                    )
                )
            elif intro.pattern_id in CHAIR_PATTERNS:
                j = _called_speaker(turns, i)
                if j is None:
                    continue
                found.append(
                    Evidence(
                        turns[j].speaker,
                        "chair_call",
                        intro.name_tokens,
                        intro.title_token,
                        turns[j].start,
                        intro.matched_text,
                        intro.mentions_minor or mentions_minor(_own_words(turns, j)),
                    )
                )
        # only the turn's last 80 characters: the pattern is anchored at the end, and a whole turn was 5x slower
        tail_at = max(0, len(turn.text) - 80)
        m = _ROLL_CALL.search(turn.text, tail_at)
        if m and _is_roll_call(turn, m):
            surname = m.group("surname").strip("'’-").lower()
            if (
                surname in _NOT_ROLL_SURNAME
                or surname in TITLES
                or surname in STOPWORDS
            ):
                continue
            j = _next_other(turns, i)
            if (
                j is None
                or turns[j].start - _window_start(turns, i) > CALL_WINDOW_SECONDS
            ):
                continue
            if not _ROLL_ANSWER.match(turns[j].text):
                continue
            found.append(
                Evidence(
                    turns[j].speaker,
                    "roll_call",
                    (surname,),
                    re.sub(r"\s+", "", m.group("title").lower()),
                    turns[j].start,
                    " ".join(m.group(0).split())[:200],
                    False,
                )
            )
    return found


# --------------------------------------------------------------------------------------------------------------------
# Decision
# --------------------------------------------------------------------------------------------------------------------


def _compatible(a: Evidence, b: Evidence) -> bool:
    """Two pieces of evidence name the same person: equal tokens, one a prefix of the other ("jane" / "jane doe"), or a
    roll-call surname that is the other's last name."""
    x, y = a.name_tokens, b.name_tokens
    if x == y:
        return True
    a_roll, b_roll = a.source == "roll_call", b.source == "roll_call"
    if a_roll and b_roll:
        return False
    if a_roll or b_roll:
        roll, other = (x, y) if a_roll else (y, x)
        return len(other) >= 2 and other[-1] == roll[0]
    short, long_ = (x, y) if len(x) <= len(y) else (y, x)
    return long_[: len(short)] == short


def decide(speaker: int, evidence: Sequence[Evidence]) -> SpeakerName:
    """One speaker number's name from all its evidence: suppressed, conflict, or the most complete agreeing name.

    The fullest heard name wins (a roll-call surname only when nothing else names the speaker), then the stronger
    source, then the earliest."""
    if not evidence:
        return SpeakerName(speaker, "none")
    if any(e.minor for e in evidence):
        return SpeakerName(speaker, "suppressed")
    for i, a in enumerate(evidence):
        for b in evidence[i + 1 :]:
            if not _compatible(a, b):
                return SpeakerName(speaker, "conflict")
    best = min(
        evidence,
        key=lambda e: (
            e.source == "roll_call",
            -len(e.name_tokens),
            _SOURCE_RANK[e.source],
            e.seconds,
        ),
    )
    return SpeakerName(
        speaker,
        best.source,
        best.name_tokens,
        best.title_token,
        best.seconds,
        best.text,
    )


def name_speakers(segments: Any, speaker_names: Any) -> dict[int, SpeakerName]:
    """Every speaker number of one Open Publica meeting and its name. Pure function: no I/O.

    ``segments`` is ``raw -> 'segments'`` and ``speaker_names`` Open Publica's map. Open Publica's own name wins."""
    if not isinstance(segments, list):
        return {}
    turns = merge_segments([s for s in segments if isinstance(s, dict)])
    given = speaker_name_map(speaker_names)
    by_speaker: dict[int, list[Evidence]] = {}
    for e in find_evidence(turns):
        if e.speaker not in given:
            by_speaker.setdefault(e.speaker, []).append(e)
    out: dict[int, SpeakerName] = {}
    for sp in sorted({t.speaker for t in turns} | set(given)):
        if sp in given:
            out[sp] = SpeakerName(sp, "openpublica", tuple(given[sp].lower().split()))
        else:
            out[sp] = decide(sp, by_speaker.get(sp, []))
    return out


# --------------------------------------------------------------------------------------------------------------------
# Warehouse I/O
# --------------------------------------------------------------------------------------------------------------------

DDL = f"""
CREATE TABLE IF NOT EXISTS {BRONZE_TABLE} (
    meeting_id         text        NOT NULL,
    speaker_number     integer     NOT NULL,
    name_source        text        NOT NULL,
    name_tokens        text[]      NOT NULL DEFAULT '{{}}',
    title_token        text,
    evidence_seconds   integer,
    evidence_text      text,
    extractor_version  text        NOT NULL,
    extracted_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (meeting_id, speaker_number),
    CONSTRAINT bronze_openpublica_speaker_name_source_chk CHECK (name_source IN {NAME_SOURCES!r})
);
COMMENT ON TABLE {BRONZE_TABLE} IS
  'One row per Open Publica meeting and speaker number: the name heard on the record (#4892). Private warehouse only.';
"""

#: Diarized meetings (a speaker on the first segment), newest meeting first, so a run cut short has done the recent ones.
#: Ids only: sorting rows that carry ``raw`` took minutes, so segments are read afterwards in small batches.
_IDS_SQL = """
SELECT t.meeting_id
FROM bronze.bronze_openpublica_transcript t
LEFT JOIN gold.meeting_openpublica m ON m.meeting_id = t.meeting_id
WHERE t.status = 'ok'
  AND jsonb_typeof(t.raw -> 'segments') = 'array'
  AND t.raw -> 'segments' -> 0 ? 'speaker'
  {extra}
ORDER BY m.meeting_date DESC NULLS LAST, t.meeting_id
"""

_NOT_DONE_SQL = f"""
  AND NOT EXISTS (
      SELECT 1 FROM {BRONZE_TABLE} n
      WHERE n.meeting_id = t.meeting_id AND n.extractor_version = %(version)s
  )
"""

_SEGMENTS_SQL = """
SELECT meeting_id, raw -> 'segments' AS segments, speaker_names
FROM bronze.bronze_openpublica_transcript
WHERE meeting_id = ANY(%(ids)s)
"""

FETCH_BATCH = 50


def _table_exists(conn: Any) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", (BRONZE_TABLE,))
        return bool(cur.fetchone()[0])


def select_meeting_ids(
    conn: Any, *, meeting_ids: Sequence[str], redo_all: bool, limit: int | None
) -> list[str]:
    """The diarized meetings to name, newest first: only those not done at this version unless ``redo_all``."""
    extra = ""
    params: dict[str, Any] = {"version": EXTRACTOR_VERSION}
    if meeting_ids:
        extra += " AND t.meeting_id = ANY(%(ids)s)"
        params["ids"] = list(meeting_ids)
    elif not redo_all and _table_exists(conn):
        extra += _NOT_DONE_SQL
    sql = _IDS_SQL.format(extra=extra)
    if limit:
        sql += f" LIMIT {int(limit)}"
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return [r[0] for r in cur.fetchall()]


def iter_meetings(conn: Any, ids: Sequence[str]) -> Iterator[tuple[str, Any, Any]]:
    """(meeting_id, segments, speaker_names) for ``ids``, read ``FETCH_BATCH`` at a time, in the order given."""
    for k in range(0, len(ids), FETCH_BATCH):
        chunk = list(ids[k : k + FETCH_BATCH])
        with conn.cursor() as cur:
            cur.execute(_SEGMENTS_SQL, {"ids": chunk})
            got = {r[0]: r for r in cur.fetchall()}
        for mid in chunk:
            if mid in got:
                yield got[mid]


def write_names(conn: Any, meeting_id: str, names: Iterable[SpeakerName]) -> int:
    """Replace one meeting's rows. Returns the rows written.

    An upsert, so two runs naming the same meeting at once (Run all's step and analyze-full's) don't collide on the
    primary key; rows for speaker numbers the meeting no longer has are removed."""
    rows = [
        (
            meeting_id,
            n.speaker_number,
            n.name_source,
            list(n.name_tokens),
            n.title_token,
            n.evidence_seconds,
            n.evidence_text,
            EXTRACTOR_VERSION,
        )
        for n in names
    ]
    with conn.cursor() as cur:
        cur.execute(
            f"DELETE FROM {BRONZE_TABLE} WHERE meeting_id = %s AND NOT (speaker_number = ANY(%s))",
            (meeting_id, [r[1] for r in rows]),
        )
        if rows:
            from psycopg2.extras import execute_values

            execute_values(
                cur,
                f"INSERT INTO {BRONZE_TABLE} (meeting_id, speaker_number, name_source, name_tokens, title_token, "
                "evidence_seconds, evidence_text, extractor_version) VALUES %s "
                "ON CONFLICT (meeting_id, speaker_number) DO UPDATE SET name_source = EXCLUDED.name_source, "
                "name_tokens = EXCLUDED.name_tokens, title_token = EXCLUDED.title_token, "
                "evidence_seconds = EXCLUDED.evidence_seconds, evidence_text = EXCLUDED.evidence_text, "
                "extractor_version = EXCLUDED.extractor_version, extracted_at = now()",
                rows,
            )
    return len(rows)


@dataclass
class RunStats:
    meetings: int = 0
    speakers: int = 0
    named: int = 0
    by_source: dict[str, int] | None = None
    seconds: float = 0.0


def run(
    *,
    db_url: str,
    meeting_ids: Sequence[str] = (),
    redo_all: bool = False,
    limit: int | None = None,
    dry_run: bool = False,
) -> RunStats:
    import psycopg2

    stats = RunStats(by_source={s: 0 for s in NAME_SOURCES})
    started = time.monotonic()
    read_conn = psycopg2.connect(db_url)
    write_conn = None if dry_run else psycopg2.connect(db_url)
    try:
        if write_conn is not None:
            with write_conn.cursor() as cur:
                cur.execute(DDL)
            write_conn.commit()
        ids = select_meeting_ids(
            read_conn, meeting_ids=meeting_ids, redo_all=redo_all, limit=limit
        )
        logger.info("{:,} Open Publica meetings to name", len(ids))
        for meeting_id, segments, speaker_names in iter_meetings(read_conn, ids):
            names = name_speakers(segments, speaker_names)
            stats.meetings += 1
            stats.speakers += len(names)
            for n in names.values():
                stats.by_source[n.name_source] += 1
                if n.name_source in ("self_intro", "chair_call", "roll_call"):
                    stats.named += 1
            if write_conn is not None:
                write_names(write_conn, meeting_id, names.values())
                if stats.meetings % 200 == 0:
                    write_conn.commit()
            if stats.meetings % 500 == 0:
                rate = stats.meetings / max(time.monotonic() - started, 1e-6) * 60
                logger.info(
                    "{:,} meetings, {:,} speakers newly named, {:,.0f} meetings a minute",
                    stats.meetings,
                    stats.named,
                    rate,
                )
        if write_conn is not None:
            write_conn.commit()
    finally:
        read_conn.close()
        if write_conn is not None:
            write_conn.close()
    stats.seconds = time.monotonic() - started
    return stats


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="python -m ingestion.openpublica.speaker_names",
        description=__doc__.splitlines()[1],
    )
    p.add_argument(
        "--meeting-id",
        action="append",
        default=[],
        help="Only this Open Publica meeting (repeatable)",
    )
    p.add_argument(
        "--all",
        dest="redo_all",
        action="store_true",
        help="Redo every diarized meeting, not only new ones",
    )
    p.add_argument("--limit", type=int, default=None, help="At most this many meetings")
    p.add_argument("--dry-run", action="store_true", help="Count only; write nothing")
    p.add_argument(
        "--database-url",
        default=None,
        help="Local warehouse DSN (default OPEN_NAVIGATOR_DATABASE_URL)",
    )
    args = p.parse_args(argv)
    stats = run(
        db_url=database_url(args.database_url),
        meeting_ids=args.meeting_id,
        redo_all=args.redo_all,
        limit=args.limit,
        dry_run=args.dry_run,
    )
    rate = stats.meetings / max(stats.seconds, 1e-6) * 60
    logger.success(
        "{}{:,} meetings, {:,} speaker numbers, {:,} newly named in {:.0f}s ({:,.0f} meetings a minute): {}",
        "DRY RUN: " if args.dry_run else "",
        stats.meetings,
        stats.speakers,
        stats.named,
        stats.seconds,
        rate,
        json.dumps(stats.by_source),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
