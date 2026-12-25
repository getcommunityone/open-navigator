"""Free side-or-vote scorer before the paid meeting read (#3203).

The paid two-pass read (``audio_extract``: Gemini transcript, then Claude) found nothing for the map in 158 of the
first 271 meetings it read: no member of the public took a side and officials took no vote on a topic. The free gate
(#3139, ``llm.gemini.topic_gate``) and the Haiku caption screen (#3142, ``llm.claude.topic_screen``) ask whether a
meeting is *substantive* about a topic, not whether it is likely to have a public side or a vote. This scorer asks the
second question from the transcript text we already hold, for free.

For each (meeting, Tier 1 topic) it finds the topic's phrases (the keyword linker's own, ``gold.civicsearch_topic``)
and counts, in a window of words around them:

* public-speaking markers ("public hearing", "citizens to be heard", "state your name", "three minutes", "podium"),
* vote markers ("motion", "is there a second", "all in favor", "roll call", "aye", "motion carries", "opposed"),
* stance words ("oppose", "support", "against", "concerned", "I live"),

plus the number of topic phrase hits and whether the topic is in an agenda or minutes text we hold for that meeting
(``bronze.bronze_meeting_document_text``, matched on place and date; nothing is fetched). The score is a weighted sum
of ``log(1 + count)`` per signal plus a per-topic base, fitted as a logistic regression on the read meetings' labels
(:func:`fit`). A meeting's score is its best topic's. The window is counted in words, not seconds, so the same rule
runs on timed YouTube captions and on untimed LocalView or OpenPublica text.

Transcripts are read DB-first and read-only: the timed caption cues ``llm.claude.topic_screen.load_cues`` reads
(``bronze.bronze_event_youtube_transcript.segments``), else that table's ``raw_text``, else the longest
``gold.event_documents`` transcript. No paid call is made anywhere in this module.

Run:
  ``python -m llm.claude.side_vote_score calibrate --out-dir data/cache/side_vote_score``
  ``python -m llm.claude.side_vote_score score --state AL --years 2023-2025 --out data/cache/side_vote_score/al.jsonl``
Then ``python -m llm.gemini.audio_extract batch --ranked <scores.jsonl> ...`` reads the highest scores first.
"""

from __future__ import annotations

import argparse
import bisect
import hashlib
import json
import math
import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core_lib.text import strip_inline_timestamps
from loguru import logger

SCORER_VERSION = "side-vote-v1"

#: The seven Tier 1 topics (owner, 2026-12-10) by their primary ``civicsearch_topic`` id: the candidate links.
PRIMARY_TOPIC_ID: dict[str, int] = {
    "data-centers": 100001,
    "license-plate-readers": 100004,
    "short-term-rentals": 100003,
    "homelessness-and-shelters": 100018,
    "traffic-safety": 100010,
    "access-to-health-care": 100144,
    "jobs-and-workforce": 100145,
}
#: Every topic id the paid read can file a side or vote under, by Tier 1 slug. Local taxation (100132) is the
#: abatement sub-question the read files under jobs (``audio_extract.PLANNED_SUBQUESTIONS``).
LABEL_TOPIC_SLUG: dict[int, str] = {
    100001: "data-centers",
    100004: "license-plate-readers",
    100003: "short-term-rentals",
    100018: "homelessness-and-shelters",
    100109: "homelessness-and-shelters",
    100010: "traffic-safety",
    100144: "access-to-health-care",
    100002: "access-to-health-care",
    100145: "jobs-and-workforce",
    100132: "jobs-and-workforce",
}
TOPICS = tuple(PRIMARY_TOPIC_ID)

#: Words before and after a topic phrase that count as "near" it (about 2 and 6 minutes at ~150 spoken words a
#: minute): a hearing is opened before the item is named, and the motion and vote come after the talk.
WINDOW_BEFORE_WORDS = 300
WINDOW_AFTER_WORDS = 900
#: Share of meetings with a side or a vote the chosen cut must keep (owner, #3203).
TARGET_RECALL = 0.90
#: A topic is flagged "don't pay" when fewer than this many read meetings had a public side on it, or the side
#: rate is below ``RARE_SIDE_RATE``.
RARE_SIDE_MEETINGS = 3
RARE_SIDE_RATE = 0.05
READ_USD = 0.10
SCREEN_USD = 0.0025
FOLDS = 5

YES_NO_OUTCOMES = ("passed", "failed")

PUBLIC_MARKERS = (
    r"public hearings?",
    r"public comments?",
    r"public participation",
    r"citizens? (?:to be heard|comments?|participation)",
    r"(?:state|give us) your (?:full )?name",
    r"name and (?:your )?address",
    r"address for the record",
    r"for the record",
    r"(?:three|3|five|5) minutes",
    r"podium",
    r"come (?:forward|to the (?:podium|microphone|mic))",
    r"signed up to speak",
    r"sign up sheet",
    r"wish(?:es)? to (?:speak|address)",
    r"(?:would like|wants?|care) to (?:speak|address the (?:council|commission|board))",
    r"anyone (?:else )?(?:here )?(?:who )?(?:would like|wishes|wants|that would like) to (?:speak|comment)",
    r"open the (?:public )?hearing",
    r"close the (?:public )?hearing",
    r"speak (?:for|against|in favor)",
)
VOTE_MARKERS = (
    r"motion",
    r"(?:i )?move (?:to|that we) (?:approve|adopt|deny|accept|table)",
    r"so moved",
    r"is there a second",
    r"(?:i'll|i will|i) second",
    r"seconded",
    r"second the motion",
    r"all (?:those )?in favor",
    r"roll call",
    r"ayes?",
    r"nays?",
    r"(?:any|all) opposed",
    r"motion (?:carries|carried|passes|passed|fails|failed)",
    r"unanimous(?:ly)?",
    r"call the (?:vote|question|roll)",
)
STANCE_MARKERS = (
    r"oppose[ds]?",
    r"opposition",
    r"support(?:s|ed|ing)?",
    r"in favor of",
    r"against",
    r"concern(?:s|ed)?",
    r"(?:i|we) live",
    r"i've lived",
    r"my (?:neighborhood|home|house|street|family|kids|children)",
    r"our (?:neighborhood|community|street)",
    r"please vote",
    r"(?:i|we) urge",
)
SIGNALS = (
    "public_markers",
    "vote_markers",
    "stance_markers",
    "topic_hits",
    "agenda_hit",
)


def _marker_regex(patterns: Iterable[str]) -> re.Pattern[str]:
    return re.compile(r"(?<![a-z0-9'])(?:" + "|".join(patterns) + r")(?![a-z0-9'])")


PUBLIC_RX = _marker_regex(PUBLIC_MARKERS)
VOTE_RX = _marker_regex(VOTE_MARKERS)
STANCE_RX = _marker_regex(STANCE_MARKERS)


# --- Text ---------------------------------------------------------------------------------------------------------


def text_from_cues(cues: Sequence[tuple[float, str]]) -> str:
    """Caption cues in time order as one text (a phrase split across two cues is still found)."""
    return " ".join(
        (t or "").replace("\n", " ") for _, t in sorted(cues, key=lambda c: c[0])
    )


def topic_regex(phrases: Iterable[str]) -> re.Pattern[str] | None:
    """A topic's phrases on normalized text (lower case, punctuation gone): spaces and hyphens both become spaces."""
    from llm.claude.topic_screen import normalize

    parts = sorted(
        {normalize(p) for p in phrases if p and normalize(p)}, key=len, reverse=True
    )
    if not parts:
        return None
    return re.compile(
        r"(?<![a-z0-9'])(?:" + "|".join(re.escape(p) for p in parts) + r")(?![a-z0-9'])"
    )


class WordIndex:
    """A normalized text and the word number of each character offset, to measure distance in words."""

    def __init__(self, raw: str) -> None:
        from llm.claude.topic_screen import normalize

        self.text = normalize(raw)
        self._spaces = [m.start() for m in re.finditer(" ", self.text)]
        self.words = len(self._spaces) + 1 if self.text else 0

    def word_at(self, offset: int) -> int:
        return bisect.bisect_right(self._spaces, offset)

    def positions(self, rx: re.Pattern[str]) -> list[int]:
        return [self.word_at(m.start()) for m in rx.finditer(self.text)]


def windows(
    hits: Sequence[int],
    before: int = WINDOW_BEFORE_WORDS,
    after: int = WINDOW_AFTER_WORDS,
) -> list[tuple[int, int]]:
    """Merged ``[start, end]`` word ranges around each topic hit."""
    out: list[tuple[int, int]] = []
    for h in sorted(hits):
        a, b = max(h - before, 0), h + after
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def count_in(positions: Sequence[int], spans: Sequence[tuple[int, int]]) -> int:
    """Positions that fall in any span (each counted once)."""
    starts = [a for a, _ in spans]
    n = 0
    for p in positions:
        i = bisect.bisect_right(starts, p) - 1
        if i >= 0 and p <= spans[i][1]:
            n += 1
    return n


@dataclass
class MeetingText:
    """Markers found once per meeting; topic signals are counted from them per topic."""

    index: WordIndex
    public: list[int] = field(default_factory=list)
    vote: list[int] = field(default_factory=list)
    stance: list[int] = field(default_factory=list)

    @classmethod
    def from_text(cls, raw: str) -> MeetingText:
        idx = WordIndex(raw)
        return cls(
            idx,
            idx.positions(PUBLIC_RX),
            idx.positions(VOTE_RX),
            idx.positions(STANCE_RX),
        )


def topic_signals(
    meeting: MeetingText,
    rx: re.Pattern[str] | None,
    *,
    agenda_hit: bool = False,
    before: int = WINDOW_BEFORE_WORDS,
    after: int = WINDOW_AFTER_WORDS,
) -> dict[str, int]:
    """Signal counts for one topic in one meeting: markers inside the windows around the topic's phrases."""
    hits = meeting.index.positions(rx) if rx is not None else []
    spans = windows(hits, before, after)
    return {
        "public_markers": count_in(meeting.public, spans),
        "vote_markers": count_in(meeting.vote, spans),
        "stance_markers": count_in(meeting.stance, spans),
        "topic_hits": len(hits),
        "agenda_hit": int(bool(agenda_hit)),
    }


# --- The score ----------------------------------------------------------------------------------------------------

#: Fitted by ``calibrate`` on the 271 read meetings (2026-12-11; see the docs page). A signal's weight multiplies
#: ``log(1 + count)``; ``agenda_hit`` is 0 or 1. ``topic_base`` adds per topic. Score = intercept + both.
WEIGHTS: dict[str, Any] = {
    "intercept": -3.4006,
    "signals": {
        "public_markers": 0.1172,
        "vote_markers": 0.4617,
        "stance_markers": 0.0897,
        "topic_hits": 0.9489,
        "agenda_hit": 0.8798,
    },
    "topic_base": {
        "data-centers": 0.472,
        "license-plate-readers": -0.1759,
        "short-term-rentals": -0.4327,
        "homelessness-and-shelters": -0.3122,
        "traffic-safety": 0.9418,
        "access-to-health-care": -0.5688,
        "jobs-and-workforce": 0.0758,
    },
    #: keeps 90% of the read meetings with a side or a yes/no vote, on their held-out scores
    "cut": -1.9293,
}


def features(signals: dict[str, int]) -> list[float]:
    return [
        float(signals["agenda_hit"])
        if name == "agenda_hit"
        else math.log1p(signals[name])
        for name in SIGNALS
    ]


def score(
    signals: dict[str, int], topic: str, weights: dict[str, Any] | None = None
) -> float:
    """The log-odds that the paid read finds a public side or a yes/no vote on this topic in this meeting."""
    w = weights or WEIGHTS
    s = w["intercept"] + w["topic_base"].get(topic, 0.0)
    for name, x in zip(SIGNALS, features(signals), strict=True):
        s += w["signals"][name] * x
    return round(s, 4)


def _logistic(x: Any, y: Any, c: float, iters: int = 100) -> tuple[float, Any]:
    """L2-penalised logistic regression by Newton's method (no intercept penalty), the objective scikit-learn's
    ``LogisticRegression(C=c)`` minimises: ``c * sum(log loss) + 0.5 * |w|^2``. numpy only, so CI needs no sklearn."""
    import numpy as np

    n, d = x.shape
    xa = np.hstack([np.ones((n, 1)), x])
    beta = np.zeros(d + 1)
    reg = np.eye(d + 1) / c
    reg[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-(xa @ beta)))
        grad = xa.T @ (p - y) + reg @ beta
        hess = (xa * (p * (1 - p))[:, None]).T @ xa + reg + 1e-9 * np.eye(d + 1)
        step = np.linalg.solve(hess, grad)
        beta -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return float(beta[0]), beta[1:]


def fit(pairs: Sequence[dict[str, Any]], c: float = 1.0) -> dict[str, Any]:
    """Logistic regression on ``pairs`` (each ``{topic, signals, label}``): one weight per signal plus a base per
    topic, L2-regularised, so a topic with few labels stays near the common intercept."""
    import numpy as np

    x = np.array(
        [
            features(p["signals"]) + [1.0 if p["topic"] == t else 0.0 for t in TOPICS]
            for p in pairs
        ]
    )
    y = np.array([int(p["label"]) for p in pairs], dtype=float)
    if not len(y):
        raise ValueError("fit needs at least one labelled pair")
    if (
        y.min() == y.max()
    ):  # one class only (a small subset or fold): a smoothed base rate, no signal weights
        logger.warning(
            "Only one label in {} pairs: fitting the base rate alone", len(y)
        )
        pos = float(y.sum())
        return {
            "intercept": round(math.log((pos + 0.5) / (len(y) - pos + 0.5)), 4),
            "signals": dict.fromkeys(SIGNALS, 0.0),
            "topic_base": dict.fromkeys(TOPICS, 0.0),
            "cut": 0.0,
        }
    intercept, coef_arr = _logistic(x, y, c)
    coef = [round(float(v), 4) for v in coef_arr]
    return {
        "intercept": round(intercept, 4),
        "signals": dict(zip(SIGNALS, coef[: len(SIGNALS)], strict=True)),
        "topic_base": dict(zip(TOPICS, coef[len(SIGNALS) :], strict=True)),
        "cut": 0.0,
    }


def choose_cut(
    scores: Sequence[float], labels: Sequence[bool], target: float = TARGET_RECALL
) -> float:
    """The highest cut that keeps at least ``target`` of the positives (score >= cut is read): the most skipped."""
    pos = sorted((s for s, y in zip(scores, labels, strict=True) if y), reverse=True)
    if not pos:
        return min(scores) if scores else 0.0
    need = math.ceil(target * len(pos))
    return pos[need - 1]


def meeting_scores(rows: Iterable[dict[str, Any]]) -> dict[str, float]:
    """A meeting's score is its best topic's."""
    best: dict[str, float] = {}
    for r in rows:
        v = r["video_id"]
        best[v] = max(best.get(v, -math.inf), r["score"])
    return best


def precision_recall(
    predicted: Sequence[bool], labels: Sequence[bool]
) -> dict[str, Any]:
    tp = sum(1 for p, y in zip(predicted, labels, strict=True) if p and y)
    fp = sum(1 for p, y in zip(predicted, labels, strict=True) if p and not y)
    fn = sum(1 for p, y in zip(predicted, labels, strict=True) if not p and y)
    tn = len(labels) - tp - fp - fn
    return {
        "n": len(labels),
        "positives": tp + fn,
        "predicted_read": tp + fp,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "tn": tn,
        "precision": round(tp / (tp + fp), 3) if tp + fp else None,
        "recall": round(tp / (tp + fn), 3) if tp + fn else None,
    }


def fold_of(video_id: str, folds: int = FOLDS, salt: str = "") -> int:
    """A stable fold per meeting (all its topics go together), from a hash of the id."""
    return int(hashlib.sha256((salt + video_id).encode()).hexdigest(), 16) % folds


def oof_meeting_scores(
    pairs: Sequence[dict[str, Any]], folds: int = FOLDS, salt: str = ""
) -> tuple[dict[str, float], list[dict[str, Any]]]:
    """Each meeting's best-topic score from weights fitted without it (``folds``-fold, split by meeting)."""
    out: dict[str, float] = {}
    fold_weights: list[dict[str, Any]] = []
    for k in range(folds):
        train = [p for p in pairs if fold_of(p["video_id"], folds, salt) != k]
        test = [p for p in pairs if fold_of(p["video_id"], folds, salt) == k]
        if not test:
            continue
        w = fit(train)
        fold_weights.append(w)
        out.update(
            meeting_scores(
                {"video_id": p["video_id"], "score": score(p["signals"], p["topic"], w)}
                for p in test
            )
        )
    return out, fold_weights


def cross_validate(
    pairs: Sequence[dict[str, Any]],
    meeting_label: dict[str, bool],
    folds: int = FOLDS,
    target: float = TARGET_RECALL,
) -> tuple[dict[str, bool], dict[str, float], list[float]]:
    """Held-out read/skip per meeting: each outer fold is scored by weights fitted on the other folds, at a cut chosen
    from those folds' own held-out scores (an inner cross-validation), so neither the weights nor the cut have seen
    the meetings they decide. Returns ``(meeting_read, meeting_oof_score, fold_cuts)``."""
    meeting_read: dict[str, bool] = {}
    oof: dict[str, float] = {}
    cuts: list[float] = []
    for k in range(folds):
        train = [p for p in pairs if fold_of(p["video_id"], folds) != k]
        test = [p for p in pairs if fold_of(p["video_id"], folds) == k]
        inner, _ = oof_meeting_scores(train, folds - 1, salt="inner")
        ids = sorted(inner)
        cut = choose_cut(
            [inner[v] for v in ids], [meeting_label.get(v, False) for v in ids], target
        )
        cuts.append(round(cut, 4))
        w = fit(train)
        for v, s in meeting_scores(
            {"video_id": p["video_id"], "score": score(p["signals"], p["topic"], w)}
            for p in test
        ).items():
            oof[v] = s
            meeting_read[v] = s >= cut
    return meeting_read, oof, cuts


def rare_side_topics(
    side_meetings: dict[str, int], read_meetings: dict[str, int]
) -> list[str]:
    """Topics where a public side is rare among read meetings: don't pay, use share and survey."""
    out = []
    for t in TOPICS:
        n, sides = read_meetings.get(t, 0), side_meetings.get(t, 0)
        if sides < RARE_SIDE_MEETINGS or (n and sides / n < RARE_SIDE_RATE):
            out.append(t)
    return out


def cost_per_hit(
    reads: float,
    hits: float,
    read_usd: float = READ_USD,
    screens: float = 0,
    screen_usd: float = SCREEN_USD,
) -> float | None:
    """Dollars per meeting with something to report."""
    return round((reads * read_usd + screens * screen_usd) / hits, 3) if hits else None


# --- Ranked list for the batch ------------------------------------------------------------------------------------


def load_rows(path: str | Path) -> list[dict[str, Any]]:
    """Score rows from a JSON lines file (or a JSON list)."""
    text = Path(path).read_text()
    if text.lstrip().startswith("["):
        return json.loads(text)
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def rank_meetings(
    meetings: Sequence[dict[str, Any]], rows: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """``meetings`` ordered by the scorer, highest first. A meeting all of whose topic rows say ``skip`` is dropped (a
    row with no ``predicted`` counts as read); a
    meeting the scorer has no row for keeps its place after the scored ones (the scorer could not judge it: read)."""
    best: dict[str, float] = {}
    read: set[str] = set()
    for r in rows:
        v = r["video_id"]
        best[v] = max(best.get(v, -math.inf), float(r["score"]))
        if (
            r.get("predicted") != "skip"
        ):  # only an explicit skip drops a meeting; a row without a decision reads
            read.add(v)
    scored = [m for m in meetings if m["video_id"] in read]
    unscored = [m for m in meetings if m["video_id"] not in best]
    dropped = [
        m for m in meetings if m["video_id"] in best and m["video_id"] not in read
    ]
    for m in dropped:
        logger.info(
            "Scorer skips {}: best score {:.2f} under the cut",
            m["video_id"],
            best[m["video_id"]],
        )
    return sorted(scored, key=lambda m: -best[m["video_id"]]) + unscored


# --- The warehouse (read-only) ------------------------------------------------------------------------------------


def _connect(database_url: str | None):
    import psycopg2

    from llm.typesafe.screen_transcripts import _database_url

    return psycopg2.connect(_database_url(database_url or ""))


def load_phrases(database_url: str | None = None) -> dict[str, re.Pattern[str] | None]:
    """Each Tier 1 topic's phrase regex, over every topic id the free gate files under it."""
    from llm.gemini.topic_gate import TIER1_TOPIC_IDS

    conn = _connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select topic_id, keyword_stats from gold.civicsearch_topic where topic_id = any(%s)",
                (list(TIER1_TOPIC_IDS),),
            )
            by_slug: dict[str, list[str]] = defaultdict(list)
            for tid, kw in cur.fetchall():
                by_slug[TIER1_TOPIC_IDS[tid]].extend(kw or [])
    finally:
        conn.close()
    return {t: topic_regex(by_slug.get(t, [])) for t in TOPICS}


def load_texts(
    video_ids: Sequence[str], database_url: str | None = None
) -> dict[str, tuple[str, str]]:
    """``video_id -> (source, text)``, DB-first: timed caption cues (as ``topic_screen`` reads them), else the
    transcript table's ``raw_text``, else the longest ``gold.event_documents`` transcript."""
    from llm.claude.topic_screen import load_cues

    ids = list(dict.fromkeys(video_ids))
    out: dict[str, tuple[str, str]] = {}
    for v, cues in load_cues(ids, database_url).items():
        out[v] = ("captions", text_from_cues(cues))
    left = [v for v in ids if v not in out]
    if not left:
        return out
    conn = _connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select video_id, transcript_source, raw_text from bronze.bronze_event_youtube_transcript "
                "where video_id = any(%s) and raw_text is not null and length(raw_text) > 0",
                (left,),
            )
            for v, src, raw in cur.fetchall():
                out[v] = (src or "raw_text", strip_inline_timestamps(raw))
            left = [v for v in left if v not in out]
            if left:
                cur.execute(
                    "select distinct on (video_id) video_id, document_source, content from gold.event_documents "
                    "where video_id = any(%s) and document_type = 'transcript' and content is not null "
                    "order by video_id, content_length desc nulls last",
                    (left,),
                )
                for v, src, content in cur.fetchall():
                    out[v] = (src or "event_documents", content)
    finally:
        conn.close()
    return out


def load_agenda_hits(
    meetings: dict[str, tuple[str | None, str | None]],
    phrases: dict[str, re.Pattern[str] | None],
    database_url: str | None = None,
) -> dict[tuple[str, str], bool]:
    """``(video_id, topic) -> True`` when an agenda or minutes text we hold for the same place (census geoid) and date
    names the topic. ``meetings`` maps video_id to ``(jurisdiction_id, iso date)``. Nothing is fetched."""
    from llm.claude.topic_screen import normalize

    want: dict[tuple[str, str], list[str]] = defaultdict(list)
    for v, (jid, day) in meetings.items():
        if jid and day:
            want[(jid.rsplit("_", 1)[-1], str(day))].append(v)
    if not want:
        return {}
    conn = _connect(database_url)
    out: dict[tuple[str, str], bool] = {}
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select census_geoid, meeting_date::text, content from bronze.bronze_meeting_document_text "
                "where content is not null and doc_type in ('agenda', 'minutes') and census_geoid = any(%s)",
                (sorted({g for g, _ in want}),),
            )
            for geoid, day, content in cur.fetchall():
                vids = want.get((geoid, day))
                if not vids:
                    continue
                norm = normalize(content)
                for t, rx in phrases.items():
                    if rx is not None and rx.search(norm):
                        for v in vids:
                            out[(v, t)] = True
    finally:
        conn.close()
    return out


def load_labels(database_url: str | None = None) -> dict[str, Any]:
    """The read meetings and their labels, per meeting and per (meeting, topic): a public side, a yes/no vote (a vote
    row on a topic whose outcome is passed or failed), and any vote row on a topic (the looser definition)."""
    conn = _connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "select r.video_id, r.jurisdiction_id, "
                "(select max(event_date)::text from gold.topic_transcript_link l where l.video_id = r.video_id) "
                "from public.meeting_reading r"
            )
            meetings = {v: (j, d) for v, j, d in cur.fetchall()}
            cur.execute(
                "select distinct video_id, topic_id from public.meeting_reading_side "
                "where speaker_group = 'public' and topic_id is not null"
            )
            side = cur.fetchall()
            cur.execute(
                "select video_id, topic_id, coalesce(result, ''), coalesce(derived_outcome, '') "
                "from public.meeting_reading_vote where topic_id is not null"
            )
            votes = cur.fetchall()
            cur.execute(
                "select distinct video_id, topic_id from gold.topic_transcript_link "
                "where video_id = any(%s) and topic_id = any(%s)",
                (list(meetings), list(LABEL_TOPIC_SLUG)),
            )
            links = cur.fetchall()
    finally:
        conn.close()
    lab: dict[str, set[tuple[str, str]]] = {
        "side": set(),
        "vote": set(),
        "vote_any": set(),
    }
    for v, t in side:
        if t in LABEL_TOPIC_SLUG:
            lab["side"].add((v, LABEL_TOPIC_SLUG[t]))
    for v, t, res, der in votes:
        if t not in LABEL_TOPIC_SLUG:
            continue
        lab["vote_any"].add((v, LABEL_TOPIC_SLUG[t]))
        if res in YES_NO_OUTCOMES or der in YES_NO_OUTCOMES:
            lab["vote"].add((v, LABEL_TOPIC_SLUG[t]))
    lab["either"] = lab["side"] | lab["vote"]
    lab["either_any"] = lab["side"] | lab["vote_any"]
    linked = {
        (v, LABEL_TOPIC_SLUG[t])
        for v, t in links
        if LABEL_TOPIC_SLUG[t] in PRIMARY_TOPIC_ID
    }
    return {"meetings": meetings, "pairs": lab, "linked": linked}


# Candidates for the paid read (#3213), one copy per meeting (#3218). A later part of a meeting ("Part 2") shares its
# meeting_key but holds different words (#3272), so it is read on its own and never stands in for another part.
CANDIDATES_SQL = (
    "with l as ("
    " select distinct l.video_id, l.topic_id, extract(year from l.event_date)::int as yr, l.event_date::text as day,"
    " case when k.match_rule = 'same_meeting_part' then l.video_id else coalesce(k.meeting_key, l.video_id) end as meeting_key"
    " from gold.topic_transcript_link l"
    " left join gold.meeting_source_map k on k.source_id = l.video_id"
    " where l.state_code = %s and l.topic_id = any(%s)"
    " and extract(year from l.event_date) between %s and %s"
    ") "
    "select l.video_id, l.topic_id, l.yr, l.day from l "
    "where not exists (select 1 from public.meeting_reading r where r.video_id = l.video_id) "
    "and not exists (select 1 from gold.meeting_source_map k2 join public.meeting_reading r2 on r2.video_id = k2.source_id"
    " where k2.meeting_key = l.meeting_key and k2.match_rule <> 'same_meeting_part') "
    "and not exists (select 1 from public.meeting_reading r3 where r3.video_id = l.meeting_key) "
    "and not (l.video_id <> l.meeting_key"
    " and exists (select 1 from l as y where y.video_id = l.meeting_key and y.topic_id = l.topic_id))"
)


def load_candidates(
    state: str, years: tuple[int, int], database_url: str | None = None
) -> dict[str, Any]:
    """Unread meetings linked to a Tier 1 topic in a state and year range: ``topic_transcript_link`` minus
    ``meeting_reading``.

    One meeting, one read (#3218): a copy is left out when any copy with the same ``meeting_key``
    (``gold.meeting_source_map``) was read, and an Open Publica copy is left out when its YouTube copy is a candidate
    for the same topic, so the YouTube copy is the one read."""
    conn = _connect(database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(CANDIDATES_SQL, (state, list(PRIMARY_TOPIC_ID.values()), years[0], years[1]))
            rows = cur.fetchall()
            cur.execute(
                "select video_id, jurisdiction_id from gold.meeting_video_jurisdiction where video_id = any(%s)",
                (sorted({r[0] for r in rows}),),
            )
            jids = dict(cur.fetchall())
    finally:
        conn.close()
    slug_of = {i: s for s, i in PRIMARY_TOPIC_ID.items()}
    pairs: dict[tuple[str, str], int] = {}
    meetings: dict[str, tuple[str | None, str | None]] = {}
    for v, t, year, day in rows:
        pairs[(v, slug_of[t])] = year
        meetings[v] = (jids.get(v), day)
    return {"pairs": pairs, "meetings": meetings}


# --- Scoring rows -------------------------------------------------------------------------------------------------


def score_pairs(
    texts: dict[str, tuple[str, str]],
    candidates: Iterable[tuple[str, str]],
    phrases: dict[str, re.Pattern[str] | None],
    agenda: dict[tuple[str, str], bool] | None = None,
    weights: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """One row per candidate (meeting, topic) with a transcript: signals, the topic's score, the meeting's (its best
    topic's) and read/skip for the meeting."""
    w = weights or WEIGHTS
    agenda = agenda or {}
    by_video: dict[str, list[str]] = defaultdict(list)
    for v, t in candidates:
        by_video[v].append(t)
    rows: list[dict[str, Any]] = []
    for v in sorted(by_video):
        if v not in texts:
            continue
        src, raw = texts[v]
        mt = MeetingText.from_text(raw)
        for t in sorted(set(by_video[v])):
            sig = topic_signals(
                mt, phrases.get(t), agenda_hit=agenda.get((v, t), False)
            )
            s = score(sig, t, w)
            rows.append(
                {
                    "video_id": v,
                    "topic_id": PRIMARY_TOPIC_ID[t],
                    "topic_slug": t,
                    "score": s,
                    **sig,
                    "predicted": "skip",
                    "scorer_version": SCORER_VERSION,
                    "transcript_source": src,
                }
            )
    best = meeting_scores(rows)
    for r in rows:  # the read is per meeting: every topic row of a meeting whose best topic passes the cut says read
        r["meeting_score"] = best[r["video_id"]]
        r["predicted"] = "read" if best[r["video_id"]] >= w["cut"] else "skip"
    return rows


# --- Haiku screen outputs (already paid; read only) ---------------------------------------------------------------


SCREEN_V1 = "topic-screen-v1"


def load_screen_rows(cache_dir: Path, version: str = SCREEN_V1) -> dict[str, dict[str, Any]]:
    """Saved ``topic_screen`` rows of one prompt ``version``: the per-meeting saved rows and, for v1 only, the AL 2026
    rest run's list (a v1 run). Rows of another version are never mixed in (#3212)."""
    rows: dict[str, dict[str, Any]] = {}
    rest = cache_dir / "al2026-rest-screen.json"
    if version == SCREEN_V1 and rest.exists():
        for r in json.loads(rest.read_text()):
            rows[r["video_id"]] = r
    for f in cache_dir.glob(f"*/{version}-*-row.json"):
        try:
            r = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        rows.setdefault(r["video_id"], r)
    return rows


# --- Calibration --------------------------------------------------------------------------------------------------


LABEL_KINDS = ("side", "vote", "vote_any", "either", "either_any")


def _pair_table(
    pairs: Sequence[tuple[str, str]],
    read: dict[tuple[str, str], bool],
    lab: dict[str, set],
) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for t in (*TOPICS, "all"):
        sel = [p for p in pairs if t in ("all", p[1])]
        pred = [bool(read.get(p, False)) for p in sel]
        out[t] = {
            k: precision_recall(pred, [p in lab[k] for p in sel]) for k in LABEL_KINDS
        }
    return out


def build_pairs(
    texts: dict[str, tuple[str, str]],
    meetings: Sequence[str],
    linked: set[tuple[str, str]],
    phrases: dict[str, re.Pattern[str] | None],
    agenda: dict[tuple[str, str], bool],
) -> dict[tuple[str, str], dict[str, int]]:
    """Signals for each candidate (meeting, topic): a topic linked to the meeting or found in its transcript."""
    out: dict[tuple[str, str], dict[str, int]] = {}
    for v in meetings:
        if v not in texts:
            continue
        mt = MeetingText.from_text(texts[v][1])
        for t in TOPICS:
            sig = topic_signals(
                mt, phrases.get(t), agenda_hit=agenda.get((v, t), False)
            )
            if sig["topic_hits"] or (v, t) in linked:
                out[(v, t)] = sig
    return out


def calibrate(
    texts: dict[str, tuple[str, str]],
    labels: dict[str, Any],
    phrases: dict[str, re.Pattern[str] | None],
    agenda: dict[tuple[str, str], bool],
    screens: dict[str, dict[str, Any]] | None = None,
    folds: int = FOLDS,
) -> dict[str, Any]:
    """Held-out precision and recall at the cut, per label and topic; the Haiku screen against the same labels; and
    the final weights fitted on every read meeting, with the cut taken from the held-out scores.

    The read is per meeting, so a topic counts as read when its meeting is read. A labelled (meeting, topic) that is
    not a candidate (no link, no phrase in the transcript) counts as a miss."""
    lab = labels["pairs"]
    meetings = sorted(labels["meetings"])
    signals = build_pairs(texts, meetings, labels["linked"], phrases, agenda)
    cand = set(signals)
    pairs = [
        {
            "video_id": v,
            "topic": t,
            "signals": signals[(v, t)],
            "label": (v, t) in lab["either"],
        }
        for v, t in sorted(cand)
    ]
    m_label = {
        k: {v: any((v, t) in lab[k] for t in TOPICS) for v in meetings}
        for k in LABEL_KINDS
    }
    meeting_read, oof, cuts = cross_validate(pairs, m_label["either"], folds)
    eval_pairs = sorted(cand | lab["either"] | lab["either_any"])
    pair_read = {p: meeting_read.get(p[0], False) for p in eval_pairs}
    m_pred = [meeting_read.get(v, False) for v in meetings]
    report: dict[str, Any] = {
        "scorer_version": SCORER_VERSION,
        "meetings": len(meetings),
        "with_text": sum(1 for v in meetings if v in texts),
        # a read meeting with no candidate topic gets no score and counts as skipped (and as a miss if it had a hit)
        "without_candidates": sum(
            1 for v in meetings if not any(p[0] == v for p in cand)
        ),
        "transcript_sources": dict(
            sorted(_count(texts[v][0] for v in meetings if v in texts).items())
        ),
        "candidate_pairs": len(cand),
        "labelled_pairs_not_candidates": len(
            (lab["either"] | lab["either_any"]) - cand
        ),
        "agenda_hits": sum(1 for p in cand if signals[p]["agenda_hit"]),
        "label_counts": {k: sum(m_label[k].values()) for k in LABEL_KINDS},
        "meeting": {
            k: precision_recall(m_pred, [m_label[k][v] for v in meetings])
            for k in LABEL_KINDS
        },
        "per_topic": _pair_table(eval_pairs, pair_read, lab),
        "fold_cuts": cuts,
    }
    # The issue's 158/113 split: the read outcome as it counted it (a public side or any topic vote row).
    good = [v for v in meetings if m_label["either_any"][v]]
    empty = [v for v in meetings if not m_label["either_any"][v]]
    report["empty_reads"], report["good_reads"] = len(empty), len(good)
    report["empty_reads_skipped"] = sum(
        1 for v in empty if not meeting_read.get(v, False)
    )
    report["good_reads_kept"] = sum(1 for v in good if meeting_read.get(v, False))
    rates: dict[str, Any] = {}
    for t in TOPICS:
        sel = [p for p in eval_pairs if p[1] == t]
        kept = [p for p in sel if pair_read[p]]
        hits = sum(1 for p in sel if p in lab["either"])
        rates[t] = {
            "read_pairs": len(sel),
            "side_meetings": sum(1 for p in sel if p in lab["side"]),
            "vote_meetings": sum(1 for p in sel if p in lab["vote"]),
            "either_meetings": hits,
            "base_rate": round(hits / len(sel), 3) if sel else None,
            "precision_at_cut": round(
                sum(1 for p in kept if p in lab["either"]) / len(kept), 3
            )
            if kept
            else None,
            "kept_share": round(len(kept) / len(sel), 3) if sel else None,
        }
    report["topic_rates"] = rates
    report["meeting_base_rate"] = round(
        sum(m_label["either"].values()) / len(meetings), 3
    )
    report["dont_pay"] = rare_side_topics(
        {t: r["side_meetings"] for t, r in rates.items()},
        {t: r["read_pairs"] for t, r in rates.items()},
    )
    if screens:
        report["haiku_screen"] = screen_report(
            screens, meetings, eval_pairs, lab, m_label, meeting_read
        )
    # The trade-off on the held-out scores: reads needed to keep each share of the meetings with a side or vote. The
    # cut here is picked on those same scores, so read it as the shape of the curve, not a held-out result.
    ids = sorted(oof)
    curve = []
    for target in (0.75, 0.8, 0.85, 0.9, 0.95, 1.0):
        c = choose_cut(
            [oof[v] for v in ids], [m_label["either"][v] for v in ids], target
        )
        rd = [oof.get(v, -math.inf) >= c for v in meetings]
        curve.append(
            {
                "target_recall": target,
                "reads": sum(rd),
                "either_kept": sum(
                    1
                    for v, r in zip(meetings, rd, strict=True)
                    if r and m_label["either"][v]
                ),
                "empty_skipped": sum(
                    1
                    for v, r in zip(meetings, rd, strict=True)
                    if not r and not m_label["either_any"][v]
                ),
            }
        )
    report["held_out_curve"] = curve
    final = fit(pairs)
    final["cut"] = round(
        choose_cut([oof[v] for v in ids], [m_label["either"][v] for v in ids]), 4
    )
    report["weights"] = final
    # The shipped cut on the held-out scores: the hit rates the forecast uses, for what is read and what is skipped.
    shipped = {v: oof.get(v, -math.inf) >= final["cut"] for v in meetings}
    report["meeting_at_shipped_cut"] = {
        k: precision_recall(
            [shipped[v] for v in meetings], [m_label[k][v] for v in meetings]
        )
        for k in LABEL_KINDS
    }
    report["per_topic_at_shipped_cut"] = _pair_table(
        eval_pairs, {p: shipped[p[0]] for p in eval_pairs}, lab
    )
    for t in (*TOPICS, "all"):
        e = (
            report["per_topic_at_shipped_cut"][t]["either"]
            if t != "all"
            else report["meeting_at_shipped_cut"]["either"]
        )
        skipped = e["n"] - e["predicted_read"]
        rate = {
            "read_hit_rate": e["precision"],
            "skip_hit_rate": round(e["fn"] / skipped, 3) if skipped else None,
        }
        if t == "all":
            report["meeting_rates_at_shipped_cut"] = rate
        else:
            rates[t].update(rate)
    return report


def _count(items: Iterable[str]) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for i in items:
        out[i] += 1
    return dict(out)


def screen_report(
    screens: dict[str, dict[str, Any]],
    meetings: Sequence[str],
    eval_pairs: Sequence[tuple[str, str]],
    lab: dict[str, set],
    m_label: dict[str, dict[str, bool]],
    meeting_read: dict[str, bool],
) -> dict[str, Any]:
    """The saved Haiku screen (paid already, read here for free) against the same labels, alone and after the scorer.

    Only meetings that were both screened and read have labels; a meeting the screen skipped was not read, so its
    skips cannot be checked here."""
    read_set = set(meetings)
    ids = [v for v in meetings if v in screens]
    s_read = {v: screens[v].get("decision") != "skip" for v in ids}
    s_topics = {
        (v, t["topic_id"])
        for v in ids
        for t in screens[v].get("topics") or []
        if isinstance(t, dict)
    }
    pairs = [p for p in eval_pairs if p[0] in screens]
    out: dict[str, Any] = {
        "rows_saved": len(screens),
        "screened_and_read": len(ids),
        "screen_skipped_not_read": sum(
            1
            for v, r in screens.items()
            if v not in read_set and r.get("decision") == "skip"
        ),
        "screen_read_not_read_yet": sum(
            1
            for v, r in screens.items()
            if v not in read_set and r.get("decision") != "skip"
        ),
        "screen_skipped_but_read": sum(1 for v in ids if not s_read[v]),
    }
    out["meeting"] = {
        k: precision_recall([s_read[v] for v in ids], [m_label[k][v] for v in ids])
        for k in LABEL_KINDS
    }
    out["per_topic"] = _pair_table(pairs, {p: p in s_topics for p in pairs}, lab)
    # #3212: v2 says which it found. Its public_side yes is scored against the side label, its vote yes against the
    # vote label, and its read decision against either. Only v2 rows count: a v1 row's "vote" kind meant a vote was
    # the reason it looked substantive, not v2's question, so v1 gets no meeting_by_kind.
    v2 = [v for v in ids if screens[v].get("prompt_version") == "topic-screen-v2"]
    if v2:
        kinds = {v: {t.get("kind") for t in screens[v].get("topics") or [] if isinstance(t, dict)} for v in v2}
        out["meeting_by_kind"] = {
            "side": precision_recall([("public_side" in kinds[v]) for v in v2], [m_label["side"][v] for v in v2]),
            "vote": precision_recall([("vote" in kinds[v]) for v in v2], [m_label["vote"][v] for v in v2]),
            "either": precision_recall([s_read[v] for v in v2], [m_label["either"][v] for v in v2]),
        }
    both = [s_read[v] and meeting_read.get(v, False) for v in ids]
    out["scorer_then_screen"] = {
        k: precision_recall(both, [m_label[k][v] for v in ids]) for k in LABEL_KINDS
    }
    out["scorer_alone_same_meetings"] = {
        k: precision_recall(
            [meeting_read.get(v, False) for v in ids], [m_label[k][v] for v in ids]
        )
        for k in LABEL_KINDS
    }
    return out


def forecast(rows: Sequence[dict[str, Any]], rep: dict[str, Any]) -> dict[str, Any]:
    """Per topic and year: candidates, predicted reads, expected hits and dollars per meeting with something to report.

    A meeting is read when its rows say ``read``, and a topic is read when its meeting is. Expected hits are the reads
    times the hit rate the read meetings had at the shipped cut on their held-out scores (per topic; for all topics,
    per meeting), and ``expected_hits_skipped`` is the same for what the cut skips. ``usd_per_hit_read_all`` is the
    figure if every candidate were read, at the read meetings' base rate. A hit rate is a share of meetings, not a
    trend."""
    rates = rep["topic_rates"]
    m_rate = rep["meeting_rates_at_shipped_cut"]
    read_m = {r["video_id"] for r in rows if r["predicted"] == "read"}
    table: list[dict[str, Any]] = []
    years = sorted({r["year"] for r in rows})
    for t in (*TOPICS, "all"):
        for y in (*years, "all"):
            sel = [
                r
                for r in rows
                if t in ("all", r["topic_slug"]) and y in ("all", r["year"])
            ]
            if not sel:
                continue
            if t == "all":
                n = len({r["video_id"] for r in sel})
                k = len({r["video_id"] for r in sel if r["video_id"] in read_m})
                rr, sr, base = (
                    m_rate["read_hit_rate"],
                    m_rate["skip_hit_rate"],
                    rep["meeting_base_rate"],
                )
            else:
                n = len(sel)
                k = sum(1 for r in sel if r["video_id"] in read_m)
                rr, sr, base = (
                    rates[t]["read_hit_rate"],
                    rates[t]["skip_hit_rate"],
                    rates[t]["base_rate"],
                )
            hits = k * (rr or 0.0)
            table.append(
                {
                    "topic": t,
                    "year": str(y),
                    "candidates": n,
                    "predicted_reads": k,
                    "expected_hits": round(hits, 1),
                    "expected_hit_rate": rr if k else None,
                    "expected_hits_skipped": round((n - k) * (sr or 0.0), 1),
                    "read_usd": round(k * READ_USD, 2),
                    "usd_per_hit": cost_per_hit(k, hits),
                    "usd_per_hit_read_all": cost_per_hit(n, n * (base or 0.0)),
                    "dont_pay": t in rep["dont_pay"],
                }
            )
    return {"rows": table}


# --- CLI ----------------------------------------------------------------------------------------------------------


def _fmt(v: Any) -> str:
    return "—" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))


def print_calibration(rep: dict[str, Any]) -> None:
    logger.info(
        "Meetings {} (text for {}), candidate pairs {}",
        rep["meetings"],
        rep["with_text"],
        rep["candidate_pairs"],
    )
    for k, pr in rep["meeting"].items():
        logger.info(
            "meeting {:<10} P {} R {} read {}/{} (positives {})",
            k,
            _fmt(pr["precision"]),
            _fmt(pr["recall"]),
            pr["predicted_read"],
            pr["n"],
            pr["positives"],
        )
    logger.info(
        "Empty reads skipped {}/{}; good reads kept {}/{}",
        rep["empty_reads_skipped"],
        rep["empty_reads"],
        rep["good_reads_kept"],
        rep["good_reads"],
    )
    for k, pr in (rep.get("haiku_screen") or {}).get("meeting_by_kind", {}).items():
        logger.info(
            "screen {:<7} P {} R {} said yes {}/{} (positives {})",
            k,
            _fmt(pr["precision"]),
            _fmt(pr["recall"]),
            pr["predicted_read"],
            pr["n"],
            pr["positives"],
        )
    for t, by in rep["per_topic"].items():
        e = by["either"]
        logger.info(
            "{:<26} either P {} R {} ({} pos of {})",
            t,
            _fmt(e["precision"]),
            _fmt(e["recall"]),
            e["positives"],
            e["n"],
        )


def run_calibrate(ns: argparse.Namespace) -> int:
    labels = load_labels(ns.database_url)
    phrases = load_phrases(ns.database_url)
    texts = load_texts(sorted(labels["meetings"]), ns.database_url)
    agenda = load_agenda_hits(labels["meetings"], phrases, ns.database_url)
    screens = load_screen_rows(Path(ns.screen_dir), ns.screen_version) if ns.screen_dir else None
    rep = calibrate(texts, labels, phrases, agenda, screens, ns.folds)
    out = Path(ns.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "calibration.json").write_text(json.dumps(rep, indent=1))
    (out / "weights.json").write_text(json.dumps(rep["weights"], indent=1))
    print_calibration(rep)
    logger.success("Calibration written to {}", out / "calibration.json")
    return 0


def _years(text: str) -> tuple[int, int]:
    a, _, b = text.partition("-")
    return int(a), int(b or a)


def run_score(ns: argparse.Namespace) -> int:
    weights = json.loads(Path(ns.weights).read_text()) if ns.weights else WEIGHTS
    cands = load_candidates(ns.state, _years(ns.years), ns.database_url)
    phrases = load_phrases(ns.database_url)
    texts = load_texts(sorted(cands["meetings"]), ns.database_url)
    agenda = load_agenda_hits(cands["meetings"], phrases, ns.database_url)
    rows = score_pairs(texts, cands["pairs"], phrases, agenda, weights)
    for r in rows:
        r["year"] = str(cands["pairs"][(r["video_id"], r["topic_slug"])])
    rows.sort(key=lambda r: -r["score"])
    out = Path(ns.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    no_text = len(cands["meetings"]) - len({r["video_id"] for r in rows})
    logger.info(
        "{} meetings, {} (meeting, topic) rows; {} meetings without transcript text",
        len(cands["meetings"]),
        len(rows),
        no_text,
    )
    if ns.calibration:
        rep = json.loads(Path(ns.calibration).read_text())
        fc = forecast(rows, rep)
        Path(str(out) + ".forecast.json").write_text(json.dumps(fc, indent=1))
        for r in fc["rows"]:
            if r["year"] == "all":
                logger.info(
                    "{:<26} reads {}/{} hits {} (skipped {}) rate {} ${}/hit (read all: ${}/hit)",
                    r["topic"],
                    r["predicted_reads"],
                    r["candidates"],
                    r["expected_hits"],
                    r["expected_hits_skipped"],
                    _fmt(r["expected_hit_rate"]),
                    _fmt(r["usd_per_hit"]),
                    _fmt(r["usd_per_hit_read_all"]),
                )
    logger.success("Scores written to {}", out)
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m llm.claude.side_vote_score",
        description="Free scorer: is a meeting likely to have a public side or a yes/no vote on a Tier 1 topic? "
        "No paid call.",
    )
    ap.add_argument("--database-url", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser(
        "calibrate", help="cross-validate on the read meetings and fit the weights"
    )
    c.add_argument("--out-dir", required=True)
    c.add_argument(
        "--screen-dir",
        default=None,
        help="data/cache/gemini_audio: the saved Haiku screen rows to score",
    )
    c.add_argument(
        "--screen-version",
        default=SCREEN_V1,
        help="which saved screen rows to score: topic-screen-v1 (default, already paid) or topic-screen-v2 (#3212)",
    )
    c.add_argument("--folds", type=int, default=FOLDS)
    s = sub.add_parser(
        "score",
        help="score unread meetings linked to a Tier 1 topic; JSON lines, highest first",
    )
    s.add_argument("--state", required=True)
    s.add_argument("--years", required=True, help="e.g. 2023-2025")
    s.add_argument("--out", required=True)
    s.add_argument(
        "--weights",
        default=None,
        help="weights.json from calibrate (default: the module's WEIGHTS)",
    )
    s.add_argument(
        "--calibration",
        default=None,
        help="calibration.json: add the per-topic, per-year forecast",
    )
    ns = ap.parse_args(argv)
    return {"calibrate": run_calibrate, "score": run_score}[ns.cmd](ns)


if __name__ == "__main__":
    raise SystemExit(main())
