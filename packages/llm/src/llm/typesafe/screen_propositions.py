"""Read meetings against the v4 propositions and store the readings (#1951, epic #1788).

Joins the v4 pieces: the proposition registry and question builder (:mod:`llm.typesafe.propositions`, #1790), the item
episode splitter with its privacy pre-screen (:mod:`llm.typesafe.episodes`, #1791) and the bronze writer
(:mod:`llm.typesafe.proposition_store`, #1794). Design: ``web_docs/docs/development/jev-topic-positions-design.md``.

Per topic
---------
1. **Meetings**: the same source v1 used (:mod:`llm.typesafe.topic_lean`): captioned meetings
   (``bronze_event_youtube_transcript.has_transcript``) whose ``video_id`` is in ``public.topic_transcript_link`` for
   the topic's ``topic_id``, newest first, ``--limit`` per topic.
2. **Transcript**: DB-first, as v1 reads it (``topic_lean._load_transcript``, then ``normalize_transcript_row``).
3. **Episodes**: ``episodes.split_episodes`` with ``sensitive=True``. The privacy pre-screen therefore runs before
   anything is sent: a chunk that describes an individual case is dropped from ``Episode.chunks``, and only
   ``chunks`` are ever put in a request. An episode whose chunks were all dropped sends nothing.
4. **Applicable episodes**: an episode is read for a topic when one of the topic's keywords (``civicsearch_topic``,
   as v1) is in the episode text. Its propositions are the topic's whole registry.
5. **Questions**: ``propositions.questions_for`` with ``public=False`` (officials, outcome and items; no public axes
   since #3043, as Jev can't tell who is speaking from captions) plus
   ``build_state`` per chunk. One request per chunk (an episode is at most 12 chunks of up to 100,000 characters);
   the answers of an episode's chunks are combined per axis.
6. **Skip**: a proposition already stored for (video, episode, proposition, its ``question_version``) in
   ``bronze.bronze_transcript_proposition_jev`` is left out, so a re-run does not pay twice. A missing table counts
   as nothing screened.

A passage is sent once for every requested topic whose keywords it hits (design 1.9): the total counts the merged
requests, the per-topic rows count each topic alone, so the rows can add up to more than the total.

Cheap first pass (design 1.9, #1982)
------------------------------------
By default each episode is first asked only the cheap pre-filter: ``items`` plus a reduced ``outcome`` per
proposition (``no_item`` / ``unclear`` / ``item_present``, ``questions_for(full=False)``). Only the propositions that
answer ``item_present`` or ``unclear`` (or got no answer) are then asked the full questions. Every prefilter answer is
stored in ``bronze.bronze_transcript_proposition_prefilter_jev``; a ``no_item`` there counts as screened, so a re-run
does not ask again. ``--no-prefilter`` asks the full questions straight away, as before.

The dry run reports the prefilter tokens, the full-question tokens for the same episodes (the ceiling), and the
expected total: prefilter plus the full questions for the share of readings that were not ``no_item`` in the
owner-approved pilot sample (:data:`PILOT_SAMPLE`: 3,624 of 4,403 readings were ``no_item``).

Usage (paid: only on the owner's yes for that run; read usage before and after, AGENTS.md)::

    python -m llm.typesafe.screen_propositions --topic guns,pickleball --dry-run
    python -m llm.typesafe.screen_propositions --source openpublica --state AL --topic all --dry-run  # #2933
    python -m llm.typesafe.screen_propositions --topic pickleball --limit 20 --max-usd 0.50
"""

from __future__ import annotations

import argparse
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from llm.typesafe import proposition_store as store
from llm.typesafe.client import JevClient, JevError, JevResponse
from llm.typesafe.episodes import Episode, load_decisions, split_episodes
from llm.typesafe.propositions import (
    PROPOSITIONS,
    Proposition,
    build_state,
    question_version,
    questions_for,
)
from llm.typesafe.screen_transcripts import CHARS_PER_TOKEN
from llm.typesafe.topic_lean import keyword_pattern
from llm.typesafe.transcript_source import DEFAULT_SOURCE, SOURCES
from llm.usage.calls import llm_call_context

STAGE = "jev_propositions"
# The owner-approved pilot sample (#1951, PR #1981; quoted in #1982): 18,074 readings over 1,337 meetings, of which
# 4,403 were outcome readings and 3,624 of those were ``no_item``. The share that was not ``no_item`` is the expected
# share of propositions the prefilter passes on to the full questions.
PILOT_SAMPLE = {"outcome_readings": 4403, "no_item": 3624, "source": "pilot sample, #1951 / PR #1981"}
PREFILTER_PASS_SHARE = (PILOT_SAMPLE["outcome_readings"] - PILOT_SAMPLE["no_item"]) / PILOT_SAMPLE["outcome_readings"]
PREFILTER_ASK_FULL = frozenset({"item_present", "unclear"})
NONE_LABELS = {
    "public_presence": "did_not_speak",
    "public_balance": None,
    "officials": None,
    "outcome": "no_item",
}
Key = tuple[
    str, int, str, str
]  # (video_id, episode_no, proposition_slug, question_version)

# Which topic videos are read (2026-12-05, after #1968 filled channel_id and the channels were reclassified):
# LocalView rows are government meetings unless their channel is junk; other rows need a channel classified as a
# government's and not junk. Everything else is reported by reason, never read (SKIPPED_SQL).
READ_RULE = (
    "((e.datasource = 'localview' AND c.is_junk IS NOT TRUE)"
    " OR (c.is_government IS TRUE AND c.is_junk IS NOT TRUE))"
)
MEETINGS_SQL = f"""
    SELECT video_id FROM (
        SELECT DISTINCT ON (t.video_id) t.video_id, e.published_at
        FROM bronze.bronze_event_youtube_transcript t
        JOIN bronze.bronze_event_youtube e ON e.video_id = t.video_id
        LEFT JOIN bronze.bronze_youtube_channel_classification c ON c.channel_id = e.channel_id
        WHERE t.has_transcript IS TRUE
          AND {READ_RULE}
          AND t.video_id IN (SELECT video_id FROM public.topic_transcript_link WHERE topic_id = %s)
        ORDER BY t.video_id, e.published_at DESC NULLS LAST
    ) v ORDER BY published_at DESC NULLS LAST, video_id LIMIT %s
"""
MEETINGS_BY_STATE_SQL = MEETINGS_SQL.replace(
    "AND t.video_id IN (SELECT", "AND e.state_code = ANY(%s)\n          AND t.video_id IN (SELECT"
)
SKIPPED_SQL = f"""
    SELECT
      count(DISTINCT l.video_id) FILTER (WHERE c.is_junk IS TRUE) AS junk,
      count(DISTINCT l.video_id) FILTER (WHERE c.is_junk IS NOT TRUE AND e.datasource IS DISTINCT FROM 'localview'
                                          AND e.channel_id IS NULL) AS no_channel,
      count(DISTINCT l.video_id) FILTER (WHERE c.is_junk IS NOT TRUE AND e.datasource IS DISTINCT FROM 'localview'
                                          AND e.channel_id IS NOT NULL AND c.is_government IS NULL) AS undecided,
      count(DISTINCT l.video_id) FILTER (WHERE c.is_junk IS NOT TRUE AND e.datasource IS DISTINCT FROM 'localview'
                                          AND c.is_government IS FALSE) AS not_government
    FROM public.topic_transcript_link l
    JOIN bronze.bronze_event_youtube e ON e.video_id = l.video_id
    LEFT JOIN bronze.bronze_youtube_channel_classification c ON c.channel_id = e.channel_id
    WHERE l.topic_id = %s AND NOT {READ_RULE}
"""
# Open Publica meetings (#2933): no channel to classify, so every linked meeting with a downloaded transcript is read.
# Keyed ``openpublica:<meeting_id>`` as in topic_transcript_link. ``%s`` order: topic_id, states-or-null, limit.
OPENPUBLICA_MEETINGS_SQL = """
    SELECT video_id FROM (
        SELECT ('openpublica:' || t.meeting_id) AS video_id, m.meeting_date
        FROM bronze.bronze_openpublica_transcript t
        JOIN public.meeting_openpublica m ON m.meeting_id = t.meeting_id
        WHERE t.status = 'ok' AND t.transcript_text IS NOT NULL
          AND ('openpublica:' || t.meeting_id) IN (SELECT video_id FROM public.topic_transcript_link WHERE topic_id = %s)
          AND (%s::text[] IS NULL OR m.state_code = ANY(%s::text[]))
    ) v ORDER BY meeting_date DESC NULLS LAST, video_id LIMIT %s
"""
KEYWORDS_SQL = "SELECT keyword_stats FROM public.civicsearch_topic WHERE topic_id = %s"
SCREENED_SQL = f"""
    SELECT DISTINCT video_id, episode_no, proposition_slug, question_version
    FROM {store.TABLE} WHERE video_id = ANY(%s)
"""
# #1982: a proposition the prefilter answered no_item is screened too; item_present / unclear still need a reading.
PREFILTER_SCREENED_SQL = f"""
    SELECT DISTINCT video_id, episode_no, proposition_slug, question_version
    FROM {store.PREFILTER_TABLE} WHERE video_id = ANY(%s) AND label = 'no_item'
"""


@dataclass(frozen=True)
class Request:
    """One Jev call: one chunk of one episode, with the questions of every proposition that applies."""

    video_id: str
    episode: Episode
    chunk_no: int
    props: tuple[Proposition, ...]
    state: str
    questions: dict[str, dict[str, Any]]
    key_to_slug: dict[str, str]
    prefilter: bool = False  # #1982: the cheap first pass (items + reduced outcome), not the full questions

    @property
    def est_tokens(self) -> int:
        return (len(self.state) + len(json.dumps(self.questions))) // CHARS_PER_TOKEN


@dataclass
class TopicStats:
    slug: str
    meetings: int = 0
    episodes: int = 0
    requests: int = 0
    tokens: int = 0
    skipped: dict[str, int] = field(default_factory=dict)

    def usd(self, rate: float | None) -> float | None:
        return None if rate is None else self.tokens * rate / 1_000_000


@dataclass
class Plan:
    """What a run would send: the merged requests, and each topic's own counts."""

    requests: list[Request] = field(default_factory=list)
    topics: dict[str, TopicStats] = field(default_factory=dict)
    meetings: int = 0
    empty_meetings: int = 0
    prefilter: bool = True  # #1982: ``requests`` are the cheap first pass; the full questions follow per answer
    full_tokens: int = 0  # with ``prefilter``: the full questions' tokens for the same episodes (the ceiling)

    @property
    def episodes(self) -> int:
        return len({(r.video_id, r.episode.episode_no) for r in self.requests})

    @property
    def tokens(self) -> int:
        """The tokens of ``requests``: the prefilter pass when ``prefilter``, else the full questions."""
        return sum(r.est_tokens for r in self.requests)

    @property
    def ceiling_tokens(self) -> int:
        """Every request that could be sent: the prefilter plus the full questions for every proposition."""
        return self.tokens + self.full_tokens if self.prefilter else self.tokens

    @property
    def expected_tokens(self) -> int:
        """The prefilter plus the full questions for the pilot's share of propositions that weren't ``no_item``."""
        if not self.prefilter:
            return self.tokens
        return self.tokens + round(self.full_tokens * PREFILTER_PASS_SHARE)


# --- pure planning ---------------------------------------------------------------------------------------------------


def episode_requests(
    video_id: str, ep: Episode, props: Sequence[Proposition], *, prefilter: bool = False
) -> list[Request]:
    """The requests for one episode and the propositions still to read. Only ``ep.chunks`` (after the privacy
    pre-screen) are used; no chunks, no request. ``prefilter`` asks the cheap first pass (design 1.9, #1982)."""
    if not props or not ep.chunks:
        return []
    # No public questions (#3043): Jev can't tell who is speaking from captions. Balance is moot without them.
    questions, key_to_slug = questions_for(props, balance=False, full=not prefilter, public=False)
    return [
        Request(
            video_id,
            ep,
            n,
            tuple(props),
            build_state(chunk, props),
            questions,
            key_to_slug,
            prefilter,
        )
        for n, chunk in enumerate(ep.chunks)
    ]


def plan_meeting(
    video_id: str,
    episodes: Sequence[Episode],
    topic_props: Mapping[str, Sequence[Proposition]],
    patterns: Mapping[str, re.Pattern[str] | None],
    screened: set[Key],
    plan: Plan,
) -> None:
    """Add one split meeting to ``plan``: per topic alone (the table rows), and merged (what is sent)."""
    seen_topics: set[str] = set()
    for ep in episodes:
        merged: list[Proposition] = []
        for slug, props in topic_props.items():
            pat = patterns.get(slug)
            if pat is None or not pat.search(ep.text):
                continue
            todo = [
                p
                for p in props
                if (video_id, ep.episode_no, p.slug, question_version(p))
                not in screened
            ]
            reqs = episode_requests(video_id, ep, todo)
            if not reqs:
                continue
            stats = plan.topics[slug]
            stats.episodes += 1
            full = sum(r.est_tokens for r in reqs)
            if plan.prefilter:  # the topic's expected cost: its prefilter, then the pilot share of full questions
                pre = episode_requests(video_id, ep, todo, prefilter=True)
                stats.requests += len(pre)
                stats.tokens += sum(r.est_tokens for r in pre) + round(full * PREFILTER_PASS_SHARE)
            else:
                stats.requests += len(reqs)
                stats.tokens += full
            seen_topics.add(slug)
            merged.extend(todo)
        if plan.prefilter:
            plan.requests.extend(episode_requests(video_id, ep, merged, prefilter=True))
            plan.full_tokens += sum(r.est_tokens for r in episode_requests(video_id, ep, merged))
        else:
            plan.requests.extend(episode_requests(video_id, ep, merged))
    for slug in seen_topics:
        plan.topics[slug].meetings += 1


def combine_answers(
    responses: Sequence[JevResponse], key_to_slug: Mapping[str, str]
) -> dict[str, dict[str, tuple[str, dict[str, float]]]]:
    """``{proposition_slug: {axis: (label, probabilities)}}`` over an episode's chunk responses. Per axis the
    probabilities are averaged over the chunks that did not say "no signal" (``did_not_speak`` / ``no_item`` at
    0.5 or more); if every chunk said so, over all of them. The label is the most probable one."""
    out: dict[str, dict[str, tuple[str, dict[str, float]]]] = {}
    keys = {k for r in responses for k in r.answers if "." in k}
    for key in sorted(keys):
        number, axis = key.split(".", 1)
        slug = key_to_slug.get(number)
        if slug is None or axis not in store.AXES:
            continue
        dists = [
            r.answers[key].probabilities
            for r in responses
            if key in r.answers and r.answers[key].probabilities
        ]
        if not dists:
            continue
        none = NONE_LABELS.get(axis)
        signal = [d for d in dists if none is None or d.get(none, 0.0) < 0.5] or dists
        labels = {label for d in signal for label in d}
        mean = {
            label: round(sum(d.get(label, 0.0) for d in signal) / len(signal), 4)
            for label in labels
        }
        out.setdefault(slug, {})[axis] = (max(mean, key=mean.get), mean)
    return out


def rows_for_episode(
    requests: Sequence[Request], responses: Sequence[JevResponse], *, model: str
) -> list[dict[str, Any]]:
    """The bronze rows for one episode's requests (all with the same episode) and their responses."""
    first = requests[0]
    ep = first.episode
    by_slug = {p.slug: p for p in first.props}
    rows: list[dict[str, Any]] = []
    for slug, answers in combine_answers(responses, first.key_to_slug).items():
        prop = by_slug[slug]
        rows.extend(
            store.reading_rows(
                video_id=first.video_id,
                episode_no=ep.episode_no,
                proposition_slug=slug,
                question_version=question_version(prop),
                topic_id=prop.topic_id,
                answers=answers,
                coverage_ok=ep.coverage_ok,
                model=model,
                decision_id=ep.decision_id,
                turns_separable=ep.turns_separable,
            )
        )
    return rows


def prefilter_rows(
    requests: Sequence[Request], responses: Sequence[JevResponse], *, model: str
) -> tuple[list[dict[str, Any]], list[Proposition]]:
    """``(prefilter rows to store, propositions to ask the full questions)`` for one episode's prefilter pass. A
    proposition goes on unless its combined outcome is ``no_item``; one with no answer goes on too, so a missing
    answer never drops a reading."""
    first = requests[0]
    answers = combine_answers(responses, first.key_to_slug)
    rows: list[dict[str, Any]] = []
    ask: list[Proposition] = []
    for prop in first.props:
        got = answers.get(prop.slug, {}).get("outcome")
        if got is not None and got[0] in store.PREFILTER_LABELS:
            rows.append(
                store.prefilter_row(
                    video_id=first.video_id,
                    episode_no=first.episode.episode_no,
                    proposition_slug=prop.slug,
                    question_version=question_version(prop),
                    topic_id=prop.topic_id,
                    label=got[0],
                    probabilities=got[1],
                    model=model,
                )
            )
        if got is None or got[0] in PREFILTER_ASK_FULL or got[0] not in store.PREFILTER_LABELS:
            ask.append(prop)
    return rows, ask


def resolve_topics(arg: str) -> dict[str, tuple[Proposition, ...]]:
    slugs = list(PROPOSITIONS) if arg.strip() == "all" else [s.strip() for s in arg.split(",") if s.strip()]
    unknown = [s for s in slugs if s not in PROPOSITIONS]
    if unknown or not slugs:
        raise SystemExit(
            f"Unknown topic(s): {', '.join(unknown) or arg!r}. See llm.typesafe.propositions.PROPOSITIONS"
        )
    return {s: PROPOSITIONS[s] for s in slugs}


def jev_rate() -> float | None:
    """Jev's listed input price per 1M tokens (``prices.yaml``, the source v1 uses), or ``None`` when unpriced."""
    from llm.usage.prices import load_prices, model_price

    rate = model_price("jev-", "interactive", load_prices())
    return float(rate["input_usd_per_1m"]) if rate else None


def jev_usage() -> dict[str, float | int | None]:
    """Jev calls, input tokens and cost so far in the usage logs (``llm.usage``), for before/after."""
    from llm.usage.calls import usage_log_dir
    from llm.usage.load_bronze import read_rows
    from llm.usage.prices import call_cost_usd, load_prices

    prices = load_prices()
    calls = tokens = 0
    cost: float | None = 0.0
    for row in read_rows(usage_log_dir(), "llm_calls"):
        if not str(row.get("model") or "").startswith("jev-"):
            continue
        calls += 1
        tokens += row.get("input_token_count") or 0
        c = call_cost_usd(row, prices) if row.get("is_ok") else 0.0
        cost = None if (c is None or cost is None) else cost + c
    return {"calls": calls, "input_tokens": tokens, "cost_usd": cost}


# --- database --------------------------------------------------------------------------------------------------------


def _keywords(conn: Any, topic_id: int) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('public.civicsearch_topic') IS NOT NULL")
        if not cur.fetchone()[0]:
            conn.rollback()
            return []
        cur.execute(KEYWORDS_SQL, [topic_id])
        row = cur.fetchone()
    conn.rollback()
    stats = row[0] if row else None
    if isinstance(stats, str):
        stats = json.loads(stats)
    return [str(k) for k in (stats or [])]


def _meetings(
    conn: Any, topic_id: int, limit: int, source: str = "youtube", states: Sequence[str] = ()
) -> list[str]:
    from llm.typesafe.transcript_source import check_source, state_list

    wanted = state_list(states) or None
    with conn.cursor() as cur:
        if check_source(source) == "openpublica":
            cur.execute(OPENPUBLICA_MEETINGS_SQL, [topic_id, wanted, wanted, limit])
        elif wanted:
            # --state on YouTube meetings (#2933): wrap the same selection, keep only the chosen states.
            cur.execute(MEETINGS_BY_STATE_SQL, [wanted, topic_id, limit])
        else:
            cur.execute(MEETINGS_SQL, [topic_id, limit])
        ids = [r[0] for r in cur.fetchall()]
    conn.rollback()
    return ids


SKIP_REASONS = ("junk", "no_channel", "undecided", "not_government")


def _skipped(conn: Any, topic_id: int, source: str = "youtube") -> dict[str, int]:
    """Topic videos left out, by reason: junk channel, no channel on record, channel undecided, channel not a
    government's. Undecided is not counted as "not government". Open Publica has no channels: nothing is left out."""
    if source == "openpublica":
        return {k: 0 for k in SKIP_REASONS}
    with conn.cursor() as cur:
        cur.execute(SKIPPED_SQL, [topic_id])
        row = cur.fetchone()
    conn.rollback()
    row = row or (0,) * len(SKIP_REASONS)
    return {k: int(v or 0) for k, v in zip(SKIP_REASONS, row, strict=False)}


def already_screened(conn: Any, video_ids: Sequence[str]) -> set[Key]:
    """Readings already stored. A table that does not exist yet means nothing is screened (never created here)."""
    if not video_ids:
        return set()
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [store.TABLE])
        if not cur.fetchone()[0]:
            conn.rollback()
            return set()
        cur.execute(SCREENED_SQL, [list(video_ids)])
        out = {(r[0], int(r[1]), r[2], r[3]) for r in cur.fetchall()}
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [store.PREFILTER_TABLE])
        if cur.fetchone()[0]:
            cur.execute(PREFILTER_SCREENED_SQL, [list(video_ids)])
            out |= {(r[0], int(r[1]), r[2], r[3]) for r in cur.fetchall()}
    conn.rollback()
    return out


def load_meeting(conn: Any, video_id: str) -> tuple[list[Any], float | None] | None:
    """DB-first transcript segments (as v1 reads them) and the video length; ``None`` without a transcript."""
    from llm.gemini.transcript_db import normalize_transcript_row
    from llm.typesafe.episodes import _video_seconds
    from llm.typesafe.topic_lean import _load_transcript
    from llm.typesafe.transcript_source import is_openpublica_key, openpublica_seconds, row_segment_texts

    row = _load_transcript(conn, video_id)
    conn.rollback()
    if is_openpublica_key(video_id):  # #2933: one text per meeting, cut at sentence ends; length from the mart
        segments = row_segment_texts(row) if row else None
        return (segments, openpublica_seconds(conn, video_id)) if segments else None
    yt = normalize_transcript_row(row) if row else None
    if not yt or not yt.get("segments"):
        return None
    return yt["segments"], _video_seconds(conn, video_id)


def build_plan(
    conn: Any,
    topics: Mapping[str, Sequence[Proposition]],
    *,
    limit: int,
    loader: Callable[[Any, str], tuple[list[Any], float | None] | None] = load_meeting,
    decisions_loader: Callable[[Any, str], list[Any]] = load_decisions,
    source: str = "youtube",
    states: Sequence[str] = (),
    prefilter: bool = True,
) -> Plan:
    """Select meetings, read and split them, and list every request still to send. Read-only. ``prefilter`` plans
    the cheap first pass (#1982); the full questions then follow per answer."""
    plan = Plan(topics={s: TopicStats(s) for s in topics}, prefilter=prefilter)
    patterns: dict[str, re.Pattern[str] | None] = {}
    video_topics: dict[str, list[str]] = {}
    for slug, props in topics.items():
        patterns[slug] = keyword_pattern(_keywords(conn, props[0].topic_id))
        plan.topics[slug].skipped = _skipped(conn, props[0].topic_id, source)
        for vid in _meetings(conn, props[0].topic_id, limit, source, states):
            video_topics.setdefault(vid, []).append(slug)
        logger.info(
            "{}: {} keyword(s), {} propositions", slug, bool(patterns[slug]), len(props)
        )
    screened = already_screened(conn, list(video_topics))
    for vid, slugs in video_topics.items():
        loaded = loader(conn, vid)
        if loaded is None:
            plan.empty_meetings += 1
            continue
        segments, seconds = loaded
        episodes = split_episodes(
            vid,
            segments,
            video_seconds=seconds,
            decisions=decisions_loader(conn, vid),
            sensitive=True,
        )
        plan.meetings += 1
        plan_meeting(
            vid, episodes, {s: topics[s] for s in slugs}, patterns, screened, plan
        )
    return plan


# --- reporting -------------------------------------------------------------------------------------------------------


def format_plan(plan: Plan, rate: float | None) -> str:
    def usd(tokens: int) -> str:
        return (
            "no price on file" if rate is None else f"${tokens * rate / 1_000_000:,.4f}"
        )

    lines = [
        (
            f"{'topic':<28}{'meetings':>9}{'episodes':>10}{'requests':>10}{'est tokens':>14}  est USD"
            "   skipped: junk / no channel / undecided / not government"
        )
    ]
    for s in plan.topics.values():
        lines.append(
            f"{s.slug:<28}{s.meetings:>9,}{s.episodes:>10,}{s.requests:>10,}{s.tokens:>14,}  {usd(s.tokens)}"
            "   " + " / ".join(f"{s.skipped.get(k, 0):,}" for k in SKIP_REASONS)
        )
    lines.append(
        f"{'TOTAL (passages merged)':<28}{plan.meetings:>9,}{plan.episodes:>10,}{len(plan.requests):>10,}"
        f"{plan.expected_tokens:>14,}  {usd(plan.expected_tokens)}"
    )
    if plan.prefilter:
        saving = plan.full_tokens - plan.expected_tokens
        passed = PILOT_SAMPLE["outcome_readings"] - PILOT_SAMPLE["no_item"]
        lines += [
            (
                f"Cheap first pass (#1982): prefilter {plan.tokens:,} tokens ({usd(plan.tokens)}), then the full "
                f"questions for {PREFILTER_PASS_SHARE:.1%} of propositions (the pilot's share that wasn't no_item, "
                f"{passed:,} of {PILOT_SAMPLE['outcome_readings']:,})."
            ),
            (
                f"Without the prefilter: {plan.full_tokens:,} tokens ({usd(plan.full_tokens)}). Expected saving: "
                f"{saving:,} tokens ({usd(max(saving, 0))}). Ceiling if every proposition passes: "
                f"{plan.ceiling_tokens:,} tokens ({usd(plan.ceiling_tokens)})."
            ),
        ]
    return "\n".join(lines)


# --- paid run --------------------------------------------------------------------------------------------------------


def send_plan(
    conn: Any,
    client: Any,
    plan: Plan,
    *,
    max_usd: float,
    rate: float,
    upsert: Callable[..., int] = store.upsert_readings,
    upsert_prefilter: Callable[..., int] = store.upsert_prefilter,
) -> dict[str, Any]:
    """Send ``plan`` one episode at a time and store each episode's rows. Stops at the first 402 or 429 (and at
    any other 401/403), or when the real input tokens reach ``max_usd``; what is stored stays stored.

    A prefilter episode (#1982) is sent in two steps: the cheap pass first, whose answers are stored, then the full
    questions for only the propositions that weren't ``no_item``. ``prefilter_skipped`` counts the propositions the
    full questions were not asked for."""
    summary: dict[str, Any] = {
        "episodes": 0,
        "rows": 0,
        "input_tokens": 0,
        "prefilter_rows": 0,
        "prefilter_skipped": 0,
        "stopped": None,
    }

    def over_budget() -> bool:
        if summary["input_tokens"] * rate / 1_000_000 >= max_usd:
            summary["stopped"] = "reached --max-usd"
            logger.warning("Stopping: the input tokens sent have reached --max-usd ${:,.2f}", max_usd)
            return True
        return False

    def send(vid: str, reqs: Sequence[Request]) -> list[JevResponse] | None:
        """The responses, or None after an error (``summary['stopped']`` is set when the run must stop)."""
        responses: list[JevResponse] = []
        try:
            with llm_call_context(stage=STAGE, video_id=vid):
                for r in reqs:
                    responses.append(client.system_one(state=r.state, questions=r.questions))
        except JevError as exc:
            if exc.status_code in (401, 402, 403, 429):
                summary["stopped"] = f"Jev returned {exc.status_code}: {exc}"
                logger.error(
                    "Stopping at the first {}: {}. Stored readings are kept; re-run later.",
                    exc.status_code,
                    exc,
                )
            else:
                logger.warning("{}: {}", vid, exc)
            return None
        finally:
            summary["input_tokens"] += sum(r.input_tokens or 0 for r in responses)
        return responses

    by_episode: dict[tuple[str, int], list[Request]] = {}
    for r in plan.requests:
        by_episode.setdefault((r.video_id, r.episode.episode_no), []).append(r)
    for (vid, _no), reqs in by_episode.items():
        if over_budget():
            break
        if reqs[0].prefilter:
            pre = send(vid, reqs)
            if pre is None:
                if summary["stopped"]:
                    break
                continue
            rows, ask = prefilter_rows(reqs, pre, model=pre[-1].model or client.model)
            summary["prefilter_rows"] += upsert_prefilter(conn, rows)
            summary["prefilter_skipped"] += len(reqs[0].props) - len(ask)
            reqs = episode_requests(vid, reqs[0].episode, ask)
            if not reqs:
                summary["episodes"] += 1
                continue
            if over_budget():
                break
        responses = send(vid, reqs)
        if responses is None:
            if summary["stopped"]:
                break
            continue
        rows = rows_for_episode(reqs, responses, model=responses[-1].model or client.model)
        summary["rows"] += upsert(conn, rows)
        summary["episodes"] += 1
    return summary


# --- CLI -------------------------------------------------------------------------------------------------------------


def request_previews(plan: Plan, n: int) -> list[dict[str, Any]]:
    """The first ``n`` requests exactly as a paid run would send them (--show): the passage after the privacy
    pre-screen, the propositions asked, and the questions. For checking a dry run by eye; nothing is sent."""
    out: list[dict[str, Any]] = []
    for r in plan.requests[: max(n, 0)]:
        out.append(
            {
                "video_id": r.video_id,
                "episode_no": r.episode.episode_no,
                "chunk_no": r.chunk_no,
                "item_name": r.episode.item_name,
                "start_s": r.episode.start_s,
                "propositions": [x.slug for x in r.props],
                "prefilter": r.prefilter,
                "passage_sent": r.state,
                "questions": r.questions,
                "est_tokens": r.est_tokens,
            }
        )
    return out


def run(args: argparse.Namespace) -> int:
    import psycopg2

    from llm.typesafe.screen_transcripts import _database_url

    topics = resolve_topics(args.topic)
    rate = jev_rate()
    if not args.dry_run:
        if not args.max_usd or args.max_usd <= 0:
            raise SystemExit("A paid run needs --max-usd (or use --dry-run).")
        if rate is None:
            raise SystemExit(
                "No sourced Jev price in prices.yaml; cannot bound the cost."
            )
    conn = psycopg2.connect(_database_url(args.database_url))
    try:
        if args.dry_run:
            conn.set_session(
                readonly=True, autocommit=False
            )  # a dry run writes nothing, no DDL
        source = getattr(args, "source", "youtube")
        states = [x for part in (getattr(args, "state", None) or []) for x in part.split(",")]
        logger.info("Reading {} transcripts{}", source, f" for {','.join(states)}" if states else "")
        prefilter = not getattr(args, "no_prefilter", False)
        plan = build_plan(conn, topics, limit=args.limit, source=source, states=states, prefilter=prefilter)
        print(format_plan(plan, rate))
        if args.show:
            previews = request_previews(plan, args.show)
            if args.show_file:
                with open(args.show_file, "w", encoding="utf-8") as fh:
                    json.dump(previews, fh, indent=2, ensure_ascii=False)
                logger.info("Wrote {} request preview(s) to {}", len(previews), args.show_file)
            else:
                for pv in previews:
                    print(f"\n--- {pv['video_id']} item {pv['episode_no']} ({pv['item_name'] or 'no item name'}), "
                          f"chunk {pv['chunk_no']}, ~{pv['est_tokens']:,} tokens")
                    print("Propositions:", ", ".join(pv["propositions"]))
                    print("Passage sent:\n" + pv["passage_sent"])
                    print("Questions:\n" + json.dumps(pv["questions"], indent=2, ensure_ascii=False))
        estimate = plan.expected_tokens * (rate or 0.0) / 1_000_000
        if args.dry_run:
            logger.success(
                "Dry run: {:,} {}requests, ~{:,} expected input tokens, about {} at Jev's listed price. "
                "Nothing sent, nothing written.",
                len(plan.requests),
                "prefilter " if plan.prefilter else "",
                plan.expected_tokens,
                "no price" if rate is None else f"${estimate:,.4f}",
            )
            return 0
        if estimate > args.max_usd:
            logger.error(
                "Refusing: the estimate ${:,.4f} is over --max-usd ${:,.2f}",
                estimate,
                args.max_usd,
            )
            return 2
        if not plan.requests:
            logger.success(
                "Nothing to read: every applicable episode is already screened."
            )
            return 0
        store.create_table(conn)
        if plan.prefilter:
            store.create_prefilter_table(conn)
        before = jev_usage()
        logger.info("Jev usage before: {}", before)
        with JevClient(model=args.model or None) as client:
            summary = send_plan(conn, client, plan, max_usd=args.max_usd, rate=rate)
        after = jev_usage()
        logger.info("Jev usage after: {}", after)
        logger.success(
            "Screened {episodes:,} episodes, wrote {rows:,} rows; {input_tokens:,} input tokens; the prefilter "
            "skipped the full questions for {prefilter_skipped:,} proposition(s) ({prefilter_rows:,} prefilter rows)",
            **summary,
        )
        return 3 if summary["stopped"] and "Jev returned" in summary["stopped"] else 0
    finally:
        conn.close()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Read meetings against the v4 propositions (Jev). Paid unless --dry-run."
    )
    p.add_argument(
        "--topic", required=True, help="proposition topic slug(s), comma-separated, or all"
    )
    p.add_argument("--limit", type=int, default=100000, help="meetings per topic")
    p.add_argument(
        "--source",
        choices=SOURCES,
        default=DEFAULT_SOURCE,
        help="Where transcripts come from: youtube (the default) or openpublica (keyed openpublica:<meeting_id>) (#2933)",
    )
    p.add_argument(
        "--state", action="append", default=None, help="State code(s), repeatable or comma-separated (#2933)"
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="count and estimate; send and write nothing",
    )
    p.add_argument(
        "--max-usd",
        type=float,
        default=None,
        help="required for a paid run; refused if the estimate is over",
    )
    p.add_argument(
        "--show", type=int, default=0, help="print the first N requests in full (passage after the privacy step, questions)"
    )
    p.add_argument("--show-file", default="", help="write the --show previews to this JSON file instead of printing")
    p.add_argument("--model", default="", help="Jev model (default: client default)")
    p.add_argument(
        "--no-prefilter",
        action="store_true",
        help="ask the full questions straight away, without the cheap first pass (design 1.9, #1982)",
    )
    p.add_argument(
        "--database-url", default="", help="default: the analysis pipeline's resolution"
    )
    return p


def main(argv: Sequence[str] | None = None) -> int:
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
