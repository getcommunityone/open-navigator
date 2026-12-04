"""Item episodes: one meeting transcript split into the items that were discussed (#1791, epic #1788).

Design: ``web_docs/docs/development/jev-topic-positions-design.md`` sections 1.4 (episodes), 1.6 (privacy) and 1.8
(anchoring on the paid meeting analysis). Pure Python: nothing here calls Jev, writes to the database or runs dbt.

How a transcript is split
-------------------------
Captions are scanned segment by segment (a caption line is the unit; auto captions carry no punctuation, so a
sentence-level split is not possible). Each segment can:

* **start a new episode** (the segment itself opens it): an explicit item number different from the current
  episode's ("item 4B", "item number 12", "number seven on the agenda"; a bare number never counts, an "item" or
  "agenda" word is required), or a chair transition ("next item", "next we have", "moving on to item",
  "public hearing is now open");
* **end the episode after it** (the segment is the last of the episode): the vote closing ("carries", "fails",
  "motion passes", "all opposed", a roll-call tally) once a motion/second/vote cue has been seen, or the chair closing
  ("that completes item", "public hearing is now closed", "we'll take that under advisement");
* **mark a chair turn only** (not a boundary): "is there any further public comment", "the chair recognizes",
  "point of order", "next speaker", "name and address for the record". A hearing has many of these, and cutting at
  each would shred it; they feed ``turns`` and ``has_public_comment_cue`` instead.

Weaknesses (known): the cue may sit mid-segment, so up to one caption line of the previous item can land in the next
episode; a cue spoken inside a quotation or by a member of the public can cut an episode early; an item number that is
only mentioned ("as in item 4B") by someone arguing about it splits the episode.

Heuristics documented in the code: size rule (``_select_chunks``), turns (``_split_turns``), coverage gate
(``_coverage``), conservative privacy filter (``_PRIVACY``), decision anchoring (``_anchor``).

CLI: ``python -m llm.typesafe.episodes --sample N [--video-id ID] [--dry-run]``. Read-only: it never writes.
"""

from __future__ import annotations

import argparse
import os
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from llm.typesafe.screen_transcripts import (
    CHARS_PER_TOKEN,
    DEFAULT_CHUNK_CHARS,
    chunk_segments,
)

DEFAULT_MAX_CHUNKS = 12
HEAD_CHUNKS = 4  # a long non-hearing episode keeps its first 4 chunks ...
VOTE_CHUNKS = (
    4  # ... and the 4 chunks ending at its vote (the vote's own chunk included)
)
MIN_COVERAGE = 0.8
GAP_SECONDS = 120.0
LONG_SEGMENT_CHARS = 600  # a caption "segment" longer than this (e.g. raw_text) is split on sentence ends
ANCHOR_MIN_OVERLAP = (
    0.5  # share of a decision's distinctive tokens found in the episode
)
ANCHOR_MIN_SHARED = (
    3  # and at least this many tokens, so a short headline can't match on one word
)
_ = CHARS_PER_TOKEN  # re-exported for callers sizing chunks in tokens

_NUMBER_WORDS = {
    w: str(i)
    for i, w in enumerate(
        [
            "zero",
            "one",
            "two",
            "three",
            "four",
            "five",
            "six",
            "seven",
            "eight",
            "nine",
            "ten",
            "eleven",
            "twelve",
            "thirteen",
            "fourteen",
            "fifteen",
            "sixteen",
            "seventeen",
            "eighteen",
            "nineteen",
            "twenty",
        ]
    )
}
_NUM = r"(\d{1,3}[a-z]?|" + "|".join(k for k in _NUMBER_WORDS if k != "zero") + r")"
# An item number needs an "item"/"agenda" word beside it. "4 people" and "number 3" alone do not match.
_ITEM_NO = re.compile(
    rf"\b(?:agenda\s+)?items?\s+(?:number\s+|no\.?\s*|#\s*)?{_NUM}\b"
    rf"|\bnumber\s+{_NUM}\s+on\s+(?:the\s+|our\s+|tonight'?s\s+)?agenda\b"
    rf"|\bagenda\s+(?:item\s+)?(?:number\s+|no\.?\s*|#\s*){_NUM}\b",
    re.IGNORECASE,
)
_VOTE = re.compile(
    r"\b(?:motion|second(?:ed)?|all in favor|those in favor|roll call|aye|ayes|nay|nays|carries|carried|fails|failed"
    r"|call the question)\b",
    re.IGNORECASE,
)
# A vote actually being taken (not "motion" said in discussion): used only by the cut-vote coverage check.
_VOTE_CALL = re.compile(
    r"\b(?:all (?:those )?in favor|those in favor|roll call|call the (?:question|roll)|all opposed|any opposed)\b",
    re.IGNORECASE,
)
# A vote that is over: the tally or the result is said.
_VOTE_CLOSE = re.compile(
    r"\b(?:carries|carried|fails|failed|motion passes|motion passed|passes|passed unanimously|unanimous(?:ly)?"
    r"|all opposed|any opposed|opposed (?:say|same)|nays? (?:are|have)|ayes? (?:have|are)|motion is approved"
    r"|\d\s*(?:to|-|–)\s*\d)\b",
    re.IGNORECASE,
)
_START_CUE = re.compile(
    r"\b(?:next item|next we have|moving on to item|moving on to the next|we(?:'ll| will) move on to"
    r"|public hearing is now open(?:ed)?|open(?:ing)? the public hearing)\b",
    re.IGNORECASE,
)
_END_CUE = re.compile(
    r"\b(?:that completes item|that concludes item|public hearing is now closed|close(?:d|ing)? the public hearing"
    r"|we(?:'ll| will) take that under advisement)\b",
    re.IGNORECASE,
)
_SOFT_CUE = re.compile(
    r"\b(?:is there any further public comment|the chair recognizes|point of order|next speaker"
    r"|name and address for the record)\b",
    re.IGNORECASE,
)
_TURN_CUE = re.compile(
    r"\b(?:next speaker|name and address for the record)\b", re.IGNORECASE
)
_PUBLIC_COMMENT = re.compile(
    r"\b(?:public comment|public hearing|citizen comment|speaker cards?|three minutes|name and address for the record"
    r"|next speaker|anyone (?:wishing|who wishes) to speak)\b",
    re.IGNORECASE,
)
_HEARING_OPEN = re.compile(
    r"public hearing is now open|open(?:ing)? the public hearing|this is a public hearing",
    re.IGNORECASE,
)
_HEARING_WORD = re.compile(r"\bpublic hearing\b", re.IGNORECASE)

# Privacy (1.6). Conservative on purpose: a chunk that merely looks like an individual case is dropped. A false
# positive costs one chunk of evidence; a leak would put a private person's case in front of a model. Prefer drops.
_SCHOOL = r"(?:elementary|middle school|high school|school|academy|kindergarten|district|class|teacher|principal)"
_PRIVACY: dict[str, re.Pattern[str]] = {
    "case_number": re.compile(
        r"\b(?:case|docket|file|cause|citation|complaint)\s*(?:no\.?|number|#)?\s*[:#]?\s*\d{2,}[\w-]*"
        r"|\b\d{2,4}\s*-\s*(?:cv|cr|cf|fd|jv|dr)\s*-\s*\d+\b"
        r"|\b(?:cv|cr|cf|fd|jv|dr)\s*-?\s*\d{2,4}\s*-\s*\d+\b",
        re.IGNORECASE,
    ),
    "street_address": re.compile(
        r"\b\d{1,5}\s+(?:[NSEW]\.?\s+)?(?:[A-Z][a-z]+\s+){1,3}"
        r"(?:street|st|avenue|ave|road|rd|drive|dr|lane|ln|boulevard|blvd|court|ct|way|place|pl|circle|terrace|trail)\b",
        re.IGNORECASE,
    ),
    "child_at_school": re.compile(
        rf"\bmy\s+(?:son|daughter|child|kid|grandson|granddaughter)\b[^.?!]{{0,120}}\b{_SCHOOL}\b"
        rf"|\b{_SCHOOL}\b[^.?!]{{0,120}}\bmy\s+(?:son|daughter|child|kid|grandson|granddaughter)\b",
        re.IGNORECASE,
    ),
    "victim_named": re.compile(
        r"\bvictim\b[^.?!]{0,40}\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b|\b[A-Z][a-z]{2,}\s+[A-Z][a-z]{2,}\b[^.?!]{0,40}\bvictim\b"
    ),
    "patient": re.compile(r"\b(?:patient|diagnosed|diagnosis)\b", re.IGNORECASE),
}

_STOP = frozenset(
    [
        "the",
        "and",
        "for",
        "that",
        "this",
        "with",
        "from",
        "have",
        "has",
        "will",
        "are",
        "was",
        "were",
        "been",
        "being",
        "its",
        "their",
        "there",
        "which",
        "would",
        "should",
        "shall",
        "may",
        "can",
        "not",
        "but",
        "all",
        "any",
        "our",
        "out",
        "into",
        "over",
        "under",
        "item",
        "agenda",
        "approve",
        "approval",
        "approving",
        "council",
        "board",
        "motion",
        "consider",
        "discussion",
        "authorize",
        "authorizing",
    ]
)
_CONNECTIVE_END = re.compile(
    r"(?:,|\b(?:and|but|or|the|a|an|of|to|in|on|for|with|that|which|because)\s*)$",
    re.IGNORECASE,
)
_CONNECTIVE_START = re.compile(
    r"^(?:and|but|so|or|because|which|that|then)\b", re.IGNORECASE
)


@dataclass(frozen=True)
class Decision:
    """One decision from the paid full-meeting analysis (design 1.8). Informs the reading; not an answer key."""

    decision_id: str
    statement: str
    outcome: str | None = None
    vote_tally: dict | None = None
    headline: str | None = None


@dataclass(frozen=True)
class Episode:
    """One item episode of a meeting. ``chunks`` is what is read (after the size rule and privacy drops)."""

    video_id: str
    episode_no: int
    start_s: float | None
    end_s: float | None
    text: str
    chunks: tuple[str, ...]
    turns: tuple[str, ...]
    turns_separable: bool
    item_name: str | None
    decision_id: str | None
    has_vote: bool
    is_public_hearing: bool
    has_public_comment_cue: bool
    keyword_hit: bool
    coverage_ok: bool
    truncated: bool
    dropped_chunks: int
    reasons: tuple[str, ...] = ()


@dataclass
class _Seg:
    text: str
    start: float | None
    end: float | None


@dataclass
class _Draft:
    segs: list[_Seg] = field(default_factory=list)
    item_no: str | None = None
    started_by_cue: bool = False
    in_vote: bool = False  # a vote cue was seen
    vote_closed: bool = False
    vote_seg: int | None = None  # index (within segs) of the last vote-cue segment
    ended_by: str = "transcript_end"  # vote_close | end_cue | boundary | transcript_end


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", " ".join(text.split()))
    return [p for p in parts if p]


def _normalize(segments_or_text: Any) -> list[_Seg]:
    """Timed segments (dicts with ``text`` and ``start``, optional ``duration``/``end``), strings, or one text."""
    items: list[Any]
    if isinstance(segments_or_text, str):
        items = [segments_or_text]
    else:
        items = list(segments_or_text or [])
    out: list[_Seg] = []
    for it in items:
        if isinstance(it, dict):
            text = " ".join(str(it.get("text") or "").split())
            start = it.get("start")
            start = float(start) if start is not None else None
            if it.get("end") is not None:
                end: float | None = float(it["end"])
            elif it.get("duration") is not None and start is not None:
                end = start + float(it["duration"])
            else:
                end = None
        else:
            text, start, end = " ".join(str(it).split()), None, None
        if not text:
            continue
        pieces = _sentences(text) if len(text) > LONG_SEGMENT_CHARS else [text]
        for p in pieces:
            out.append(_Seg(p, start, end))
    return out


def _item_key(text: str) -> str | None:
    m = _ITEM_NO.search(text)
    if not m:
        return None
    raw = next(g for g in m.groups() if g).lower()
    return _NUMBER_WORDS.get(raw, raw)


def _draft_episodes(segs: Sequence[_Seg]) -> list[_Draft]:
    """Walk the segments and cut them into drafts at vote, chair and item-number cues (module docstring)."""
    drafts: list[_Draft] = []
    cur = _Draft()

    def close(reason: str) -> None:
        nonlocal cur
        if cur.segs:
            cur.ended_by = reason
            drafts.append(cur)
        cur = _Draft()

    for seg in segs:
        text = seg.text
        key = _item_key(text)
        start_cue = bool(_START_CUE.search(text))
        new_number = key is not None and key != cur.item_no
        # An item number named in the first lines of an episode that a cue just opened names that episode.
        adopt = (
            new_number
            and cur.item_no is None
            and len(cur.segs) < 3
            and (cur.started_by_cue or not cur.segs)
        )
        if cur.segs and not adopt and (start_cue or new_number):
            close("boundary")
            cur.started_by_cue = True
        elif not cur.segs and (start_cue or new_number):
            cur.started_by_cue = True
        if key is not None and (cur.item_no is None or new_number):
            cur.item_no = key
        cur.segs.append(seg)
        if _VOTE.search(text):
            cur.in_vote = True
            cur.vote_seg = len(cur.segs) - 1
        if cur.in_vote and _VOTE_CLOSE.search(text):
            cur.vote_closed = True
            close("vote_close")
            continue
        if _END_CUE.search(text):
            close("end_cue")
    close("transcript_end")
    return drafts


def _vote_close_followers(drafts: list[_Draft]) -> list[_Draft]:
    """A vote's tail ("motion carries", then "thank you") often spans two lines: fold a draft that is only vote
    language into the one before it, so an episode isn't opened by "all in favor aye"."""
    merged: list[_Draft] = []
    for d in drafts:
        only_vote = len(d.segs) <= 2 and all(
            _VOTE.search(s.text) or _VOTE_CLOSE.search(s.text) for s in d.segs
        )
        if (
            merged
            and only_vote
            and not d.started_by_cue
            and merged[-1].ended_by == "vote_close"
        ):
            prev = merged[-1]
            prev.segs.extend(d.segs)
            prev.ended_by = d.ended_by
            continue
        merged.append(d)
    return merged


def _coverage(
    drafts: Sequence[_Draft], all_segs: Sequence[_Seg], video_seconds: float | None
) -> tuple[bool, list[bool], list[bool]]:
    """Global low-coverage flag plus, per draft, ``gap`` and ``mid`` flags.

    * low coverage: first start to last end (last start when there is no end) spans under 80% of ``video_seconds``.
      Caption durations overlap in auto captions, so a duration sum would overstate coverage and isn't used.
    * gap: two consecutive segments more than 120 s apart, inside the episode or on either of its edges.
    * mid: the first line is only vote tail ("carries", "aye"), or a vote opened ("motion") and was cut off before
      its result. (Text-based mid-sentence checks are not used: auto captions have no punctuation.)
    """
    low = False
    timed = [s for s in all_segs if s.start is not None]
    # Untimed text (LocalView raw_text) arrives as one or more segments all at 0 s: coverage can't be measured
    # there, so it is unknown, not failed. Only real timings (two or more distinct starts) are checked.
    if len({round(s.start or 0.0, 1) for s in timed}) < 2:
        timed = []
    if video_seconds and video_seconds > 0 and timed:
        first = timed[0].start or 0.0
        last = max((s.end if s.end is not None else s.start or 0.0) for s in timed)
        low = (last - first) < MIN_COVERAGE * video_seconds
    # Auto captions are often all lowercase; a lowercase start only means "mid-sentence" when the transcript is cased.
    cased = sum(s.text[:1].isupper() for s in all_segs) >= 0.3 * len(all_segs)
    gaps: list[bool] = []
    mids: list[bool] = []
    index = {id(s): i for i, s in enumerate(all_segs)}
    for d in drafts:
        i0, i1 = index[id(d.segs[0])], index[id(d.segs[-1])]
        gap = False
        for i in range(max(i0 - 1, 0), min(i1 + 1, len(all_segs) - 1)):
            a, b = all_segs[i], all_segs[i + 1]
            if a.start is None or b.start is None:
                continue
            if b.start - (a.end if a.end is not None else a.start) >= GAP_SECONDS:
                gap = True
                break
        gaps.append(gap)
        # Auto captions carry no punctuation, so "starts or ends mid-sentence" can't be read from the text: a
        # connective or lowercase heuristic failed more than 40% of real episodes in the 50-meeting dry run
        # (2026-12-04). Only cuts that lose a decision count: an episode that opens on the tail of someone else's
        # vote, or a vote that opened and was cut off before its result.
        first_text = d.segs[0].text
        mid = False
        if _VOTE_CLOSE.search(first_text) and not _VOTE.search(
            " ".join(s.text for s in d.segs[1:])
        ):
            mid = True
        if (
            d.ended_by == "boundary"
            and not d.vote_closed
            and _VOTE_CALL.search(" ".join(s.text for s in d.segs[-3:]))
        ):
            mid = True
        mids.append(mid)
    return low, gaps, mids


def _select_chunks(
    chunks: list[tuple[int, str]],
    vote_idx: int | None,
    *,
    is_hearing: bool,
    max_chunks: int,
) -> tuple[list[str], bool]:
    """Size rule (1.4 step 2). Up to ``max_chunks``: read in full. Longer: in full only for a public hearing;
    otherwise the first 4 chunks and the 4 ending at the vote chunk (the last chunk when no vote), ``truncated``.
    ``chunks`` are ``(original index, text)`` so privacy drops don't move the vote."""
    if len(chunks) <= max_chunks or is_hearing:
        return [c for _, c in chunks], False
    pos = len(chunks) - 1
    if vote_idx is not None:
        pos = max((p for p, (i, _) in enumerate(chunks) if i <= vote_idx), default=pos)
    keep = set(range(HEAD_CHUNKS)) | set(range(max(pos - VOTE_CHUNKS + 1, 0), pos + 1))
    return [chunks[p][1] for p in sorted(keep)], True


def _split_turns(text: str) -> tuple[tuple[str, ...], bool]:
    """Turns split on ``>>`` speaker marks and after chair cues ("next speaker", "name and address for the
    record"). Separable only with a ``>>`` mark or at least 2 chair turn cues; otherwise no turns at all."""
    marks = text.count(">>")
    cues = len(_TURN_CUE.findall(text))
    if not (marks or cues >= 2):
        return (), False
    marked = _TURN_CUE.sub(lambda m: m.group(0) + ">>", text)
    turns = tuple(t.strip() for t in re.split(r">>+", marked) if t.strip())
    return turns, True


def _privacy_reasons(chunk: str) -> list[str]:
    return [name for name, pat in _PRIVACY.items() if pat.search(chunk)]


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{3,}", text.lower()) if t not in _STOP}


def _anchor(
    episode_tokens: Sequence[set[str]], decisions: Sequence[Decision]
) -> dict[int, Decision]:
    """Decision anchoring (1.8): the share of a decision's distinctive tokens (headline + statement) that appear
    in an episode is its overlap. A match needs overlap >= 0.5 and >= 3 shared tokens. Best pairs first; each
    decision and each episode is used once. Returns ``{episode index: Decision}``."""
    scored: list[tuple[float, int, int, int]] = []
    for di, dec in enumerate(decisions):
        dt = _tokens(f"{dec.headline or ''} {dec.statement or ''}")
        if not dt:
            continue
        for ei, et in enumerate(episode_tokens):
            shared = len(dt & et)
            overlap = shared / len(dt)
            if shared >= ANCHOR_MIN_SHARED and overlap >= ANCHOR_MIN_OVERLAP:
                scored.append((overlap, shared, ei, di))
    out: dict[int, Decision] = {}
    used: set[int] = set()
    for _o, _s, ei, di in sorted(scored, key=lambda t: (-t[0], -t[1])):
        if ei in out or di in used:
            continue
        out[ei] = decisions[di]
        used.add(di)
    return out


def split_episodes(
    video_id: str,
    segments_or_text: Any,
    *,
    video_seconds: float | None = None,
    keyword_pattern: re.Pattern[str] | None = None,
    decisions: Sequence[Decision] = (),
    sensitive: bool = False,
    chunk_chars: int = DEFAULT_CHUNK_CHARS,
    max_chunks: int = DEFAULT_MAX_CHUNKS,
) -> list[Episode]:
    """Split one transcript into item episodes. Returns all of them; the caller filters on ``keyword_hit``.

    ``privacy_drop`` chunks (``sensitive=True``) are removed from ``chunks``/``turns`` but ``text`` and
    ``keyword_hit`` use the whole episode, so the caller can see a keyword episode whose chunks were all dropped
    (``chunks == ()``) rather than have it vanish."""
    segs = _normalize(segments_or_text)
    if not segs:
        return []
    drafts = _vote_close_followers(_draft_episodes(segs))
    low, gaps, mids = _coverage(drafts, segs, video_seconds)

    built: list[dict[str, Any]] = []
    for n, d in enumerate(drafts, start=1):
        texts = [s.text for s in d.segs]
        text = " ".join(texts)
        chunks = chunk_segments(texts, chunk_chars)
        # Which chunk holds the (last) vote cue: by character offset into the joined text.
        vote_idx = None
        if d.vote_seg is not None and d.vote_seg < len(texts):
            off = len(" ".join(texts[: d.vote_seg])) + (1 if d.vote_seg else 0)
            total = 0
            for ci, c in enumerate(chunks):
                if off < total + len(c) + 1:
                    vote_idx = ci
                    break
                total += len(c) + 1
        indexed = list(enumerate(chunks))
        dropped = 0
        reasons: list[str] = []
        if sensitive:
            kept = []
            for i, c in indexed:
                hit = _privacy_reasons(c)
                if hit:
                    dropped += 1
                else:
                    kept.append((i, c))
            indexed = kept
            if dropped:
                reasons.append("privacy_drop")
        is_hearing = (
            bool(_HEARING_OPEN.search(text)) or len(_HEARING_WORD.findall(text)) >= 2
        )
        picked, truncated = _select_chunks(
            indexed, vote_idx, is_hearing=is_hearing, max_chunks=max_chunks
        )
        if truncated:
            reasons.append("truncated")
        turns, separable = _split_turns(" ".join(picked))
        coverage_ok = True
        if low:
            coverage_ok = False
            reasons.append("low_coverage")
        if gaps[n - 1]:
            coverage_ok = False
            reasons.append("caption_gap")
        if mids[n - 1]:
            coverage_ok = False
            reasons.append("mid_sentence")
        starts = [s.start for s in d.segs if s.start is not None]
        ends = [
            s.end if s.end is not None else s.start
            for s in d.segs
            if s.start is not None
        ]
        built.append(
            {
                "episode_no": n,
                "start_s": min(starts) if starts else None,
                "end_s": max(ends) if ends else None,
                "text": text,
                "chunks": tuple(picked),
                "turns": turns,
                "turns_separable": separable,
                "has_vote": d.in_vote,
                "is_public_hearing": is_hearing,
                "has_public_comment_cue": bool(_PUBLIC_COMMENT.search(text)),
                "keyword_hit": bool(keyword_pattern and keyword_pattern.search(text)),
                "coverage_ok": coverage_ok,
                "truncated": truncated,
                "dropped_chunks": dropped,
                "reasons": tuple(reasons),
            }
        )

    anchors = (
        _anchor([_tokens(b["text"]) for b in built], decisions) if decisions else {}
    )
    episodes: list[Episode] = []
    for i, b in enumerate(built):
        dec = anchors.get(i)
        episodes.append(
            Episode(
                video_id=video_id,
                item_name=(dec.headline or dec.statement) if dec else None,
                decision_id=dec.decision_id if dec else None,
                **b,
            )
        )
    return episodes


# decision_id ("D001") repeats in every meeting, so joining the two tables on it alone fans out across meetings.
# event_policy_decision is per video and carries headline, outcome and vote tally. The statement is added from
# event_decision only where both the decision id and the analysis id (extraction_key's first field) match.
DECISIONS_SQL = """
    SELECT p.decision_id::text,
           coalesce(d.decision_statement, p.headline) AS statement,
           p.outcome,
           p.vote_tally,
           p.headline
    FROM gold.event_policy_decision p
    LEFT JOIN gold.event_decision d
           ON d.decision_id = p.decision_id
          AND d.analysis_id::text = split_part(p.extraction_key, '|', 1)
    WHERE p.video_id = %s
    ORDER BY p.decision_id
"""


def load_decisions(conn: Any, video_id: str) -> list[Decision]:
    """The paid meeting analysis's decisions for one video (read-only). Empty when it has none."""
    import json

    with conn.cursor() as cur:
        cur.execute(DECISIONS_SQL, [video_id])
        rows = cur.fetchall()
    conn.rollback()  # read-only: end the transaction rather than hold it open
    out: list[Decision] = []
    for decision_id, statement, outcome, tally, headline in rows:
        if isinstance(tally, str):
            try:
                tally = json.loads(tally)
            except ValueError:
                tally = None
        out.append(
            Decision(
                str(decision_id),
                statement or "",
                outcome,
                tally if isinstance(tally, dict) else None,
                headline,
            )
        )
    return out


# --- CLI -------------------------------------------------------------------------------------------------------

SAMPLE_SQL = """
    SELECT video_id, min(topic_id) AS topic_id
    FROM public.topic_transcript_link
    {where}
    GROUP BY video_id
    ORDER BY md5(video_id || %s)
    LIMIT %s
"""
KEYWORDS_SQL = "SELECT keyword_stats FROM public.civicsearch_topic WHERE topic_id = %s"
DURATION_SQL = "SELECT duration_minutes * 60.0 FROM bronze.bronze_event_youtube WHERE video_id = %s LIMIT 1"


def _keyword_pattern(
    conn: Any, topic_id: int, cache: dict[int, re.Pattern[str] | None]
) -> re.Pattern[str] | None:
    import json

    if topic_id not in cache:
        with conn.cursor() as cur:
            cur.execute(KEYWORDS_SQL, [topic_id])
            row = cur.fetchone()
        conn.rollback()
        stats = row[0] if row else None
        if isinstance(stats, str):
            stats = json.loads(stats)
        words = [str(k) for k in (stats or [])]
        cache[topic_id] = (
            re.compile("|".join(re.escape(w) for w in words), re.IGNORECASE)
            if words
            else None
        )
    return cache[topic_id]


def _video_seconds(conn: Any, video_id: str) -> float | None:
    import psycopg2

    try:
        with conn.cursor() as cur:
            cur.execute(DURATION_SQL, [video_id])
            row = cur.fetchone()
        conn.rollback()
        return float(row[0]) if row and row[0] else None
    except (
        psycopg2.Error
    ):  # column absent on an older warehouse: coverage then uses the text only
        conn.rollback()
        return None


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Split sampled topic-linked meetings into item episodes (read-only)."
    )
    p.add_argument(
        "--sample", type=int, default=50, help="how many topic-linked meetings to split"
    )
    p.add_argument(
        "--video-id", default=None, help="split this one video instead of a sample"
    )
    p.add_argument("--seed", default="1791", help="seed for the sample order")
    p.add_argument(
        "--sensitive", action="store_true", help="apply the privacy pre-screen (1.6)"
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="accepted for symmetry; this CLI never writes",
    )
    p.add_argument("--database-url", default="", help="default: DATABASE_URL")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    import psycopg2

    from llm.typesafe.screen_transcripts import _segment_texts  # noqa: F401  (loader parity)
    from llm.typesafe.topic_lean import _load_transcript

    args = build_parser().parse_args(argv)
    url = args.database_url or os.environ.get("DATABASE_URL", "")
    if not url:
        raise SystemExit("Set DATABASE_URL (or pass --database-url)")
    conn = psycopg2.connect(url)
    conn.set_session(readonly=True, autocommit=False)
    totals: Counter[str] = Counter()
    kw_cache: dict[int, re.Pattern[str] | None] = {}
    try:
        with conn.cursor() as cur:
            if args.video_id:
                cur.execute(
                    "SELECT video_id, min(topic_id) FROM public.topic_transcript_link WHERE video_id = %s GROUP BY 1",
                    [args.video_id],
                )
            else:
                cur.execute(SAMPLE_SQL.format(where=""), [args.seed, args.sample])
            picks = cur.fetchall()
        conn.rollback()
        for video_id, topic_id in picks:
            row = _load_transcript(conn, video_id)
            conn.rollback()
            if not row:
                totals["no_transcript"] += 1
                continue
            from llm.gemini.transcript_db import normalize_transcript_row

            yt = normalize_transcript_row(row)
            if not yt:
                totals["no_transcript"] += 1
                continue
            decisions = load_decisions(conn, video_id)
            eps = split_episodes(
                video_id,
                yt["segments"],
                video_seconds=_video_seconds(conn, video_id),
                keyword_pattern=_keyword_pattern(conn, topic_id, kw_cache),
                decisions=decisions,
                sensitive=args.sensitive,
            )
            matched = sum(1 for e in eps if e.decision_id)
            totals["meetings"] += 1
            totals["episodes"] += len(eps)
            totals["keyword_episodes"] += sum(e.keyword_hit for e in eps)
            totals["truncated"] += sum(e.truncated for e in eps)
            totals["coverage_fail"] += sum(not e.coverage_ok for e in eps)
            totals["keyword_coverage_fail"] += sum(
                e.keyword_hit and not e.coverage_ok for e in eps
            )
            for e in eps:
                for r in e.reasons:
                    totals[f"reason:{r}"] += 1
            totals["privacy_dropped_chunks"] += sum(e.dropped_chunks for e in eps)
            totals["turns_separable"] += sum(e.turns_separable for e in eps)
            totals["decisions"] += len(decisions)
            totals["decisions_matched"] += matched
            totals["meetings_with_decisions"] += bool(decisions)
            totals["hearings"] += sum(e.is_public_hearing for e in eps)
            logger.info(
                "{}: {} episodes, {} keyword, {} truncated, {} coverage fail, {} decisions matched of {}",
                video_id,
                len(eps),
                sum(e.keyword_hit for e in eps),
                sum(e.truncated for e in eps),
                sum(not e.coverage_ok for e in eps),
                matched,
                len(decisions),
            )
    finally:
        conn.close()
    n, e = totals["meetings"], totals["episodes"]
    if n:
        logger.success(
            "{} meetings, {:.1f} episodes/meeting; keyword episodes {:.1%}; truncated {:.1%}; coverage fail {:.1%}; "
            "turns separable {:.1%}; decision match {:.1%} of {} decisions ({} meetings with decisions); "
            "privacy-dropped chunks {}",
            n,
            e / n,
            totals["keyword_episodes"] / max(e, 1),
            totals["truncated"] / max(e, 1),
            totals["coverage_fail"] / max(e, 1),
            totals["turns_separable"] / max(e, 1),
            totals["decisions_matched"] / max(totals["decisions"], 1),
            totals["decisions"],
            totals["meetings_with_decisions"],
            totals["privacy_dropped_chunks"],
        )
    print(dict(totals))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
