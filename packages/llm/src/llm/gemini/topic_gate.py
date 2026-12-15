"""Free gate before the paid meeting read (#3099).

A meeting the keyword linker tags for a Tier 1 topic is read whole by Gemini and Claude. Many only mention the topic
in passing, and deep analysis there is wasted (owner, 2026-12-10). The gate decides ``read`` or ``skip`` from data we
already hold, with no paid call:

* the topic links (``gold.topic_transcript_link``) say which Tier 1 topics the meeting was tagged for,
* the timed YouTube captions (``gold.event_documents.segments``) say where in the meeting the topic's phrases fall,
* the stored Jev topic screens (``mentions_*_p``) only *rescue* a meeting toward ``read``; they never cause a skip.

A topic is **substantive** when its phrases come in a stretch: at least ``MIN_STRETCH_HITS`` hits, each within
``MAX_GAP_SECONDS`` of the one before, covering at least ``MIN_STRETCH_SECONDS``. That is a hearing, an agenda item or
a discussion, however small a share of a long meeting. Scattered mentions are a passing mention. A meeting is read
when its substantive minutes reach ``READ_MINUTES``; a substantive meeting is always read whole, never clipped to the
stretch. When the gate cannot judge (no captions, no phrase found) it reads: it errs toward reading.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

# topic_id in gold.civicsearch_topic -> Tier 1 topic slug (audio_extract.TIER1_TOPICS)
TIER1_TOPIC_IDS: dict[int, str] = {
    100001: "data-centers",
    100004: "license-plate-readers",
    100003: "short-term-rentals",
    100018: "homelessness-and-shelters",
    100109: "homelessness-and-shelters",
    100010: "traffic-safety",
    100144: "access-to-health-care",
    100002: "access-to-health-care",  # water fluoridation is a health sub-question
    100145: "jobs-and-workforce",
    100146: "entertainment",
}
# Jev screens exist only for these two (bronze_transcript_screen_jev)
JEV_COLUMN: dict[str, str] = {
    "data-centers": "mentions_data_center_p",
    "short-term-rentals": "mentions_short_term_rentals_p",
}
JEV_RESCUE_P = 0.5

MAX_GAP_SECONDS = 180  # hits further apart than this start a new stretch
MIN_STRETCH_HITS = 3
MIN_STRETCH_SECONDS = 60
STRETCH_PAD_SECONDS = 30  # a stretch's first and last hit sit inside the talk, not at its edges
READ_MINUTES = 3.0  # substantive minutes needed to read
# A meeting with more phrase hits than this is always read, however scattered. Measured on the 60 meetings already read
# (#3099): captions cannot tell a passing mention from a short agenda item (a vote on a data center item can be 1 hit),
# so the default skips nothing the captions show; raise it only by choice (`gate --max-skip-hits`), knowing the cost.
MAX_SKIP_HITS = 0


@dataclass
class TopicScore:
    slug: str
    hits: int = 0
    minutes_with_hits: int = 0
    substantive_minutes: float = 0.0
    stretches: list[tuple[int, int, int]] = field(default_factory=list)  # (start_s, end_s, hits)


def phrase_regex(phrases: Iterable[str]) -> re.Pattern[str] | None:
    """Case-insensitive word-start regex for a topic's phrases; spaces and hyphens match each other."""
    parts = []
    for p in sorted({p.strip().lower() for p in phrases if p and p.strip()}, key=len, reverse=True):
        words = re.split(r"[\s\-]+", p)
        parts.append(r"[\s\-]+".join(re.escape(w) for w in words))
    if not parts:
        return None
    return re.compile(r"\b(?:" + "|".join(parts) + r")", re.IGNORECASE)


def hit_seconds(cues: Sequence[tuple[float, str]], rx: re.Pattern[str]) -> list[int]:
    """Second of every phrase hit. Cues are joined so a phrase split across two captions is still found."""
    if not cues:
        return []
    text_parts: list[str] = []
    starts: list[int] = []  # char offset of each cue in the joined text
    pos = 0
    for _, t in cues:
        starts.append(pos)
        t = (t or "").replace("\n", " ")
        text_parts.append(t)
        pos += len(t) + 1
    joined = " ".join(text_parts)
    out: list[int] = []
    import bisect

    for m in rx.finditer(joined):
        i = bisect.bisect_right(starts, m.start()) - 1
        out.append(int(cues[max(i, 0)][0]))
    return out


def stretches(seconds: Sequence[int]) -> list[tuple[int, int, int]]:
    """Group hits into stretches: (first hit, last hit, hits), a new one whenever the gap passes MAX_GAP_SECONDS."""
    out: list[tuple[int, int, int]] = []
    for s in sorted(seconds):
        if out and s - out[-1][1] <= MAX_GAP_SECONDS:
            a, _, n = out[-1]
            out[-1] = (a, s, n + 1)
        else:
            out.append((s, s, 1))
    return out


def score_topic(slug: str, seconds: Sequence[int]) -> TopicScore:
    sc = TopicScore(slug=slug, hits=len(seconds), minutes_with_hits=len({s // 60 for s in seconds}))
    for a, b, n in stretches(seconds):
        span = b - a
        if n >= MIN_STRETCH_HITS and span >= MIN_STRETCH_SECONDS:
            sc.stretches.append((a, b, n))
            sc.substantive_minutes += (span + 2 * STRETCH_PAD_SECONDS) / 60
    sc.substantive_minutes = round(sc.substantive_minutes, 1)
    return sc


def gate_meeting(
    video_id: str,
    topic_ids: Sequence[int],
    cues: Sequence[tuple[float, str]],
    phrases_by_topic: dict[int, Sequence[str]],
    jev: dict[str, float | None] | None = None,
    *,
    read_minutes: float = READ_MINUTES,
    max_skip_hits: int = MAX_SKIP_HITS,
) -> dict[str, Any]:
    """One output row: ``{video_id, topic_ids, decision, reason, keyword_hits, minutes_with_hits,
    substantive_minutes, priority}``. Priority is the substantive minutes (read the biggest first), 0 for a skip."""
    slugs = sorted({TIER1_TOPIC_IDS[t] for t in topic_ids if t in TIER1_TOPIC_IDS})
    row: dict[str, Any] = {
        "video_id": video_id,
        "topic_ids": sorted(topic_ids),
        "decision": "read",
        "reason": "",
        "keyword_hits": 0,
        "minutes_with_hits": 0,
        "substantive_minutes": 0.0,
        "priority": 0.0,
    }
    if not cues:
        row["reason"] = "no captions to judge from: read"
        return row
    # hits per Tier 1 topic slug, over the phrases of every linked topic id under it
    seconds: dict[str, list[int]] = {s: [] for s in slugs}
    for t in topic_ids:
        slug = TIER1_TOPIC_IDS.get(t)
        rx = phrase_regex(phrases_by_topic.get(t, ()))
        if slug and rx:
            seconds[slug].extend(hit_seconds(cues, rx))
    scores = [score_topic(s, sorted(set(v))) for s, v in seconds.items()]
    row["keyword_hits"] = sum(sc.hits for sc in scores)
    row["minutes_with_hits"] = len({x // 60 for v in seconds.values() for x in v})
    row["substantive_minutes"] = round(sum(sc.substantive_minutes for sc in scores), 1)
    row["priority"] = row["substantive_minutes"]
    substantive = [sc for sc in scores if sc.substantive_minutes >= read_minutes]
    if substantive:
        row["topic_ids"] = sorted(t for t in topic_ids if TIER1_TOPIC_IDS.get(t) in {sc.slug for sc in substantive})
        best = max(substantive, key=lambda s: s.substantive_minutes)
        row["reason"] = (
            f"{best.slug}: {len(best.stretches)} stretch(es) of talk, {best.substantive_minutes} min "
            f"({best.hits} hits): read whole"
        )
        return row
    if not slugs:
        row["reason"] = "no Tier 1 topic link: nothing to judge, read"
        return row
    if row["keyword_hits"] == 0:
        row["reason"] = "linked, but no phrase found in the captions: cannot judge, read"
        row["priority"] = 0.0
        return row
    if row["keyword_hits"] > max_skip_hits:
        row["reason"] = (
            f"{row['keyword_hits']} hit(s) in {row['minutes_with_hits']} minute(s) but no stretch of talk; "
            f"above the {max_skip_hits}-hit skip limit: read"
        )
        return row
    for sc in scores:
        col = JEV_COLUMN.get(sc.slug)
        p = (jev or {}).get(col) if col else None
        if p is not None and p >= JEV_RESCUE_P:
            row["reason"] = f"{sc.slug}: passing in captions, but Jev topic screen p={p:.2f}: read"
            return row
    row["decision"] = "skip"
    row["priority"] = 0.0
    row["reason"] = (
        f"passing mention: {row['keyword_hits']} hit(s) in {row['minutes_with_hits']} minute(s), "
        f"{row['substantive_minutes']} substantive min (< {read_minutes})"
    )
    return row


def load_gate_inputs(video_ids: Sequence[str], database_url: str | None = None) -> dict[str, Any]:
    """Read-only warehouse reads: links, captions, topic phrases and Jev screens for the videos."""
    import psycopg2

    from llm.typesafe.screen_transcripts import _database_url

    conn = psycopg2.connect(_database_url(database_url or ""))
    ids = list(video_ids)
    topics = list(TIER1_TOPIC_IDS)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select video_id, topic_id from gold.topic_transcript_link where video_id = any(%s) and topic_id = any(%s)",
                (ids, topics),
            )
            links: dict[str, list[int]] = {}
            for v, t in cur.fetchall():
                links.setdefault(v, []).append(t)
            cur.execute("select topic_id, keyword_stats from gold.civicsearch_topic where topic_id = any(%s)", (topics,))
            phrases = {t: list(k or []) for t, k in cur.fetchall()}
            cues: dict[str, list[tuple[float, str]]] = {}
            cur.execute(
                "select distinct on (video_id) video_id, segments from gold.event_documents "
                "where video_id = any(%s) and segments is not null order by video_id, content_length desc nulls last",
                (ids,),
            )
            for v, segs in cur.fetchall():
                cues[v] = sorted(
                    (float(c["start"]), c.get("text") or "") for c in (segs or []) if c.get("start") is not None
                )
            cols = ", ".join(sorted(set(JEV_COLUMN.values())))
            cur.execute(
                f"select distinct on (video_id) video_id, {cols} from bronze.bronze_transcript_screen_jev "
                "where video_id = any(%s) order by video_id, screened_at desc",
                (ids,),
            )
            names = sorted(set(JEV_COLUMN.values()))
            jev = {r[0]: dict(zip(names, r[1:])) for r in cur.fetchall()}
    finally:
        conn.close()
    return {"links": links, "phrases": phrases, "cues": cues, "jev": jev}


def gate_meetings(
    video_ids: Sequence[str],
    inputs: dict[str, Any] | None = None,
    *,
    read_minutes: float = READ_MINUTES,
    max_skip_hits: int = MAX_SKIP_HITS,
) -> list[dict[str, Any]]:
    """Gate every video; rows come back in the order given. Free: warehouse reads only."""
    inp = inputs or load_gate_inputs(video_ids)
    return [
        gate_meeting(
            v,
            inp["links"].get(v, []),
            inp["cues"].get(v, []),
            inp["phrases"],
            inp["jev"].get(v),
            read_minutes=read_minutes,
            max_skip_hits=max_skip_hits,
        )
        for v in video_ids
    ]


def priority_order(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """``read`` rows only, most substantive first (stable for ties)."""
    return sorted((r for r in rows if r["decision"] == "read"), key=lambda r: -r["priority"])
