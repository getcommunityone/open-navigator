"""The website lookup as a chat workflow (#2798): the functions the local admin MCP server exposes.

The owner works in a Claude chat:
  1. ``next_batch``: the next to-do batch, its places and the Google AI Mode link to open;
  2. the owner opens the link, copies Google's answer and pastes it into the chat;
  3. ``submit_answer``: store the paste, run the website checks, report each place;
  4. ``review_queue`` / ``record_reviews``: Claude reviews the sites that passed (official or not); the owner can
     overrule on /admin/website-lookup, and an owner verdict is never overwritten.

Nothing here fetches Google (its terms forbid automated searching): only the owner opens the link. The checks are the
page's own (``checking.run_checks``): one request at a time, at least 1 second apart, identifying as open-navigator.
Every function takes an open connection and returns plain JSON-ready dicts; ``st`` is the store module (a fake in
tests).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from ingestion.website_lookup import store as _store
from ingestion.website_lookup.batches import build_prompt, google_url, place_line

VERDICTS = ("official", "not_official", "unsure")

NEXT_STEP = (
    "Open google_url in your browser (Google AI Mode), wait for the answer, copy all of it and paste it here. "
    "I'll submit it with lookup_submit_answer and report what checked out."
)


def _answer_rows(answers: Sequence[Sequence[Any]]) -> list[dict[str, Any]]:
    return [
        {
            "jurisdiction_id": a[0],
            "name": a[1],
            "state_code": a[2],
            "website_url": a[3],
            "check_status": a[4],
            "check_detail": a[5],
            "http_status": a[6],
            "answer_id": a[7],
            "review_verdict": a[8],
            "review_reason": a[9],
            "reviewed_by": a[10],
        }
        for a in answers
    ]


def batch_view(conn: Any, batch_no: int, *, st: Any = _store) -> dict[str, Any]:
    """One batch: the places still to look up (others' covered places left out, #2794) and the Google link."""
    b = st.get_batch(conn, batch_no)
    if b is None:
        return {"error": f"No batch {batch_no}"}
    _, ids, _stored_url, status, _submitted = b
    ids = list(ids)
    covered = st.covered_ids(conn, ids)
    remaining = st.remaining_places(st.batch_places(conn, ids), covered)
    return {
        "batch_no": batch_no,
        "total_batches": st.batch_counts(conn)["total"],
        "status": status,
        "places": [
            {"jurisdiction_id": p.jurisdiction_id, "line": place_line(p), "name": p.name,
             "state_code": p.state_code, "jurisdiction_type": p.jurisdiction_type}
            for p in remaining
        ],
        "left_out_covered": len(covered),
        "google_url": google_url(build_prompt(remaining)) if remaining else "",
        "next_step": NEXT_STEP if remaining else "Nothing left to look up in this batch: ask for the next one.",
    }


def next_batch(conn: Any, *, after: int = 0, st: Any = _store) -> dict[str, Any]:
    """The next to-do batch after ``after`` (wrapping round), or a 'done' answer when none is left."""
    st.mark_covered(conn)
    n = st.next_todo(conn, after)
    counts = st.batch_counts(conn)
    if n is None:
        return {"batch_no": None, "done": True, "batch_counts": counts,
                "next_step": "Every batch is done, skipped or covered."}
    out = batch_view(conn, n, st=st)
    out["batch_counts"] = counts
    return out


def batch_report(conn: Any, batch_no: int, *, st: Any = _store) -> dict[str, Any]:
    """Each place's latest answer and check, the counts, and the answers that passed (to review)."""
    answers = _answer_rows(st.batch_answers(conn, batch_no))
    counts = dict(Counter(a["check_status"] for a in answers))
    passed = [a for a in answers if a["check_status"] == "verified"]
    return {
        "batch_no": batch_no,
        "answers": answers,
        "counts": counts,
        "pending": counts.get("pending", 0),
        "passed": passed,
        "next_step": ("Review the passed sites: lookup_review_queue, then lookup_record_reviews."
                      if any(a["review_verdict"] is None for a in passed) else "Ask for the next batch."),
    }


def submit_answer(conn: Any, batch_no: int, text: str, *, st: Any = _store,
                  check: Callable[[int], int] | None = None) -> dict[str, Any]:
    """Store the pasted answer, run the checks (blocking; a batch of ~30 takes about a minute), then report."""
    if not (text or "").strip():
        return {"error": "The paste is empty: copy Google's whole answer and paste it again."}
    if st.get_batch(conn, batch_no) is None:
        return {"error": f"No batch {batch_no}"}
    stored = st.submit(conn, batch_no, text)
    conn.commit()  # the checks read the answers on their own connections
    if check is None:
        from ingestion.website_lookup import checking

        checked = checking.run_checks(batch_no)
    else:
        checked = check(batch_no)
    out = batch_report(conn, batch_no, st=st)
    out["answers_stored"] = stored
    out["checked"] = checked
    if stored == 0:
        out["next_step"] = ("No `id,website` lines were found in the paste. Check that Google answered in that "
                            "format, then paste again.")
    return out


def review_queue(conn: Any, *, limit: int | None = 50, st: Any = _store) -> dict[str, Any]:
    """Answers that passed the checks and have no review: final URL, page title and an excerpt to judge from."""
    items = st.review_queue(conn, limit)
    return {
        "items": items,
        "how_to_review": (
            "official = the government's own site (city/county/town seal, .gov or its own domain, council and "
            "departments). not_official = tourism, chamber, news, campaign, a school, a directory or a different "
            "place with the same name. unsure = can't tell from the excerpt. Give a short reason."
        ),
    }


def record_reviews(conn: Any, items: Sequence[Mapping[str, Any]], *, st: Any = _store) -> dict[str, Any]:
    """Record Claude's verdicts on each place's latest answer. Bad rows are listed and never written."""
    good: list[tuple[str, str, str]] = []
    invalid: list[str] = []
    for i, it in enumerate(items, start=1):
        jid = it.get("jurisdiction_id")
        verdict = it.get("verdict")
        if not isinstance(jid, str) or not jid.strip():
            invalid.append(f"item {i}: missing jurisdiction_id")
        elif verdict not in VERDICTS:
            invalid.append(f"item {i}: verdict must be one of {', '.join(VERDICTS)}")
        else:
            good.append((jid.strip(), str(verdict), str(it.get("reason") or "").strip()))
    counts = st.apply_reviews(conn, good) if good else {"applied": 0, "skipped_owner": 0, "no_answer": 0}
    conn.commit()
    return {**counts, "invalid": invalid}
