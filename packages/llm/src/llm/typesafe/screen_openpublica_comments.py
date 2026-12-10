"""Read Open Publica public comments with Jev: the speaker's side, and which vote the comment is about (#2779).

Two kinds of question, asked in ONE call per comment so the comment is sent once:

- ``side`` (Choice), only for comments the wording rules left ``unclear`` in ``gold.openpublica_meeting_comment``:
  ``for`` / ``against`` the item the speaker addressed, ``concerns_only``, ``asked_question`` (#2991), or
  ``no_position``. With ``--include-concerns`` it is also asked of comments the rules called ``concerns_only`` (and of
  earlier Jev readings), so a question is told apart from a concern;
- ``vote_<n>`` (Noul), one per candidate vote in the same meeting (``intermediate.int_openpublica_comment__vote_candidate``,
  #2780): the probability that the comment is about that agenda item.

Privacy (AGENTS.md): Jev reads only what was said. The speaker's name (each part of it) and street addresses are
replaced before sending, and a comment that mentions a student, a grade or someone's age in years is never sent.
Jev returns probabilities, never text.

Answers land in ``bronze.bronze_openpublica_comment_jev``, one row per comment, written as each answer arrives. A run
skips comments already stored, so a stopped run resumes with the same command and pays nothing twice.

Usage (paid: owner's yes for one-off runs above the nightly $1 cap; read usage before and after)::

    python -m llm.typesafe.screen_openpublica_comments --dry-run
    python -m llm.typesafe.screen_openpublica_comments --limit 200 --max-usd 0.10
    python -m llm.typesafe.screen_openpublica_comments --max-usd 5
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from loguru import logger

from llm.typesafe.client import JevClient, JevError, choice, noul
from llm.usage.calls import llm_call_context

TABLE = "bronze.bronze_openpublica_comment_jev"
STAGE = "jev_openpublica_comment"
SIDE_KEY = "side"
STOP_STATUSES = (401, 402, 403)

SIDE_QUESTION = choice(
    "This is what one member of the public said at a local government meeting, as a meeting summary records it. "
    "Which side does the speaker take on the item or proposal they spoke about?",
    {
        "for": "They support the item, proposal or action, or urge the body to approve, fund or adopt it.",
        "against": "They oppose it, or urge the body to deny, reject, delay or postpone it.",
        "concerns_only": "They raise concerns about it (costs, harms, risks) without taking a side for or against.",
        # #2991: a question on its own is not a concern.
        "asked_question": "They ask a question or seek information about it, without taking a side or raising a concern.",
        "no_position": "They take no side, raise no concern and ask nothing: an announcement, thanks, a report or an "
                       "unrelated topic.",
    },
)

VOTE_TEMPLATE = (
    "The public comment is about this agenda item, or about the proposal that item decided: \"{label}\". "
    "A comment on a different item or a general topic is not this."
)

#: Words that may mark a child or student speaker: never sent (AGENTS.md, minors and students).
MINOR_RE = re.compile(r"\b(student|students|pupil|grader|\d{1,2}[- ]years?[- ]old|grade\s+\d{1,2}|\d{1,2}(st|nd|rd|th)\s+grade)\b",
                      re.IGNORECASE)

_STREET = (r"Street|St|Road|Rd|Avenue|Ave|Drive|Dr|Lane|Ln|Court|Ct|Boulevard|Blvd|Way|Place|Pl|Circle|Cir|"
           r"Terrace|Ter|Trail|Trl|Parkway|Pkwy|Highway|Hwy|Square|Sq|Loop|Run|Row|Pike")
ADDRESS_RE = re.compile(
    rf"\b\d{{1,6}}(?:[-/]\d{{1,6}})?\s+(?:[NSEW]\.?\s+)?(?:[\w'.-]+\s+){{0,4}}?(?:{_STREET})\b\.?",
    re.IGNORECASE,
)


def question_version() -> str:
    """Changes when the side question or the vote template changes; item labels don't change it."""
    payload = json.dumps({"side": SIDE_QUESTION, "vote": VOTE_TEMPLATE}, sort_keys=True)
    return hashlib.sha256(payload.encode()).hexdigest()[:12]


QUESTION_VERSION = question_version()

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    openpublica_meeting_comment_id  text PRIMARY KEY,
    question_version                text NOT NULL,
    model                           text,
    side_choice                     text,
    side_p                          double precision,
    side_probabilities              jsonb,
    vote_p                          jsonb NOT NULL DEFAULT '{{}}'::jsonb,
    input_tokens                    integer,
    screened_at                     timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (openpublica_meeting_comment_id, question_version, model, side_choice, side_p,
                     side_probabilities, vote_p, input_tokens, screened_at)
VALUES (%(openpublica_meeting_comment_id)s, %(question_version)s, %(model)s, %(side_choice)s, %(side_p)s,
        %(side_probabilities)s, %(vote_p)s, %(input_tokens)s, %(screened_at)s)
ON CONFLICT (openpublica_meeting_comment_id) DO UPDATE SET
    question_version = EXCLUDED.question_version, model = EXCLUDED.model, side_choice = EXCLUDED.side_choice,
    side_p = EXCLUDED.side_p, side_probabilities = EXCLUDED.side_probabilities, vote_p = EXCLUDED.vote_p,
    input_tokens = EXCLUDED.input_tokens, screened_at = EXCLUDED.screened_at
"""

Store = Any
ClientFactory = Callable[[str | None], Any]


def redact(text: str, speaker_name: str | None) -> str:
    """Replace the speaker's name (whole, then each part of 3+ letters) and street addresses."""
    out = text or ""
    if speaker_name:
        out = re.sub(re.escape(speaker_name), "The speaker", out, flags=re.IGNORECASE)
        for part in sorted({p for p in re.split(r"\s+", speaker_name) if len(p.strip(".")) >= 3}, key=len, reverse=True):
            out = re.sub(rf"\b{re.escape(part)}\b", "the speaker", out, flags=re.IGNORECASE)
    return ADDRESS_RE.sub("[address]", out)


def build_questions(side: str, candidates: Sequence[Mapping[str, Any]],
                    ask_side: bool | None = None) -> tuple[dict[str, Any], dict[str, str]]:
    """The questions for one comment, and which vote each ``vote_<n>`` key stands for. The side is asked when the rules
    left it unclear, or when ``ask_side`` says so (#2991)."""
    questions: dict[str, Any] = {}
    if side == "unclear" if ask_side is None else ask_side:
        questions[SIDE_KEY] = SIDE_QUESTION
    keys: dict[str, str] = {}
    for n, cand in enumerate(candidates, start=1):
        key = f"vote_{n}"
        questions[key] = noul(VOTE_TEMPLATE.format(label=str(cand.get("item_label") or "").strip()))
        keys[key] = str(cand["openpublica_meeting_vote_id"])
    return questions, keys


def estimate_tokens(state: str, questions: Mapping[str, Any]) -> int:
    """About four characters a token, questions included, plus a fixed overhead per call (measured on the news
    screen: one short Noul cost about 370 tokens). Corrected by the real counts as answers arrive."""
    return (len(state) + len(json.dumps(questions))) // 4 + 300


def cost_usd(tokens: int, rate: Mapping[str, float]) -> float:
    return tokens * rate["input_usd_per_1m"] / 1_000_000


def load_rate() -> dict[str, Any] | None:
    from llm.usage.prices import load_prices, model_price

    return model_price("jev-", "interactive", load_prices())


def select_sql(*, table_exists: bool, limit: int, states: Sequence[str] = (),
               include_concerns: bool = False) -> tuple[str, list[Any]]:
    """Comments whose side is unclear or that have vote candidates, not yet stored; newest meetings first.
    School-board meetings are left out (AGENTS.md, minors and students).

    #2991: ``states`` keeps only those states' meetings. ``include_concerns`` also selects every comment the rules did not
    call for or against (rule ``concerns_only``, and earlier Jev readings), and skips only those already read under the
    current question version, so the new ``asked_question`` choice reaches them."""
    params: list[Any] = []
    stored = ""
    if table_exists:
        if include_concerns:
            stored = (f"AND NOT EXISTS (SELECT 1 FROM {TABLE} j WHERE j.openpublica_meeting_comment_id = "
                      "g.openpublica_meeting_comment_id AND j.question_version = %s)")
            params.append(QUESTION_VERSION)
        else:
            stored = (f"AND NOT EXISTS (SELECT 1 FROM {TABLE} j WHERE j.openpublica_meeting_comment_id = "
                      "g.openpublica_meeting_comment_id)")
    side_pick = ("NOT (g.side_method = 'rule' AND g.side IN ('for', 'against'))" if include_concerns
                 else "g.side = 'unclear'")
    state_pick = ""
    if states:
        state_pick = "AND m.state_code = ANY(%s)"
        params.append([s.upper() for s in states])
    sql = f"""
        SELECT g.openpublica_meeting_comment_id, g.side, s.comment_text, s.speaker_name,
               (g.side_method = 'rule' AND g.side IN ('for', 'against')) AS rule_sided,
               COALESCE((SELECT json_agg(json_build_object('openpublica_meeting_vote_id', vc.openpublica_meeting_vote_id,
                                                           'item_label', vc.item_label) ORDER BY vc.candidate_rank)
                         FROM intermediate.int_openpublica_comment__vote_candidate vc
                         WHERE vc.openpublica_meeting_comment_id = g.openpublica_meeting_comment_id), '[]'::json) AS candidates
        FROM gold.openpublica_meeting_comment g
        JOIN intermediate.int_openpublica_comment__speaker s USING (openpublica_meeting_comment_id)
        JOIN gold.meeting_openpublica m ON m.meeting_id = g.meeting_id
        WHERE ({side_pick}
               OR EXISTS (SELECT 1 FROM intermediate.int_openpublica_comment__vote_candidate vc
                          WHERE vc.openpublica_meeting_comment_id = g.openpublica_meeting_comment_id))
          AND COALESCE(m.body_name, '') !~* '(school|education|student)'
          {stored}
          {state_pick}
        ORDER BY m.meeting_date DESC NULLS LAST, g.openpublica_meeting_comment_id
        LIMIT %s
    """
    return sql, [*params, limit]


class PgStore:
    """The warehouse, for real runs. Tests pass a fake with the same four methods."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def _connect(self) -> Any:
        import psycopg2

        return psycopg2.connect(self.dsn)

    def table_exists(self) -> bool:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT to_regclass(%s)", [TABLE])
                return cur.fetchone()[0] is not None
        finally:
            conn.close()

    def ensure_table(self) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(CREATE_SQL)
            conn.commit()
        finally:
            conn.close()

    def fetch(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        from psycopg2.extras import RealDictCursor

        conn = self._connect()
        try:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(sql, params)
                return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def save(self, row: dict[str, Any]) -> None:
        from psycopg2.extras import Json

        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(UPSERT_SQL, {**row, "side_probabilities": Json(row.get("side_probabilities")),
                                         "vote_p": Json(row.get("vote_p") or {})})
            conn.commit()
        finally:
            conn.close()


def _database_url(explicit: str) -> str:
    from llm.typesafe.screen_transcripts import _database_url as resolve

    return resolve(explicit)


def ask(client: Any, comment_id: str, state: str, questions: Mapping[str, Any], keys: Mapping[str, str]) -> dict[str, Any]:
    """One Jev call for one comment; returns the bronze row."""
    with llm_call_context(stage=STAGE):
        resp = client.system_one(state=state, questions=dict(questions))
    side = resp.answers.get(SIDE_KEY)
    side_p = None
    if side is not None and side.choice:
        side_p = side.probabilities.get(side.choice, side.confidence)
    vote_p = {keys[k]: a.noul for k, a in resp.answers.items() if k in keys and a.noul is not None}
    return {
        "openpublica_meeting_comment_id": comment_id,
        "question_version": QUESTION_VERSION,
        "model": resp.model or getattr(client, "model", None),
        "side_choice": side.choice if side is not None else None,
        "side_p": side_p,
        "side_probabilities": dict(side.probabilities) if side is not None and side.probabilities else None,
        "vote_p": vote_p,
        "input_tokens": resp.input_tokens,
        "screened_at": datetime.now(UTC),
    }


def prepare(rows: Sequence[Mapping[str, Any]],
            include_concerns: bool = False) -> list[tuple[Mapping[str, Any], str, dict[str, Any], dict[str, str]]]:
    """Each sendable comment with its redacted text and questions. Possible minors are dropped here. With
    ``include_concerns`` (#2991) the side is asked of every comment the rules didn't call for or against."""
    out = []
    for r in rows:
        text = str(r.get("comment_text") or "")
        if not text.strip() or MINOR_RE.search(text):
            continue
        cands = r.get("candidates") or []
        if isinstance(cands, str):
            cands = json.loads(cands)
        side = str(r.get("side") or "")
        ask = (side == "unclear" or not r.get("rule_sided", side in ("for", "against"))) if include_concerns else None
        questions, keys = build_questions(side, cands, ask)
        if not questions:
            continue
        out.append((r, redact(text, r.get("speaker_name")), questions, keys))
    return out


def run_screen(args: argparse.Namespace, *, store: Store, client_factory: ClientFactory,
               rate: Mapping[str, float] | None) -> dict[str, Any]:
    include_concerns = bool(getattr(args, "include_concerns", False))
    sql, params = select_sql(table_exists=store.table_exists(), limit=args.limit,
                             states=_states(getattr(args, "state", None)), include_concerns=include_concerns)
    jobs = prepare(store.fetch(sql, params), include_concerns=include_concerns)
    est_tokens = sum(estimate_tokens(state, q) for _, state, q, _ in jobs)
    est_cost = cost_usd(est_tokens, rate) if rate else None
    summary: dict[str, Any] = {"selected": len(jobs), "screened": 0, "failed": 0, "input_tokens": 0, "spent_usd": 0.0,
                               "left": 0, "stopped_by_cap": False, "estimated_input_tokens": est_tokens,
                               "estimated_cost_usd": est_cost,
                               "side_questions": sum(1 for _, _, q, _ in jobs if SIDE_KEY in q),
                               "vote_questions": sum(len(k) for _, _, _, k in jobs)}
    logger.info("{:,} comments to read ({:,} side questions, {:,} vote questions; questions {}); ~{:,} input tokens, "
                "about {}", len(jobs), summary["side_questions"], summary["vote_questions"], QUESTION_VERSION,
                est_tokens, f"${est_cost:,.4f}" if est_cost is not None else "no price on file")
    if args.dry_run:
        logger.success("Dry run: nothing sent, nothing written.")
        return summary
    if rate is None:
        raise SystemExit("No sourced Jev price in llm/usage/prices.yaml: refusing to run without a cost bound")
    if not jobs:
        logger.success("Nothing to read.")
        return summary

    store.ensure_table()
    spent = 0.0
    with client_factory(args.model or None) as client:
        for i, (row, state, questions, keys) in enumerate(jobs):
            projected = cost_usd(estimate_tokens(state, questions), rate)
            if spent + projected > args.max_usd:
                summary["left"] = len(jobs) - i
                summary["stopped_by_cap"] = True
                logger.warning("Stopping before the ${:.2f} cap: {:,} comments left", args.max_usd, summary["left"])
                break
            cid = str(row["openpublica_meeting_comment_id"])
            try:
                out = ask(client, cid, state, questions, keys)
            except JevError as exc:
                summary["failed"] += 1
                logger.warning("{}: {}", cid, exc)
                if exc.status_code in STOP_STATUSES:
                    summary["left"] = len(jobs) - i - 1
                    logger.error("Stopping cleanly: {}", exc)
                    break
                continue
            tokens = out["input_tokens"] if out["input_tokens"] is not None else estimate_tokens(state, questions)
            summary["input_tokens"] += tokens
            spent += cost_usd(tokens, rate)
            store.save(out)
            summary["screened"] += 1
            if summary["screened"] % 500 == 0:
                logger.info("{:,} read, about ${:.4f}", summary["screened"], spent)
    summary["spent_usd"] = spent
    logger.success("Read {:,}, failed {:,}, {:,} input tokens, about ${:.4f}",
                   summary["screened"], summary["failed"], summary["input_tokens"], spent)
    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Read Open Publica public comments with Jev: side and vote (#2779)")
    p.add_argument("--limit", type=int, default=200_000)
    p.add_argument("--max-usd", type=float, default=1.00, help="stop before a call that would pass this spend")
    p.add_argument("--dry-run", action="store_true", help="count and estimate; no client, no writes")
    p.add_argument("--model", default="")
    p.add_argument("--dsn", "--database-url", dest="dsn", default="")
    p.add_argument("--state", action="append", default=[], help="state code(s), repeatable or comma-separated (#2991)")
    p.add_argument("--include-concerns", action="store_true",
                   help="also read comments the rules called concerns_only, and re-read earlier Jev readings under an "
                        "older question version, so asked_question is told apart (#2991)")
    return p


def _states(values: Sequence[str] | None) -> list[str]:
    return [s.strip().upper() for v in (values or []) for s in str(v).split(",") if s.strip()]


def main(argv: Sequence[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    args = build_parser().parse_args(argv)
    store = PgStore(_database_url(args.dsn))

    def factory(model: str | None = None) -> JevClient:
        return JevClient(model=model)

    try:
        run_screen(args, store=store, client_factory=factory, rate=load_rate())
    except JevError as exc:
        logger.error("{}", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
