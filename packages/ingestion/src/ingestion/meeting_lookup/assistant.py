"""The meeting lookup as a chat workflow (#3422): the functions the local admin MCP server exposes.

1. ``next_units``: several (state, topic) units, each with one Google AI Mode link listing the topic's questions
   Q1..Qn (open them in tabs);
2. the owner pastes each answer back, in any order: ``submit``: stores and parses at once, matching runs on a
   thread pool, and the call returns the answer_id straight away;
3. ``status`` / ``report``: results when matching is done; ``completed``: the (state, topic) units that are done; ``queue``: a meetings file for
   ``python -m llm.gemini.audio_extract batch --meetings``. Nothing here starts a paid run, and nothing fetches Google.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

from loguru import logger

from ingestion.meeting_lookup import matcher, pairs, store
from ingestion.meeting_lookup.parser import parse_answer

NEXT_STEP = (
    "Open each google_url (Google AI Mode), copy the whole answer and paste it back with meeting_lookup_submit "
    "(state_code, topic, text). One link per topic; any order; several at once is fine."
)
QUEUE_DIR = Path("data/cache/gemini_audio")


def next_units(
    conn: Any,
    *,
    count: int = 5,
    state: str | None = None,
    units: list[pairs.TopicUnit] | None = None,
) -> dict[str, Any]:
    """The next unanswered (state, topic) units, each with one Google AI Mode link listing the topic's questions."""
    count = max(1, min(int(count), 20))
    universe = (
        units
        if units is not None
        else pairs.tier1_units([state.upper()] if state else None)
    )
    answered = store.answered_pairs(conn)
    # a topic link Google returned nothing for (#3429) is handed out per question by meeting_lookup_empty, not again here
    todo = [
        u
        for u in universe
        if not pairs.unit_answered(u, answered) and u.empty_key not in answered
    ]
    out = []
    for u in todo[:count]:
        prompt = pairs.build_topic_prompt(u.state_code, [q for _, q in u.questions])
        out.append(
            {
                "state_code": u.state_code,
                "state": pairs.STATE_NAMES[u.state_code],
                "topic": u.topic,
                "questions": [
                    {"q": f"Q{i}", "slug": slug, "question": q}
                    for i, (slug, q) in enumerate(u.questions, start=1)
                ],
                "prompt": prompt,
                "google_url": pairs.google_url(prompt),
            }
        )
    return {
        "items": out,
        "left": max(0, len(todo) - len(out)),
        "next_step": NEXT_STEP if out else "Every topic has an answer.",
    }


next_pairs = next_units  # the #3422 name


def topic_title(topic: str) -> str:
    """'access-to-health-care' -> 'Access to health care'."""
    return topic.replace("-", " ").capitalize()


STEP_NEXT = (
    "Show the owner this one link. When they paste Google's answer, call meeting_lookup_submit (state_code, text, "
    "proposition_slug=slug); if Google found nothing, meeting_lookup_empty (state_code, proposition_slug=slug). "
    "Then call meeting_lookup_step again."
)


def next_question(
    conn: Any,
    *,
    state: str | None = None,
    units: list[pairs.TopicUnit] | None = None,
) -> dict[str, Any]:
    """The one next unanswered question (#3438), in topic order, as a short per-question link.

    Google AI Mode often refuses a whole-topic prompt, so the walk goes question by question. A question counts as
    done when it has an answer or an empty record, or when its topic was answered as a whole.
    """
    universe = (
        units
        if units is not None
        else pairs.tier1_units([state.upper()] if state else None)
    )
    answered = store.answered_pairs(conn)
    todo = [
        (u, i, slug, q)
        for u in universe
        if u.key not in answered
        for i, (slug, q) in enumerate(u.questions, start=1)
        if (u.state_code, slug) not in answered
    ]
    if not todo:
        return {
            "item": None,
            "left_in_state": 0,
            "next_step": "Every question has an answer.",
        }
    u, i, slug, question = todo[0]
    prompt = pairs.build_fallback_prompt(u.state_code, question, i)
    return {
        "item": {
            "state_code": u.state_code,
            "state": pairs.STATE_NAMES[u.state_code],
            "topic": u.topic,
            "step": f"{topic_title(u.topic)}, {i} of {len(u.questions)}",
            "q": f"Q{i}",
            "slug": slug,
            "question": question,
            "prompt": prompt,
            "google_url": pairs.google_url(prompt),
        },
        "left_in_state": sum(1 for t in todo if t[0].state_code == u.state_code),
        "next_step": STEP_NEXT,
    }


def set_aside(conn: Any, answer_id: int, reason: str) -> dict[str, Any]:
    """Mark an answer void (#3438): its rows stay, but it no longer counts as answered and its meetings leave the
    report, the done list and the queue. Nothing is deleted."""
    reason = (reason or "").strip()
    if not reason:
        return {"error": "Give a reason"}
    if store.answer_state(conn, answer_id) is None:
        return {"answer_id": answer_id, "error": "no such answer"}
    store.set_status(conn, answer_id, store.VOID, f"set aside: {reason}")
    conn.commit()
    return {"answer_id": answer_id, "status": store.VOID}


def match_answer(
    answer_id: int, connect: Callable[[], Any] = store.connect
) -> dict[str, Any]:
    """Worker: match one answer's mentions on its own connection. Never raises; failures set status 'error'."""
    try:
        with connect() as conn:
            state = store.answer_state(conn, answer_id)
            places = store.state_places(conn, state) if state else []
            rows = store.pending_mentions(conn, answer_id)
            groups: dict[Any, list[tuple[int, Any, str | None]]] = {}
            for row in rows:  # identical rows are one mention: a range's earlier extra rows are reused
                m = row[1]
                key = (
                    m.place_text,
                    m.body_text,
                    m.date_from,
                    m.date_to,
                    m.date_text,
                    m.link,
                    row[2],
                )
                groups.setdefault(key, []).append(row)
            for group in groups.values():
                _, mention, slug = group[0]
                results = matcher.match_mention(
                    mention,
                    places,
                    lambda j, a, b: store.fetch_candidates(conn, j, a, b),
                    lambda v: store.fetch_by_video(conn, v),
                )
                for i, match in enumerate(results):
                    if i < len(group):
                        store.write_match(
                            conn,
                            group[i][0],
                            answer_id,
                            mention,
                            match,
                            first=True,
                            slug=slug,
                        )
                    else:
                        store.write_match(
                            conn,
                            group[0][0],
                            answer_id,
                            mention,
                            match,
                            first=False,
                            slug=slug,
                        )
                store.supersede(conn, [r[0] for r in group[len(results) :]])
            store.set_status(conn, answer_id, "done")
        logger.success(
            "Meeting lookup answer {} matched ({} mentions)", answer_id, len(rows)
        )
        return {"answer_id": answer_id, "status": "done"}
    except Exception as exc:  # noqa: BLE001 - reported through status, not raised into the pool
        logger.exception("Meeting lookup answer {} failed", answer_id)
        try:
            with connect() as conn:
                store.set_status(conn, answer_id, "error", str(exc)[:500])
        except Exception:  # noqa: BLE001
            logger.error("Could not record the failure of answer {}", answer_id)
        return {"answer_id": answer_id, "status": "error", "error": str(exc)}


def record_empty(
    conn: Any,
    state_code: str,
    topic: str | None = None,
    slug: str | None = None,
    *,
    subquestions: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """Google returned nothing (#3429).

    For a topic: record it and return one shorter link per question. For one question (``slug``): record it as an
    empty answer (status ``empty``, no meeting rows); the topic counts as answered once every question is answered or empty.
    """
    state = (state_code or "").upper()
    if state not in pairs.STATE_NAMES:
        return {"error": f"Unknown state_code {state_code!r}"}
    if subquestions is None:
        from llm.gemini.audio_extract import tier1_subquestions

        subquestions = tier1_subquestions()
    units = {u.topic: u for u in pairs.topic_units(subquestions, [state])}
    topic = (topic or "").strip().removeprefix("topic:") or None
    slug = (slug or "").strip() or None
    if slug:
        unit = next(
            (u for u in units.values() if any(s == slug for s, _ in u.questions)), None
        )
        if unit is None:
            return {"error": f"Unknown question slug {slug!r}"}
        question = next(q for s, q in unit.questions if s == slug)
        q_no = next(i for i, (s, _) in enumerate(unit.questions, start=1) if s == slug)
        answer_id = store.insert_answer(
            conn,
            state,
            slug,
            pairs.build_fallback_prompt(state, question, q_no),
            "",
            [],
            unit.topic,
        )
        store.set_status(conn, answer_id, "empty")
        conn.commit()
        topic_answered = pairs.unit_answered(unit, store.answered_pairs(conn))
        return {
            "answer_id": answer_id,
            "status": "empty",
            "topic": unit.topic,
            "topic_answered": topic_answered,
            "next_step": "Every question of this topic is now answered or empty."
            if topic_answered
            else "Paste the next question's answer, or record it empty too.",
        }
    if topic not in units:
        return {
            "error": f"Give a topic or a question slug; known topics: {', '.join(sorted(units))}"
        }
    unit = units[topic]
    answer_id = store.insert_answer(
        conn,
        state,
        unit.empty_key[1],
        pairs.build_topic_prompt(state, [q for _, q in unit.questions]),
        "",
        [],
        topic,
    )
    store.set_status(conn, answer_id, "empty")
    conn.commit()
    items = []
    for i, (qslug, question) in enumerate(unit.questions, start=1):
        prompt = pairs.build_fallback_prompt(state, question, i)
        items.append(
            {
                "q": f"Q{i}",
                "slug": qslug,
                "question": question,
                "prompt": prompt,
                "google_url": pairs.google_url(prompt),
            }
        )
    return {
        "answer_id": answer_id,
        "status": "empty",
        "topic": topic,
        "items": items,
        "next_step": "Open each link, paste its answer with meeting_lookup_submit (state_code, text, proposition_slug), "
        "or meeting_lookup_empty with that proposition_slug when Google finds none.",
    }


def rematch(
    conn: Any, answer_id: int, submit_job: Callable[..., Any] | None = None
) -> dict[str, Any]:
    """Reset an answer's meeting rows to pending (parsed text kept) and match them again in the pool (#3426)."""
    if store.answer_state(conn, answer_id) is None:
        return {"answer_id": answer_id, "error": "no such answer"}
    rows = store.reset_answer(conn, answer_id)
    conn.commit()
    (submit_job or store.pool().submit)(match_answer, answer_id)
    return {"answer_id": answer_id, "status": "matching", "rows": rows}


def resolve_target(
    state: str,
    slug: str | None,
    topic: str | None,
    subquestions: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """What a paste answers: a whole topic (``topic`` or ``topic:<id>``) or one question (#3422's per-question form).

    Returns ``answer_slug`` (the question slug, or ``topic:<id>``), ``topic``, ``questions`` ([(slug, question)],
    topic form) and the ``prompt``; or ``{"error": ...}``.
    """
    if subquestions is None:
        from llm.gemini.audio_extract import tier1_subquestions

        subquestions = tier1_subquestions()
    units = {u.topic: u for u in pairs.topic_units(subquestions, [state])}
    slug = (slug or "").strip() or None
    topic = (topic or "").strip() or None
    if topic is None and slug:
        if slug.startswith("topic:"):
            topic = slug[len("topic:") :]
        elif slug in units and not any(s == slug for _, s, _ in subquestions):
            topic = slug
    if topic:
        topic = topic.removeprefix("topic:")
        if topic not in units:
            return {
                "error": f"Unknown topic {topic!r}; known: {', '.join(sorted(units))}"
            }
        u = units[topic]
        return {
            "answer_slug": f"topic:{topic}",
            "topic": topic,
            "questions": list(u.questions),
            "prompt": pairs.build_topic_prompt(state, [q for _, q in u.questions]),
        }
    if not slug:
        return {"error": "Give the topic (one link per topic) or a question slug."}
    for u in units.values():
        for s, q in u.questions:
            if s == slug:
                return {
                    "answer_slug": slug,
                    "topic": None,
                    "questions": [(s, q)],
                    "prompt": pairs.build_prompt(state, q),
                }
    # an unknown slug still stores (as before): the slug stands in for the question
    return {
        "answer_slug": slug,
        "topic": None,
        "questions": [(slug, slug)],
        "prompt": pairs.build_prompt(state, slug),
    }


def mention_slugs(target: dict[str, Any], mentions: list[Any]) -> list[str | None]:
    """The question slug of each parsed mention: its Q<n> in a topic paste, else the answer's only question."""
    qs = target["questions"]
    if target["topic"] is None:
        return [target["answer_slug"]] * len(mentions)
    out: list[str | None] = []
    for m in mentions:
        if m.q is not None and 1 <= m.q <= len(qs):
            out.append(qs[m.q - 1][0])
        elif m.q is None and len(qs) == 1:
            out.append(qs[0][0])
        else:
            out.append(
                None
            )  # no (or an unknown) Q number on a multi-question topic: matched, but no question
    return out


def submit(
    conn: Any,
    state_code: str,
    slug: str | None,
    text: str,
    *,
    topic: str | None = None,
    executor: Any = None,
    connect: Callable[[], Any] = store.connect,
    subquestions: list[tuple[str, str, str]] | None = None,
) -> dict[str, Any]:
    """Store and parse the paste now; matching runs in the thread pool. Returns at once with the answer_id.

    Pass ``topic`` (the per-topic answer, ``Q<n> | place | ...`` lines) or ``slug`` (one question, #3422).
    """
    state = (state_code or "").upper()
    if state not in pairs.STATE_NAMES:
        return {"error": f"Unknown state_code {state_code!r}"}
    if not (text or "").strip():
        return {
            "error": "The paste is empty: copy Google's whole answer and paste it again."
        }
    target = resolve_target(state, slug, topic, subquestions)
    if "error" in target:
        return target
    parsed = parse_answer(text)
    answer_id = store.insert_answer(
        conn,
        state,
        target["answer_slug"],
        target["prompt"],
        text,
        parsed.unparsed,
        target["topic"],
    )
    store.insert_mentions(
        conn, answer_id, parsed.mentions, mention_slugs(target, parsed.mentions)
    )
    conn.commit()  # the worker reads the rows on its own connection
    if parsed.mentions:
        (executor or store.pool()).submit(match_answer, answer_id, connect)
    else:
        store.set_status(conn, answer_id, "done")
        conn.commit()
    return {
        "answer_id": answer_id,
        "status": "matching" if parsed.mentions else "done",
        "mentions_parsed": len(parsed.mentions),
        "no_question": sum(
            1 for s in mention_slugs(target, parsed.mentions) if s is None
        ),
        "unparsed": parsed.unparsed,
        "next_step": (
            "Matching runs in the background; call meeting_lookup_status, or paste the next answer."
            if parsed.mentions
            else "No meeting lines were found in the paste. Check the format and paste again."
        ),
    }


def _rows(conn: Any, sql: str, params: tuple) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]


def status(conn: Any, answer_id: int | None = None) -> dict[str, Any]:
    """Each answer's matching state and counts (all recent answers, or one)."""
    sql = """
    SELECT a.answer_id, a.state_code, a.proposition_slug, a.topic, a.status, a.error, jsonb_array_length(a.unparsed) AS unparsed,
           count(m.*) FILTER (WHERE m.match_basis <> 'pending') AS mentions_done,
           count(m.*) AS mention_rows,
           count(m.video_id) AS matched,
           count(m.*) FILTER (WHERE m.already_read) AS read
    FROM bronze.bronze_meeting_lookup_answer a
    LEFT JOIN bronze.bronze_meeting_lookup_meeting m USING (answer_id)
    WHERE (%s::bigint IS NULL OR a.answer_id = %s) AND a.status <> 'void'
    GROUP BY a.answer_id ORDER BY a.answer_id DESC LIMIT 50
    """
    rows = _rows(conn, sql, (answer_id, answer_id))
    return {
        "answers": rows,
        "still_matching": sum(1 for r in rows if r["status"] == "matching"),
    }


ANSWER_COUNTS_SQL = """
SELECT a.answer_id, a.state_code, a.proposition_slug, a.status, a.pasted_at,
       count(m.*) AS found,
       count(m.video_id) AS matched,
       count(m.*) FILTER (WHERE m.video_id IS NOT NULL AND m.already_read) AS read
FROM bronze.bronze_meeting_lookup_answer a
LEFT JOIN bronze.bronze_meeting_lookup_meeting m USING (answer_id)
WHERE (%s::text IS NULL OR a.state_code = %s) AND a.status <> 'void'
GROUP BY a.answer_id ORDER BY a.answer_id
"""


def completed(
    conn: Any,
    state: str | None = None,
    *,
    units: list[pairs.TopicUnit] | None = None,
) -> dict[str, Any]:
    """The (state, topic) units that are done (answered, no answer still matching), with their counts (#3432)."""
    code = state.upper() if state else None
    universe = (
        units if units is not None else pairs.tier1_units([code] if code else None)
    )
    return group_units(universe, _rows(conn, ANSWER_COUNTS_SQL, (code, code)))


def group_units(
    units: list[pairs.TopicUnit], answers: list[dict[str, Any]]
) -> dict[str, Any]:
    """Sort each answered unit into complete, in_progress (still matching) or errors; count topics done per state.

    ``answers``: one row per pasted answer, with ``answer_id``, ``state_code``, ``proposition_slug``, ``status``,
    ``pasted_at``, ``found``, ``matched`` and ``read``.
    """
    by_key: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for a in answers:
        by_key[(a["state_code"], a["proposition_slug"])].append(a)
    answered = set(by_key)
    out: dict[str, list[dict[str, Any]]] = {
        "complete": [],
        "in_progress": [],
        "errors": [],
    }
    states: dict[str, dict[str, Any]] = {}
    for u in units:
        st = states.setdefault(
            u.state_code,
            {
                "state_code": u.state_code,
                "state": pairs.STATE_NAMES[u.state_code],
                "topics_done": 0,
                "topics_total": 0,
            },
        )
        st["topics_total"] += 1
        if not pairs.unit_answered(u, answered):
            continue
        keys = [u.key] + [(u.state_code, slug) for slug, _ in u.questions]
        rows = [a for k in keys for a in by_key.get(k, [])]
        statuses = {a["status"] for a in rows}
        bucket = (
            "in_progress"
            if "matching" in statuses
            else "errors"
            if "error" in statuses
            else "complete"
        )
        last = max((a["pasted_at"] for a in rows if a["pasted_at"]), default=None)
        out[bucket].append(
            {
                "state_code": u.state_code,
                "state": pairs.STATE_NAMES[u.state_code],
                "topic": u.topic,
                "answer_ids": sorted(a["answer_id"] for a in rows),
                "last_pasted_at": last.isoformat()
                if hasattr(last, "isoformat")
                else last,
                "found": sum(int(a["found"] or 0) for a in rows),
                "matched": sum(int(a["matched"] or 0) for a in rows),
                "read": sum(int(a["read"] or 0) for a in rows),
            }
        )
        if bucket == "complete":
            st["topics_done"] += 1
    return {
        **out,
        # only states with at least one answered topic (all 51 would bury them)
        "states": [
            s
            for s in states.values()
            if any(i["state_code"] == s["state_code"] for b in out.values() for i in b)
        ],
        "next_step": "meeting_lookup_report(state_code) shows each question's meetings and the not-found ones.",
    }


def report(conn: Any, state_code: str) -> dict[str, Any]:
    """Per question (a topic paste's lines grouped by their Q number): mentions found, matched to a meeting, already read; and the not-found meetings."""
    state = state_code.upper()
    rows = _rows(
        conn,
        """
        SELECT coalesce(m.proposition_slug, a.proposition_slug) AS proposition_slug, m.place_text, m.body_text, m.date_text, m.link, m.video_id, m.match_basis,
               m.has_transcript, m.already_read, m.event_title, m.event_date
        FROM bronze.bronze_meeting_lookup_answer a
        JOIN bronze.bronze_meeting_lookup_meeting m USING (answer_id)
        WHERE a.state_code = %s AND a.status NOT IN ('matching', 'void') AND m.match_basis <> 'superseded' ORDER BY a.answer_id, m.meeting_lookup_id""",
        (state,),
    )
    empty = _rows(
        conn,
        "SELECT DISTINCT proposition_slug FROM bronze.bronze_meeting_lookup_answer "
        "WHERE state_code = %s AND status = 'empty' AND proposition_slug NOT LIKE 'empty:topic:%%'",
        (state,),
    )
    return summarise(state, rows, [r["proposition_slug"] for r in empty])


def summarise(
    state: str, rows: list[dict[str, Any]], empty_slugs: list[str] | None = None
) -> dict[str, Any]:
    per: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"found": 0, "matched": 0, "read": 0, "not_found": []}
    )
    for slug in empty_slugs or []:  # Google returned nothing for this question (#3429)
        per[slug]["note"] = "Google found none"
    for r in rows:
        q = per[r["proposition_slug"]]
        if r["video_id"]:
            q["matched"] += 1
            q["read"] += bool(r["already_read"])
        else:
            q["not_found"].append(
                {
                    k: r[k]
                    for k in (
                        "place_text",
                        "body_text",
                        "date_text",
                        "link",
                        "match_basis",
                    )
                }
            )
    for q in per.values():
        q["found"] = q["matched"] + len(q["not_found"])
    return {
        "state_code": state,
        "questions": dict(per),
        "next_step": "Not-found meetings are for discovery: their links point at meetings we have not catalogued.",
    }


# A video with no stored duration takes its length from where its timed captions end (#3442): the last caption ends
# at or before the video does, so slices cut from it never run past the end. Rounded down, for the same reason.
QUEUE_YOUTUBE_SQL = """
SELECT DISTINCT ON (e.video_id) e.video_id, e.jurisdiction_name AS place, e.state_code AS state,
       e.event_date AS date, coalesce(e.duration_minutes, cap.minutes) AS minutes, e.title,
       CASE WHEN e.duration_minutes IS NOT NULL THEN 'duration' WHEN cap.minutes IS NOT NULL THEN 'captions' END
           AS minutes_from
FROM bronze.bronze_meeting_lookup_meeting m
JOIN bronze.bronze_meeting_lookup_answer a USING (answer_id)
JOIN bronze.bronze_event_youtube e ON e.video_id = m.video_id
LEFT JOIN LATERAL (
    SELECT nullif(floor(max((s ->> 'start')::numeric + coalesce((s ->> 'duration')::numeric, 0)) / 60), 0)::int
               AS minutes
    FROM bronze.bronze_event_youtube_transcript t
    CROSS JOIN LATERAL jsonb_array_elements(
        CASE WHEN jsonb_typeof(t.segments) = 'array' THEN t.segments ELSE '[]'::jsonb END
    ) AS s
    WHERE t.video_id = e.video_id AND s ? 'start'
) cap ON e.duration_minutes IS NULL
WHERE a.state_code = %s AND a.status <> 'void' AND m.video_id IS NOT NULL AND NOT m.already_read
ORDER BY e.video_id"""

# Matched meetings we hold only as transcripts (#3428): OpenPublica ids, with the recording ``audio_extract batch
# --transcripts-from openpublica`` reads. A meeting with a YouTube row of the same id is already in the other leg.
QUEUE_OPENPUBLICA_SQL = """
SELECT DISTINCT ON (o.meeting_id) o.meeting_id, coalesce(o.jurisdiction_name, o.government_id) AS place,
       o.state_code, o.meeting_date::text AS meeting_date, o.openpublica_meeting_date::text AS openpublica_meeting_date,
       o.spoken_meeting_date::text AS spoken_meeting_date, o.title, o.duration_seconds, o.video_url, o.source_url
FROM bronze.bronze_meeting_lookup_meeting m
JOIN bronze.bronze_meeting_lookup_answer a USING (answer_id)
JOIN gold.meeting_openpublica o ON 'openpublica:' || o.meeting_id = m.video_id
WHERE a.state_code = %s AND a.status <> 'void' AND m.video_id LIKE 'openpublica:%%' AND NOT m.already_read
ORDER BY o.meeting_id"""


def openpublica_entries(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Batch entries for OpenPublica meetings (``media_url`` etc.); one without a recording is left out and logged."""
    from llm.gemini.openpublica_audio import meeting_entry

    out = []
    for r in sorted(rows, key=lambda r: (str(r["meeting_date"]), r["meeting_id"])):
        entry = meeting_entry(r)
        if entry is None:
            logger.warning(
                "OpenPublica meeting {} has no recording link; not queued",
                r["meeting_id"],
            )
            continue
        entry["title"] = r["title"]
        out.append(entry)
    return out


def queue(
    conn: Any,
    state_code: str,
    *,
    today: date | None = None,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Write the state's matched, unread meetings as an ``audio_extract batch --meetings`` file. Starts no run."""
    state = state_code.upper()
    rows = _rows(conn, QUEUE_YOUTUBE_SQL, (state,))
    op_rows = _rows(conn, QUEUE_OPENPUBLICA_SQL, (state,))
    no_length = [r for r in rows if not r.get("minutes")]
    for r in no_length:
        logger.warning("{} {} {}: no duration and no timed captions; not queued", r["video_id"], r["place"], r["date"])
    rows = [r for r in rows if r.get("minutes")]
    items = meetings_file(rows, state) + openpublica_entries(op_rows)
    path = (
        out_dir or QUEUE_DIR
    ) / f"lookup-{state.lower()}-{(today or date.today()):%Y%m%d}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, indent=1))
    return {
        "path": str(path),
        "meetings": len(items),
        "youtube": len(rows),
        "openpublica": len(items) - len(rows),
        "length_from_captions": sum(1 for r in rows if r.get("minutes_from") == "captions"),
        "skipped_no_length": [r["video_id"] for r in no_length],
        "next_step": "Review the file; a paid read needs the owner's yes: "
        f"python -m llm.gemini.audio_extract batch --meetings {path}",
    }


def meetings_file(rows: list[dict[str, Any]], state: str) -> list[dict[str, Any]]:
    """The shape ``audio_extract batch --meetings`` reads: video_id, place, state, date, minutes (+ title)."""
    return [
        {
            "video_id": r["video_id"],
            "place": r["place"],
            "state": r["state"] or state,
            "date": r["date"].isoformat()
            if hasattr(r["date"], "isoformat")
            else str(r["date"]),
            "minutes": int(r["minutes"]),
            "title": r["title"],
        }
        for r in sorted(rows, key=lambda r: (str(r["date"]), r["video_id"]))
    ]
