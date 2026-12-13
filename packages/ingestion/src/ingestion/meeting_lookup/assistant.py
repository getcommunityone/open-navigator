"""The meeting lookup as a chat workflow (#3422): the functions the local admin MCP server exposes.

1. ``next_pairs``: several (state, question) pairs, each with its own Google AI Mode link (open them in tabs);
2. the owner pastes each answer back, in any order: ``submit``: stores and parses at once, matching runs on a
   thread pool, and the call returns the answer_id straight away;
3. ``status`` / ``report``: results when matching is done; ``queue``: a meetings file for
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
    "(state_code, proposition_slug, text). Any order; several at once is fine."
)
QUEUE_DIR = Path("data/cache/gemini_audio")


def next_pairs(
    conn: Any,
    *,
    count: int = 5,
    state: str | None = None,
    all_pairs: list[pairs.Pair] | None = None,
) -> dict[str, Any]:
    count = max(1, min(int(count), 20))
    universe = (
        all_pairs
        if all_pairs is not None
        else pairs.tier1_pairs([state.upper()] if state else None)
    )
    chosen = pairs.next_pairs(universe, store.answered_pairs(conn), count)
    out = []
    for p in chosen:
        prompt = pairs.build_prompt(p.state_code, p.question)
        out.append(
            {
                "state_code": p.state_code,
                "state": pairs.STATE_NAMES[p.state_code],
                "proposition_slug": p.slug,
                "topic": p.topic,
                "question": p.question,
                "prompt": prompt,
                "google_url": pairs.google_url(prompt),
            }
        )
    return {
        "pairs": out,
        "left": max(
            0,
            len(
                [
                    1
                    for p in universe
                    if (p.state_code, p.slug) not in store.answered_pairs(conn)
                ]
            )
            - len(out),
        ),
        "next_step": NEXT_STEP if out else "Every pair has an answer.",
    }


def match_answer(
    answer_id: int, connect: Callable[[], Any] = store.connect
) -> dict[str, Any]:
    """Worker: match one answer's mentions on its own connection. Never raises; failures set status 'error'."""
    try:
        with connect() as conn:
            state = store.answer_state(conn, answer_id)
            places = store.state_places(conn, state) if state else []
            rows = store.pending_mentions(conn, answer_id)
            for row_id, mention in rows:
                results = matcher.match_mention(
                    mention,
                    places,
                    lambda j, a, b: store.fetch_candidates(conn, j, a, b),
                )
                for i, match in enumerate(results):
                    store.write_match(
                        conn, row_id, answer_id, mention, match, first=i == 0
                    )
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


def submit(
    conn: Any,
    state_code: str,
    slug: str,
    text: str,
    *,
    executor: Any = None,
    connect: Callable[[], Any] = store.connect,
) -> dict[str, Any]:
    """Store and parse the paste now; matching runs in the thread pool. Returns at once with the answer_id."""
    state = (state_code or "").upper()
    if state not in pairs.STATE_NAMES:
        return {"error": f"Unknown state_code {state_code!r}"}
    if not (text or "").strip():
        return {
            "error": "The paste is empty: copy Google's whole answer and paste it again."
        }
    parsed = parse_answer(text)
    prompt = pairs.build_prompt(
        state, slug
    )  # slug stands in for the question only when it is not a known pair
    for p in pairs.tier1_pairs([state]):
        if p.slug == slug:
            prompt = pairs.build_prompt(state, p.question)
            break
    answer_id = store.insert_answer(conn, state, slug, prompt, text, parsed.unparsed)
    store.insert_mentions(conn, answer_id, parsed.mentions)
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
    SELECT a.answer_id, a.state_code, a.proposition_slug, a.status, a.error, jsonb_array_length(a.unparsed) AS unparsed,
           count(m.*) FILTER (WHERE m.match_basis <> 'pending') AS mentions_done,
           count(m.*) AS mention_rows,
           count(m.video_id) AS matched,
           count(m.*) FILTER (WHERE m.already_read) AS read
    FROM bronze.bronze_meeting_lookup_answer a
    LEFT JOIN bronze.bronze_meeting_lookup_meeting m USING (answer_id)
    WHERE (%s::bigint IS NULL OR a.answer_id = %s)
    GROUP BY a.answer_id ORDER BY a.answer_id DESC LIMIT 50
    """
    rows = _rows(conn, sql, (answer_id, answer_id))
    return {
        "answers": rows,
        "still_matching": sum(1 for r in rows if r["status"] == "matching"),
    }


def report(conn: Any, state_code: str) -> dict[str, Any]:
    """Per question: mentions found, matched to a meeting, already read; and the not-found meetings."""
    state = state_code.upper()
    rows = _rows(
        conn,
        """
        SELECT a.proposition_slug, m.place_text, m.body_text, m.date_text, m.link, m.video_id, m.match_basis,
               m.has_transcript, m.already_read, m.event_title, m.event_date
        FROM bronze.bronze_meeting_lookup_answer a
        JOIN bronze.bronze_meeting_lookup_meeting m USING (answer_id)
        WHERE a.state_code = %s AND a.status <> 'matching' ORDER BY a.answer_id, m.meeting_lookup_id""",
        (state,),
    )
    return summarise(state, rows)


def summarise(state: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    per: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"found": 0, "matched": 0, "read": 0, "not_found": []}
    )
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


def queue(
    conn: Any,
    state_code: str,
    *,
    today: date | None = None,
    out_dir: Path | None = None,
) -> dict[str, Any]:
    """Write the state's matched, unread meetings as an ``audio_extract batch --meetings`` file. Starts no run."""
    state = state_code.upper()
    rows = _rows(
        conn,
        """
        SELECT DISTINCT ON (e.video_id) e.video_id, e.jurisdiction_name AS place, e.state_code AS state,
               e.event_date AS date, e.duration_minutes AS minutes, e.title
        FROM bronze.bronze_meeting_lookup_meeting m
        JOIN bronze.bronze_meeting_lookup_answer a USING (answer_id)
        JOIN bronze.bronze_event_youtube e ON e.video_id = m.video_id
        WHERE a.state_code = %s AND m.video_id IS NOT NULL AND NOT m.already_read
        ORDER BY e.video_id""",
        (state,),
    )
    items = meetings_file(rows, state)
    path = (
        out_dir or QUEUE_DIR
    ) / f"lookup-{state.lower()}-{(today or date.today()):%Y%m%d}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, indent=1))
    return {
        "path": str(path),
        "meetings": len(items),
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
            "minutes": r["minutes"],
            "title": r["title"],
        }
        for r in sorted(rows, key=lambda r: (str(r["date"]), r["video_id"]))
    ]
