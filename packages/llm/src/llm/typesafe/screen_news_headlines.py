"""Screen news headlines with Jev: is the story about a local government action? (#1803)

Jev reads the headline and the outlet's name, nothing else (never the URL, never article text), and answers one
yes/no question (a Noul). The answer lands in ``bronze.bronze_news_item_screen_jev``, one row per story.

Nothing is screened twice. The default selection leaves out every story that has a stored answer of ANY question
wording, so rewording the question never spends by itself. Applying a new wording to stories already screened is a
separate, person-run mode (``--apply-new-wording``) that prints the count and the cost first and sends nothing
without ``--yes``.

The question is about what a government body did, never about a person. Before a run at scale, check it against
hand-labelled headlines (``--gold``); the gold file holds labels and title hashes but no headline text.

Usage::

    python -m llm.typesafe.screen_news_headlines --limit 2000 --dry-run
    python -m llm.typesafe.screen_news_headlines --gold
    python -m llm.typesafe.screen_news_headlines --limit 50 --max-usd 0.10
    python -m llm.typesafe.screen_news_headlines --apply-new-wording            # count and cost only
    python -m llm.typesafe.screen_news_headlines --apply-new-wording --yes
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.typesafe.client import JevClient, JevError, noul
from llm.usage.calls import llm_call_context

TABLE = "bronze.bronze_news_item_screen_jev"
SOURCE_TABLE = "bronze.bronze_news_item"
QUESTION_KEY = "is_local_government_action"

QUESTIONS: dict[str, dict[str, Any]] = {
    QUESTION_KEY: noul(
        "The headline reports a local government body (a city or town council, county commission or board, "
        "township board, planning or zoning board, school board, or a similar local body, or its officials "
        "acting for it) considering, proposing, voting on, adopting, rejecting, delaying or holding a hearing, "
        "meeting or forum about a policy, ordinance, permit, zoning matter, budget or project. A crime report, "
        "an arrest, a court case between private parties, state or federal action, a company announcement and "
        "general commentary are not this."
    ),
}


def question_version(questions: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(questions, sort_keys=True).encode()).hexdigest()[:12]


QUESTION_VERSION = question_version(QUESTIONS)

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    news_item_id                  text PRIMARY KEY,
    question_version              text NOT NULL,
    model                         text,
    is_local_government_action_p  double precision,
    screened_at                   timestamptz NOT NULL DEFAULT now()
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (news_item_id, question_version, model, is_local_government_action_p, screened_at)
VALUES (%(news_item_id)s, %(question_version)s, %(model)s, %(is_local_government_action_p)s, %(screened_at)s)
ON CONFLICT (news_item_id) DO UPDATE SET
    question_version = EXCLUDED.question_version,
    model = EXCLUDED.model,
    is_local_government_action_p = EXCLUDED.is_local_government_action_p,
    screened_at = EXCLUDED.screened_at
"""

GOLD_DIR = Path(__file__).with_name("gold")
GOLD_FILE = GOLD_DIR / "news_headline_gold.json"
RESULTS_FILE = GOLD_DIR / "news_headline_gold_results.json"
PASS_ACCURACY = 0.85
STOP_STATUSES = (401, 402, 403)

Store = Any  # fetch(sql, params) -> list[dict]; save(row); ensure_table(); table_exists()
ClientFactory = Callable[[str | None], Any]


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_state(title: str | None, publisher: str | None) -> str:
    """What Jev reads: the headline, then the outlet's name. No URL, no article text."""
    parts = [str(p).strip() for p in (title, publisher) if p and str(p).strip()]
    if not (title and str(title).strip()):
        return ""
    return "\n".join(parts)


# Jev counts the question as input on every call, and it outweighs a headline many times over. Measured on the first
# full run (December 4, 2026, 1,855 headlines): 394 input tokens a call, about 20 of them the headline.
QUESTION_TOKENS = 370


def estimate_tokens(state: str) -> int:
    """About four characters a token (as ``screen_video_meta --dry-run`` estimates), question included."""
    return len(state) // 4 + QUESTION_TOKENS


def cost_usd(tokens: int, rate: Mapping[str, float]) -> float:
    return tokens * rate["input_usd_per_1m"] / 1_000_000


def load_rate() -> dict[str, Any] | None:
    from llm.usage.prices import load_prices, model_price

    return model_price("jev-", "interactive", load_prices())


def select_sql(*, apply_new_wording: bool, limit: int, table_exists: bool = True) -> tuple[str, list[Any]]:
    """Stories with a headline, newest first. Default: only stories with no stored answer of any wording.
    ``apply_new_wording``: only stories whose stored answer is of a different wording."""
    where = ["NULLIF(TRIM(n.title), '') IS NOT NULL"]
    params: list[Any] = []
    if apply_new_wording:
        where.append(f"EXISTS (SELECT 1 FROM {TABLE} s WHERE s.news_item_id = n.news_item_id "
                     "AND s.question_version <> %s)")
        params.append(QUESTION_VERSION)
    elif table_exists:
        where.append(f"NOT EXISTS (SELECT 1 FROM {TABLE} s WHERE s.news_item_id = n.news_item_id)")
    sql = f"""
        SELECT n.news_item_id, n.title, n.publisher
        FROM {SOURCE_TABLE} n
        WHERE {" AND ".join(where)}
        ORDER BY n.first_seen_at DESC, n.news_item_id
        LIMIT %s
    """
    params.append(limit)
    return sql, params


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
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(UPSERT_SQL, row)
            conn.commit()
        finally:
            conn.close()


def _database_url(explicit: str) -> str:
    from llm.typesafe.screen_transcripts import _database_url as resolve

    return resolve(explicit)


def ask(client: Any, news_item_id: str, state: str) -> dict[str, Any]:
    """One Jev call for one headline; returns the bronze row's fields plus the token count."""
    with llm_call_context(stage="jev_news_headline_screen"):
        resp = client.system_one(state=state, questions=QUESTIONS)
    answer = resp.answers.get(QUESTION_KEY)
    return {
        "news_item_id": news_item_id,
        "question_version": QUESTION_VERSION,
        "model": resp.model or getattr(client, "model", None),
        "is_local_government_action_p": answer.noul if answer is not None else None,
        "screened_at": datetime.now(UTC),
        "input_tokens": resp.input_tokens,
    }


def run_screen(args: argparse.Namespace, *, store: Store, client_factory: ClientFactory,
               rate: Mapping[str, float] | None) -> dict[str, Any]:
    """Select, then (unless dry run or an unconfirmed new wording) send each story and store the answer."""
    apply_mode = bool(args.apply_new_wording)
    sql, params = select_sql(apply_new_wording=apply_mode, limit=args.limit, table_exists=store.table_exists())
    rows = [r for r in store.fetch(sql, params) if build_state(r.get("title"), r.get("publisher"))]
    states = [build_state(r["title"], r.get("publisher")) for r in rows]
    est_tokens = sum(estimate_tokens(s) for s in states)
    est_cost = cost_usd(est_tokens, rate) if rate else None
    summary: dict[str, Any] = {"selected": len(rows), "screened": 0, "failed": 0, "input_tokens": 0,
                               "spent_usd": 0.0, "left": 0, "stopped_by_cap": False,
                               "estimated_input_tokens": est_tokens, "estimated_cost_usd": est_cost}
    cost_text = f"${est_cost:,.4f}" if est_cost is not None else "no price on file"
    logger.info("{:,} stories selected (questions {}); ~{:,} input tokens, about {}",
                len(rows), QUESTION_VERSION, est_tokens, cost_text)

    if args.dry_run:
        logger.success("Dry run: nothing sent, nothing written.")
        return summary
    if apply_mode and not args.yes:
        logger.warning("--apply-new-wording would send {:,} stories for about {}. Nothing sent: add --yes.",
                       len(rows), cost_text)
        return summary
    if rate is None:
        raise SystemExit("No sourced Jev price in llm/usage/prices.yaml: refusing to run without a cost bound")
    if not rows:
        logger.success("Nothing to screen.")
        return summary

    store.ensure_table()
    spent = 0.0
    with client_factory(args.model or None) as client:
        for i, (row, state) in enumerate(zip(rows, states, strict=True)):
            projected = cost_usd(estimate_tokens(state), rate)
            if spent + projected > args.max_usd:
                summary["left"] = len(rows) - i
                summary["stopped_by_cap"] = True
                logger.warning("Stopping before the ${:.2f} cap: {:,} stories left", args.max_usd, summary["left"])
                break
            try:
                out = ask(client, row["news_item_id"], state)
            except JevError as exc:
                summary["failed"] += 1
                logger.warning("{}: {}", row["news_item_id"], exc)
                if exc.status_code in STOP_STATUSES:
                    summary["left"] = len(rows) - i - 1
                    logger.error("Stopping cleanly: {}", exc)
                    break
                continue
            tokens = out.pop("input_tokens")
            tokens = tokens if tokens is not None else estimate_tokens(state)
            summary["input_tokens"] += tokens
            spent += cost_usd(tokens, rate)
            store.save(out)
            summary["screened"] += 1
    summary["spent_usd"] = spent
    logger.success("Screened {:,}, failed {:,}, {:,} input tokens, about ${:.4f}",
                   summary["screened"], summary["failed"], summary["input_tokens"], spent)
    return summary


# --- known-answer check -------------------------------------------------------------------------------------------

def agreement(labels: Mapping[str, bool], results: Mapping[str, float], threshold: float = 0.5) -> dict[str, Any]:
    """Jev says yes when ``p >= threshold``. ``false_yes``: it said yes, the label is no; ``false_no``: the reverse."""
    n = correct = false_yes = false_no = 0
    for key, label in labels.items():
        if key not in results:
            continue
        said = results[key] >= threshold
        n += 1
        correct += int(said == label)
        false_yes += int(said and not label)
        false_no += int(not said and label)
    return {"n": n, "accuracy": round(correct / n, 3) if n else None, "false_yes": false_yes, "false_no": false_no}


def gold_verdict(result: Mapping[str, Any]) -> str:
    acc = result.get("accuracy")
    ok = bool(result.get("n")) and acc is not None and acc >= PASS_ACCURACY
    return f"{'PASS' if ok else 'FAIL'}: accuracy {acc} on {result.get('n')} headlines (need {PASS_ACCURACY})"


def load_gold(path: Path = GOLD_FILE) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_results(path: Path = RESULTS_FILE) -> dict[str, float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {i["news_item_id"]: float(i["p"]) for i in data["items"] if i.get("p") is not None}


def run_gold(args: argparse.Namespace, *, store: Store, client_factory: ClientFactory,
             gold_file: Path = GOLD_FILE, results_file: Path = RESULTS_FILE) -> dict[str, Any]:
    """Send the gold headlines to Jev and write the answers to ``results_file``. Nothing goes to bronze."""
    items = load_gold(gold_file)
    ids = [i["news_item_id"] for i in items]
    found = {r["news_item_id"]: r for r in store.fetch(
        f"SELECT news_item_id, title, publisher FROM {SOURCE_TABLE} WHERE news_item_id = ANY(%s)", [ids])}
    states: dict[str, str] = {}
    for it in items:
        row = found.get(it["news_item_id"])
        if row is None or sha(row.get("title") or "") != it["title_sha256"]:
            raise SystemExit(f"Gold headline {it['news_item_id']} is missing or its title changed; "
                             "nothing was sent. Relabel it or drop it from the gold file.")
        states[it["news_item_id"]] = build_state(row["title"], row.get("publisher"))
    answers: list[dict[str, Any]] = []
    model = ""
    with client_factory(args.model or None) as client:
        for it in items:
            out = ask(client, it["news_item_id"], states[it["news_item_id"]])
            model = out["model"] or model
            answers.append({"news_item_id": it["news_item_id"], "p": out["is_local_government_action_p"]})
    results_file.write_text(json.dumps({
        "question_version": QUESTION_VERSION, "model": model,
        "run_date": datetime.now(UTC).date().isoformat(), "items": answers}, indent=1) + "\n", encoding="utf-8")
    result = agreement({i["news_item_id"]: bool(i["label"]) for i in items},
                       {a["news_item_id"]: a["p"] for a in answers if a["p"] is not None})
    logger.success("Gold run written to {}", results_file.name)
    print(json.dumps(result, indent=1))
    print(gold_verdict(result))
    return result


# --- CLI ----------------------------------------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Screen news headlines with Jev: a local government action?")
    p.add_argument("--limit", type=int, default=2000)
    p.add_argument("--max-usd", type=float, default=1.00, help="stop before a call that would pass this spend")
    p.add_argument("--dry-run", action="store_true", help="count and estimate; no client, no writes")
    p.add_argument("--apply-new-wording", action="store_true",
                   help="select stories screened under another wording; prints count and cost, sends only with --yes")
    p.add_argument("--yes", action="store_true", help="confirm --apply-new-wording")
    p.add_argument("--gold", action="store_true", help="score the hand-labelled gold headlines; no bronze writes")
    p.add_argument("--model", default="")
    p.add_argument("--dsn", "--database-url", dest="dsn", default="")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    from dotenv import load_dotenv

    load_dotenv()
    args = build_parser().parse_args(argv)
    store = PgStore(_database_url(args.dsn))

    def factory(model: str | None = None) -> JevClient:
        return JevClient(model=model)

    try:
        if args.gold:
            run_gold(args, store=store, client_factory=factory)
        else:
            run_screen(args, store=store, client_factory=factory, rate=load_rate())
    except JevError as exc:
        logger.error("{}", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
