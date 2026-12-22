"""Classify public-safety news headlines with Jev, storing structured rationale signals (#5009).

Jev (POST /v1/systemone) returns typed answers (``choice``, ``noul``, ``score``) with calibrated probabilities and
confidence rather than free-text prose. So each row in ``bronze.bronze_public_safety_news_jev`` stores both the chosen
topic and the structured rationalization behind it:

- ``public_safety_topic`` (choice + confidence + per-label probabilities): one of the curated public-safety slugs
  (``violent-crime``, ``theft-and-break-ins``, ``youth-crime``, ``police-staffing``, ``fire-and-ems``, ``guns``,
  ``license-plate-readers``) or ``other``.
- ``is_serious_public_safety_p`` (noul): probability the item is a serious violent crime, major fire, or major
  emergency/safety matter.
- ``is_policy_or_budget_p`` (noul): probability it reports a government policy, budget, staffing, contract, or vote.
- ``severity_score`` (score, 0–3): rubric level from "not public safety" to "serious crime, major fire, or emergency".

When a source supplies tags/subjects (for example archive.org ``subject`` / ``collection`` metadata), ``build_state``
passes them to Jev alongside the headline and publisher, and ``source_tags`` preserves them on the row.

Nothing is classified twice. Dry run is the default: pass ``--apply`` to send requests and write rows.

Usage::

    python -m llm.typesafe.classify_public_safety_news --limit 500
    python -m llm.typesafe.classify_public_safety_news --limit 500 --apply --max-usd 0.25
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from loguru import logger

from llm.typesafe.client import JevClient, JevError, choice, noul, score
from llm.usage.calls import llm_call_context

TABLE = "bronze.bronze_public_safety_news_jev"
SOURCE_TABLE = "bronze.bronze_news_item"

TOPIC_CRITERIA: dict[str, str] = {
    "violent-crime": "Violent crime, homicide, aggravated assault, armed robbery, carjacking, or violent crime trends.",
    "theft-and-break-ins": "Burglary, break-ins, auto theft, shoplifting, organized retail theft, or property crime.",
    "youth-crime": "Juvenile crime, youth violence, juvenile detention/curfews, or gang activity involving youth.",
    "police-staffing": "Police budget, staffing, recruitment, vacancies, overtime, contracts, union, or department funding.",
    "fire-and-ems": "Fire department, fires, EMS, ambulance response, fire staffing, stations, or ISO ratings.",
    "guns": "Firearms, gun violence, gun laws/ordinances, gun ranges/stores, or ShotSpotter.",
    "license-plate-readers": "Automated license plate readers (ALPR), Flock cameras, or police surveillance cameras.",
    "other": "Not primarily about any of the public-safety topics above.",
}

SEVERITY_LEVELS: list[str] = [
    "0 - Not about public safety, police, fire, EMS, or crime.",
    "1 - Routine public-safety policy, budget, staffing, equipment, or community program.",
    "2 - Notable safety incident, fire, crime trend, or recurring property-crime report.",
    "3 - Serious violent crime, major fire, fatal/mass emergency, or urgent public-safety threat.",
]

QUESTIONS: dict[str, dict[str, Any]] = {
    "public_safety_topic": choice(
        "Which single public-safety topic best fits this headline and any provided tags? Pick 'other' if none fits.",
        TOPIC_CRITERIA,
    ),
    "is_serious_public_safety": noul(
        "The item involves a serious crime, violent incident, major fire, or major emergency/public-safety threat "
        "(not merely a routine meeting, minor infraction, or unrelated news)."
    ),
    "is_policy_or_budget": noul(
        "The item is about a local government policy, ordinance, budget, staffing, contract, or official vote "
        "related to police, fire, EMS, or public safety."
    ),
    "severity_score": score(
        "Rate the public-safety seriousness of this item from 0 to 3.",
        SEVERITY_LEVELS,
    ),
}


def question_version(questions: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(questions, sort_keys=True).encode()).hexdigest()[:12]


QUESTION_VERSION = question_version(QUESTIONS)

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    news_item_id                 text PRIMARY KEY,
    question_version             text NOT NULL,
    model                        text,
    public_safety_topic          text,
    topic_confidence             double precision,
    topic_probabilities          jsonb,
    is_serious_public_safety_p   double precision,
    is_policy_or_budget_p        double precision,
    severity_score               double precision,
    source_tags                  text[],
    classified_at                timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (
    news_item_id, question_version, model, public_safety_topic, topic_confidence, topic_probabilities,
    is_serious_public_safety_p, is_policy_or_budget_p, severity_score, source_tags, classified_at
)
VALUES (
    %(news_item_id)s, %(question_version)s, %(model)s, %(public_safety_topic)s, %(topic_confidence)s,
    %(topic_probabilities)s::jsonb, %(is_serious_public_safety_p)s, %(is_policy_or_budget_p)s,
    %(severity_score)s, %(source_tags)s, %(classified_at)s
)
ON CONFLICT (news_item_id) DO UPDATE SET
    question_version = EXCLUDED.question_version,
    model = EXCLUDED.model,
    public_safety_topic = EXCLUDED.public_safety_topic,
    topic_confidence = EXCLUDED.topic_confidence,
    topic_probabilities = EXCLUDED.topic_probabilities,
    is_serious_public_safety_p = EXCLUDED.is_serious_public_safety_p,
    is_policy_or_budget_p = EXCLUDED.is_policy_or_budget_p,
    severity_score = EXCLUDED.severity_score,
    source_tags = EXCLUDED.source_tags,
    classified_at = EXCLUDED.classified_at
"""

QUESTION_TOKENS = 620
STOP_STATUSES = (401, 402, 403)

Store = Any
ClientFactory = Callable[[str | None], Any]


def clean_tags(tags: Sequence[str] | None) -> list[str]:
    """Deduplicate and trim source tags (e.g. archive.org subjects/collections)."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in tags or ():
        t = str(raw).strip()
        key = t.lower()
        if t and key not in seen:
            seen.add(key)
            out.append(t)
    return out


def build_state(title: str | None, publisher: str | None, tags: Sequence[str] | None = None) -> str:
    """What Jev reads: headline, publisher, and optional source tags (e.g. archive.org subjects)."""
    if not (title and str(title).strip()):
        return ""
    parts = [str(title).strip()]
    if publisher and str(publisher).strip():
        parts.append(str(publisher).strip())
    cleaned = clean_tags(tags)
    if cleaned:
        parts.append("Tags: " + ", ".join(cleaned))
    return "\n".join(parts)


def estimate_tokens(state: str) -> int:
    return len(state) // 4 + QUESTION_TOKENS


def cost_usd(tokens: int, rate: Mapping[str, float]) -> float:
    return tokens * rate["input_usd_per_1m"] / 1_000_000


def load_rate() -> dict[str, Any] | None:
    from llm.usage.prices import load_prices, model_price

    return model_price("jev-", "interactive", load_prices())


def select_sql(*, limit: int, table_exists: bool = True) -> tuple[str, list[Any]]:
    """Unclassified news items, newest first."""
    where = ["NULLIF(TRIM(n.title), '') IS NOT NULL"]
    if table_exists:
        where.append(f"NOT EXISTS (SELECT 1 FROM {TABLE} s WHERE s.news_item_id = n.news_item_id)")
    sql = f"""
        SELECT n.news_item_id, n.title, n.publisher
        FROM {SOURCE_TABLE} n
        WHERE {" AND ".join(where)}
        ORDER BY n.first_seen_at DESC, n.news_item_id
        LIMIT %s
    """
    return sql, [limit]


def ask(
    client: Any,
    news_item_id: str,
    state: str,
    source_tags: Sequence[str] | None = None,
) -> dict[str, Any]:
    """One Jev call for one headline; returns the bronze row plus input_tokens."""
    with llm_call_context(stage="jev_public_safety_news_classify"):
        resp = client.system_one(state=state, questions=QUESTIONS)
    topic = resp.answers.get("public_safety_topic")
    serious = resp.answers.get("is_serious_public_safety")
    policy = resp.answers.get("is_policy_or_budget")
    sev = resp.answers.get("severity_score")
    return {
        "news_item_id": news_item_id,
        "question_version": QUESTION_VERSION,
        "model": resp.model or getattr(client, "model", None),
        "public_safety_topic": topic.choice if topic is not None else None,
        "topic_confidence": topic.confidence if topic is not None else None,
        "topic_probabilities": json.dumps(topic.probabilities, sort_keys=True) if topic is not None else None,
        "is_serious_public_safety_p": serious.noul if serious is not None else None,
        "is_policy_or_budget_p": policy.noul if policy is not None else None,
        "severity_score": sev.score if sev is not None else None,
        "source_tags": clean_tags(source_tags),
        "classified_at": datetime.now(UTC),
        "input_tokens": resp.input_tokens,
    }


def run_classify(
    args: argparse.Namespace,
    *,
    store: Store,
    client_factory: ClientFactory,
    rate: Mapping[str, float] | None,
) -> dict[str, Any]:
    """Select unclassified headlines, estimate cost, and only call Jev when ``--apply`` is passed."""
    sql, params = select_sql(limit=args.limit, table_exists=store.table_exists())
    rows = [r for r in store.fetch(sql, params) if build_state(r.get("title"), r.get("publisher"), r.get("tags"))]
    states = [build_state(r["title"], r.get("publisher"), r.get("tags")) for r in rows]
    est_tokens = sum(estimate_tokens(s) for s in states)
    est_cost = cost_usd(est_tokens, rate) if rate else None
    summary: dict[str, Any] = {
        "selected": len(rows),
        "classified": 0,
        "failed": 0,
        "input_tokens": 0,
        "spent_usd": 0.0,
        "stopped_by_cap": False,
        "estimated_input_tokens": est_tokens,
        "estimated_cost_usd": est_cost,
    }
    cost_text = f"${est_cost:,.4f}" if est_cost is not None else "no price on file"
    logger.info(
        "{:,} stories selected (questions {}); ~{:,} input tokens, about {}",
        len(rows),
        QUESTION_VERSION,
        est_tokens,
        cost_text,
    )
    if not args.apply or not rows:
        if not args.apply:
            logger.info("Dry run only: pass --apply (and optionally --max-usd) to call Jev.")
        return summary

    store.ensure_table()
    with client_factory(args.model) as client:
        for row, state in zip(rows, states, strict=True):
            if args.max_usd is not None and summary["spent_usd"] >= args.max_usd:
                summary["stopped_by_cap"] = True
                logger.warning("Stopped at --max-usd ${:.4f}", args.max_usd)
                break
            try:
                result = ask(client, row["news_item_id"], state, row.get("tags"))
            except JevError as exc:
                summary["failed"] += 1
                logger.warning("Jev error on {}: {}", row["news_item_id"], exc)
                if exc.status_code in STOP_STATUSES:
                    raise
                continue
            tokens = result.pop("input_tokens", None) or 0
            store.save(result)
            summary["classified"] += 1
            summary["input_tokens"] += tokens
            if rate:
                summary["spent_usd"] += cost_usd(tokens, rate)
    return summary


class PgStore:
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
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(UPSERT_SQL, row)
            conn.commit()
        finally:
            conn.close()


def _parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Classify public-safety news headlines with Jev.")
    p.add_argument("--limit", type=int, default=500, help="Maximum unclassified headlines to select.")
    p.add_argument("--apply", action="store_true", help="Call Jev and write rows (default is dry run).")
    p.add_argument("--max-usd", type=float, default=None, help="Stop once estimated spend reaches this amount.")
    p.add_argument("--model", type=str, default=None, help="Optional Jev model override.")
    p.add_argument("--database-url", type=str, default="", help="Optional Postgres DSN override.")
    return p.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    from llm.typesafe.screen_transcripts import _database_url

    args = _parse_args(argv)
    store = PgStore(_database_url(args.database_url))
    rate = load_rate()
    summary = run_classify(
        args,
        store=store,
        client_factory=lambda model: JevClient(model=model) if model else JevClient(),
        rate=rate,
    )
    logger.info("Summary: {}", json.dumps(summary, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
