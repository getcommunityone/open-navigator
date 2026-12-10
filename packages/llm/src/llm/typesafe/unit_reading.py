"""Jev reads each reading unit of a state's meetings on a topic (#3006, #3025): who speaks, their side, a question.

The units come from ``ingestion.meetings.reading_units`` (``bronze.bronze_meeting_reading_unit``). Jev is a classifier:
it returns probabilities only, never text. One request per unit asks:

``who``       the main speaker: a member of the public, a member of the body, staff or an applicant, procedure, or
              several people with no main speaker.
``side``      the speaker's side on data centers being built or allowed here: for, against, concerns only, no position,
              or not about data centers.
``asks``      the probability that the speaker asks the body or staff a real question.
``on_topic``  the probability that the unit is about data center facilities at all (not software called "Datacenter",
              an IT room or a records office).

The wording above is the data center topic's. Every other topic has its own ``side`` and ``on_topic`` wording
(:data:`TOPICS`) and so its own question version; ``who`` and ``asks`` are the same for every topic.

A window (a passage with no speaker turn) is asked ``on_topic`` only: it can say that a meeting discussed data
centers, and never who spoke, on which side, or whether a question was asked.

Each reading is keyed by the video, the unit's start, the hash of the exact text sent, the question version and the
model, so a unit rebuilt with the same words keeps its reading and a unit whose words change is read again.

Never sent: a unit that may be a minor's, and any unit of a school board or student meeting (the unit builder
leaves those meetings out and marks those units not readable).

Cost. Jev bills input tokens only. ``--dry-run`` prints the units to read and a token estimate. ``--max-usd`` is a
hard cap that includes everything this stage has already spent (``bronze.bronze_llm_call``) and counts every request
as if each attempt were billed, an answered request's possible earlier attempts included: the run stops before a
batch that could pass the cap. So a run with no retries stops at about half the cap; set the cap with that in mind.

    python -m llm.typesafe.unit_reading --state AL --dry-run
    python -m llm.typesafe.unit_reading --state AL --unit-ids-file labelled_units.txt --max-usd 2.00
    python -m llm.typesafe.unit_reading --state AL --topic short-term-rentals --dry-run
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from loguru import logger

from llm.typesafe.client import JevClient, JevError, JevResponse, choice, noul
from llm.usage.calls import llm_call_context

STAGE = "jev_unit_reading"
TABLE = "bronze.bronze_meeting_unit_reading_jev"
UNIT_TABLE = "bronze.bronze_meeting_reading_unit"
TOPIC_SLUG = "data-centers"
STOP_STATUSES = frozenset({401, 402, 403})
MAX_ATTEMPTS = 2
#: An upper estimate: Jev's tokenizer gives about 4 characters a token on captions, and the questions add a fixed part.
CHARS_PER_TOKEN = 3.0
QUESTION_TOKENS = 700

_FRAME = (
    "This is part of a local government meeting, from automatic captions or a written summary of it. CONTEXT BEFORE "
    "is what was said just before the SEGMENT and only helps tell who is speaking. "
)

QUESTIONS: dict[str, dict[str, Any]] = {
    "who": choice(
        _FRAME + "Who is the main speaker of the SEGMENT?",
        {
            "public": "A member of the public giving comment: a resident, business owner, advocate or other outside "
            "person addressing the body.",
            "official": "A member of the body (council member, commissioner, board member, mayor, chair) speaking, "
            "debating, moving or voting.",
            "staff_or_applicant": "Government staff, a consultant, or an applicant, developer or company "
            "representative presenting or answering.",
            "procedure": "Roll call, a vote, agenda reading, calling the next speaker, rules or other procedure, with "
            "no one giving their view.",
            "several_speakers": "Several people speak in turn and no one of them is the main speaker.",
        },
    ),
    "side": choice(
        _FRAME + "Which side does the main speaker of the SEGMENT take on data centers being built, allowed or "
        "expanded in this community (a data center project, rezoning, incentive, ordinance or moratorium)?",
        {
            "for": "They want a data center project approved, allowed, funded or built, or argue against restricting "
            "data centers.",
            "against": "They want data centers stopped, denied, paused or more tightly restricted: a moratorium, "
            "stricter rules, bigger setbacks, more hearings or more safeguards before one goes ahead, or they warn of "
            "the harms and urge the body not to proceed.",
            "concerns_only": "They raise concerns or problems about data centers without asking the body to stop, "
            "deny, pause or restrict anything.",
            "no_position": "They talk about data centers without a side or a concern: information, a description, "
            "procedure, or only a question.",
            "off_topic": "The SEGMENT is not about data centers.",
        },
    ),
    "asks": noul(
        "In the SEGMENT, the speaker asks the body or staff a real question they want answered (not a rhetorical "
        "question, and not a member of the body asking for a motion or a vote)."
    ),
    "on_topic": noul(
        "The SEGMENT is about data center facilities (buildings that house computer servers, such as a hyperscale or "
        "AI data center): one being proposed, built, zoned, regulated, taxed, paused or operated. It is not only about "
        "software or a licence named Datacenter, a government's own server room or IT equipment, or a records office."
    ),
}
WINDOW_QUESTIONS = ("on_topic",)


@dataclass(frozen=True)
class TopicQuestions:
    """One topic's own wording: what "for" and "against" mean for it, and what counts as being about it."""

    #: Completes "Which side does the main speaker of the SEGMENT take on ...?"
    subject: str
    side_for: str
    side_against: str
    concerns_only: str
    #: The topic as a noun phrase, for the answers every topic shares ("They talk about ... without a side").
    name: str
    on_topic: str


#: Topics read besides data centers (#3025). A topic is "for" or "against" one kind of action, named in ``subject``.
#: A speaker who only describes a problem, or asks for something else, is ``concerns_only``: never a side.
TOPICS: dict[str, TopicQuestions] = {
    "short-term-rentals": TopicQuestions(
        subject="short-term rentals (homes or rooms rented to visitors for short stays, such as Airbnb or Vrbo) being "
        "allowed in this community (a short-term rental permit, licence, ordinance, cap, ban or moratorium)",
        side_for="They want short-term rentals allowed: a short-term rental permit or application approved, or they "
        "argue against restricting, capping or banning them.",
        side_against="They want short-term rentals stopped, denied, capped or more tightly restricted: a permit "
        "denied, a moratorium, a cap, a ban in a zone or stricter operating rules, or they describe the harms and urge "
        "the body to act against them.",
        concerns_only="They raise concerns or problems about short-term rentals without asking the body to deny, cap "
        "or restrict anything.",
        name="short-term rentals",
        on_topic="The SEGMENT is about short-term rentals: homes or rooms rented to visitors for short stays (such "
        "as Airbnb or Vrbo) being permitted, licensed, regulated, taxed, capped or banned, or a named short-term "
        "rental application. It is not only about long-term rentals, hotels, or a passing mention in a list.",
    ),
    "license-plate-readers": TopicQuestions(
        subject="automated license plate reader cameras (such as Flock cameras) being bought, kept or expanded in "
        "this community (a purchase, contract, renewal, expansion, limits on their data, or their removal)",
        side_for="They want license plate readers bought, renewed, kept or expanded, or they argue against removing "
        "or limiting them.",
        side_against="They want license plate readers removed, not bought, not renewed or paused, or they warn of the "
        "harms (surveillance, privacy, how the data is shared) and urge the body not to proceed.",
        concerns_only="They raise concerns about license plate readers, or ask for limits on how the data is kept or "
        "shared, without asking the body to remove, refuse or pause the readers.",
        name="license plate readers",
        on_topic="The SEGMENT is about automated license plate reader cameras (such as Flock Safety cameras) used by "
        "police or a government: buying, renewing, placing, using, limiting or removing them, or their data. It is not "
        "only about other security cameras, body cameras, red light or speed cameras, or a flock of birds.",
    ),
    "homelessness-and-shelters": TopicQuestions(
        subject="shelter, housing or services for people who are homeless being funded, opened or kept in this "
        "community (a shelter, warming center, supportive housing, outreach, or a proposed site for one)",
        side_for="They want shelter, housing or services for homeless people funded, opened, kept or expanded, or a "
        "proposed site for one approved.",
        side_against="They want a shelter, housing or service for homeless people stopped, denied, moved somewhere "
        "else, cut or not funded.",
        concerns_only="They raise concerns or problems about homelessness, or ask for enforcement, a camping ban or a "
        "camp to be cleared, without taking a side on a shelter, housing or service.",
        name="homelessness or shelters",
        on_topic="The SEGMENT is about homelessness in this community: people who are homeless or unhoused, a "
        "shelter, warming center, supportive housing, outreach or services for them, an encampment, or rules on public "
        "camping. It is not only a passing mention in a list, homeless animals, or an encampment in a scouting, "
        "history or military sense.",
    ),
    "traffic-safety": TopicQuestions(
        subject="a street safety measure being installed or adopted in this community (a crosswalk, stop sign, "
        "signal, speed hump or other traffic calming, a lower speed limit, a school zone, enforcement, a camera or a "
        "safety plan)",
        side_for="They want a street safety measure installed, adopted or enforced: they ask for one, or support one "
        "that is proposed.",
        side_against="They want a proposed or existing street safety measure stopped, removed or not adopted (for "
        "example no speed humps on their street, no lower speed limit, no cameras).",
        concerns_only="They describe a traffic danger or problem (speeding, crashes, a dangerous crossing) without "
        "asking the body for a measure or opposing one.",
        name="street or traffic safety",
        on_topic="The SEGMENT is about the safety of people on local streets and roads: speeding, crashes, dangerous "
        "crossings, pedestrians or cyclists, or a measure to make a street safer (a crosswalk, stop sign, signal, "
        "speed hump, speed limit, school zone, enforcement, a camera or a safety plan). It is not only about traffic "
        "volume, parking, repaving, or a road project with no safety question.",
    ),
    "access-to-health-care": TopicQuestions(
        subject="a health care service being funded, opened, kept or expanded in this community (a hospital, clinic, "
        "health center, ambulance or emergency medical service, mental health, addiction treatment or dental care, or "
        "health coverage)",
        side_for="They want a health care service funded, opened, kept or expanded, or they want more people to be "
        "able to get care.",
        side_against="They want a health care service or facility stopped, denied, closed, cut or not funded (for "
        "example they oppose a proposed clinic or treatment center at a site, or oppose spending on it).",
        concerns_only="They describe a problem with getting health care (cost, distance, a closure, long waits) "
        "without asking the body to fund, open, deny or close anything.",
        name="access to health care",
        on_topic="The SEGMENT is about people being able to get health care in this community: a hospital, clinic, "
        "health center, emergency medical service, mental health, addiction treatment or dental care, health "
        "coverage, or a decision that adds, funds, moves, cuts or closes such a service. It is not only the health "
        "insurance or benefits of the government's own employees, a health or building inspection, or a passing "
        "mention in a list.",
    ),
    "jobs-and-workforce": TopicQuestions(
        subject="a jobs or workforce measure being funded, approved or expanded in this community (job training, an "
        "apprenticeship, a career or workforce program, a hiring or local-jobs requirement, or a project or incentive "
        "backed for the jobs it would bring)",
        side_for="They want a jobs or workforce measure funded, approved or expanded, or they support a project or "
        "incentive because of the jobs it would bring.",
        side_against="They want a jobs or workforce measure stopped, cut or not funded.",
        concerns_only="They raise concerns about jobs (too few or low-paid jobs, promised jobs that may not come, "
        "layoffs) without asking the body to fund or cut a jobs or workforce measure.",
        name="jobs or the local workforce",
        on_topic="The SEGMENT is about jobs and the local workforce: job training, apprenticeships, career or "
        "technical programs, workforce development, hiring, layoffs or wages in the community, or the jobs a project, "
        "employer or incentive would bring or cost. It is not only the government's own staffing, pay or hiring, a job "
        "title, or a passing use of the word job or work.",
    ),
}


def questions_for(topic_slug: str = TOPIC_SLUG) -> dict[str, dict[str, Any]]:
    """The four questions of a topic. Data centers keep :data:`QUESTIONS` word for word, so their stored readings
    keep their version."""
    if topic_slug == TOPIC_SLUG:
        return QUESTIONS
    if topic_slug not in TOPICS:
        raise SystemExit(f"No unit-reading questions for topic {topic_slug!r}: add it to llm.typesafe.unit_reading.TOPICS")
    t = TOPICS[topic_slug]
    return {
        "who": QUESTIONS["who"],
        "side": choice(
            _FRAME + f"Which side does the main speaker of the SEGMENT take on {t.subject}?",
            {
                "for": t.side_for,
                "against": t.side_against,
                "concerns_only": t.concerns_only,
                "no_position": f"They talk about {t.name} without a side or a concern: information, a description, "
                "procedure, or only a question.",
                "off_topic": f"The SEGMENT is not about {t.name}.",
            },
        ),
        "asks": QUESTIONS["asks"],
        "on_topic": noul(t.on_topic),
    }


def question_version(topic_slug: str = TOPIC_SLUG) -> str:
    return hashlib.sha256(json.dumps(questions_for(topic_slug), sort_keys=True).encode()).hexdigest()[:12]


CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id            text NOT NULL,
    start_key           text NOT NULL,
    sent_text_sha256    text NOT NULL,
    question_version    text NOT NULL,
    model               text NOT NULL,
    reading_unit_id     text NOT NULL,
    unit_kind           text NOT NULL,
    topic_slug          text NOT NULL,
    questions_asked     text[] NOT NULL,
    who                 text,
    who_p               numeric,
    who_probabilities   jsonb,
    side                text,
    side_p              numeric,
    side_probabilities  jsonb,
    asks_question_p     numeric,
    on_topic_p          numeric,
    sent_text_chars     integer NOT NULL,
    input_tokens        integer,
    screened_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, start_key, sent_text_sha256, question_version, model)
);
CREATE INDEX IF NOT EXISTS bronze_meeting_unit_reading_jev_unit_idx ON {TABLE} (reading_unit_id);
"""

UNITS_SQL = f"""
    SELECT u.reading_unit_id, u.video_id, u.unit_kind, u.start_key, u.sent_text_sha256, u.context_before, u.unit_text
    FROM {UNIT_TABLE} u
    WHERE u.topic_slug = %(topic)s AND NOT u.possible_minor
      AND (u.is_readable OR u.unit_kind = 'window')
      AND ((%(ids)s::text[] IS NULL AND u.is_current AND u.state_code = %(state)s)
           OR u.reading_unit_id = ANY(%(ids)s::text[]))
    ORDER BY u.video_id, u.unit_index
"""
SPENT_SQL = "SELECT coalesce(sum(input_token_count), 0) FROM bronze.bronze_llm_call WHERE stage = %s"

MAX_UNIT_CHARS = 8000


@dataclass(frozen=True)
class Job:
    reading_unit_id: str
    video_id: str
    unit_kind: str
    start_key: str
    sent_text_sha256: str
    state: str
    topic_slug: str = TOPIC_SLUG

    @property
    def questions(self) -> dict[str, dict[str, Any]]:
        every = questions_for(self.topic_slug)
        names = WINDOW_QUESTIONS if self.unit_kind == "window" else tuple(every)
        return {name: every[name] for name in names}

    @property
    def est_tokens(self) -> int:
        share = len(self.questions) / len(QUESTIONS)
        return math.ceil(len(self.state) / CHARS_PER_TOKEN + QUESTION_TOKENS * share)


def sent_text(context_before: str, unit_text: str) -> str:
    """The exact text sent for a unit. ``ingestion.meetings.reading_units.Unit.sent_text`` builds the same string, and
    its hash is the unit's ``sent_text_sha256`` (a test keeps the two in step)."""
    return f"CONTEXT BEFORE:\n{context_before}\n\nSEGMENT:\n{unit_text[:MAX_UNIT_CHARS]}"


def build_jobs(
    rows: Sequence[Sequence[Any]], done: set[tuple[str, str, str]], topic_slug: str = TOPIC_SLUG
) -> tuple[list[Job], int]:
    """Jobs still to read, and how many units were skipped because their stored hash no longer matches their text."""
    jobs: list[Job] = []
    mismatched = 0
    for unit_id, video_id, kind, start_key, sha, context, text in rows:
        state = sent_text(context or "", text or "")
        if hashlib.sha256(state.encode("utf-8")).hexdigest() != sha:
            mismatched += 1
            continue
        if (video_id, start_key, sha) in done:
            continue
        jobs.append(Job(unit_id, video_id, kind, start_key, sha, state, topic_slug))
    return jobs, mismatched


def _top(answer: Any) -> tuple[str | None, float | None]:
    if answer is None or not answer.choice:
        return None, None
    p = answer.probabilities.get(answer.choice)
    return answer.choice, (round(float(p), 4) if p is not None else None)


def reading_row(job: Job, resp: JevResponse, version: str) -> tuple[Any, ...]:
    from psycopg2.extras import Json

    a = resp.answers
    who, who_p = _top(a.get("who"))
    side, side_p = _top(a.get("side"))
    asks = a.get("asks").noul if a.get("asks") else None
    on_topic = a.get("on_topic").noul if a.get("on_topic") else None
    return (
        job.video_id, job.start_key, job.sent_text_sha256, version, resp.model or "", job.reading_unit_id,
        job.unit_kind, job.topic_slug, list(job.questions), who, who_p,
        Json(a["who"].probabilities) if a.get("who") else None, side, side_p,
        Json(a["side"].probabilities) if a.get("side") else None,
        round(asks, 4) if asks is not None else None, round(on_topic, 4) if on_topic is not None else None,
        len(job.state), resp.input_tokens,
    )


UPSERT_SQL = f"""
    INSERT INTO {TABLE} (video_id, start_key, sent_text_sha256, question_version, model, reading_unit_id, unit_kind,
        topic_slug, questions_asked, who, who_p, who_probabilities, side, side_p, side_probabilities, asks_question_p,
        on_topic_p, sent_text_chars, input_tokens)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT (video_id, start_key, sent_text_sha256, question_version, model) DO UPDATE SET
        reading_unit_id = excluded.reading_unit_id, who = excluded.who, who_p = excluded.who_p,
        who_probabilities = excluded.who_probabilities, side = excluded.side, side_p = excluded.side_p,
        side_probabilities = excluded.side_probabilities, asks_question_p = excluded.asks_question_p,
        on_topic_p = excluded.on_topic_p, input_tokens = excluded.input_tokens, screened_at = now()
"""


def held_tokens(reported: int | None, estimate: int) -> int:
    """Tokens held against the cap for one answered request: what Jev reported, plus the estimate for every earlier
    attempt the client may have made (it retries inside one call and doesn't say how often). The cap then holds even
    if Jev bills a failed attempt."""
    return (reported or estimate) + estimate * (MAX_ATTEMPTS - 1)


def failed_tokens(estimate: int) -> int:
    """Tokens held against the cap for a request that failed: every attempt, as if each had been billed."""
    return estimate * MAX_ATTEMPTS


def ask(client: JevClient, job: Job) -> JevResponse:
    with llm_call_context(stage=STAGE, video_id=job.video_id):
        return client.system_one(state=job.state, questions=job.questions)


def run(args: argparse.Namespace) -> dict[str, Any]:
    import psycopg2

    from llm.typesafe.screen_transcripts import _database_url
    from llm.usage.prices import load_prices, model_price

    rate = (model_price("jev-", "interactive", load_prices()) or {}).get("input_usd_per_1m")
    if not rate:
        raise SystemExit("No sourced Jev price in llm/usage/prices.yaml: refusing to run without a cost bound")
    topic = args.topic or TOPIC_SLUG
    version = question_version(topic)
    ids = None
    if args.unit_ids_file:
        with open(args.unit_ids_file) as fh:
            ids = [line.strip() for line in fh if line.strip()]
        if not ids:
            raise SystemExit("--unit-ids-file is empty: refusing to fall back to every unit")
    conn = psycopg2.connect(_database_url(args.database_url))
    try:
        with conn.cursor() as cur:
            if not args.dry_run:
                cur.execute(CREATE_SQL)
            cur.execute(UNITS_SQL, {"topic": topic, "state": (args.state or "").upper(), "ids": ids})
            rows = cur.fetchall()
            cur.execute("SELECT to_regclass(%s)", (TABLE,))
            done: set[tuple[str, str, str]] = set()
            if cur.fetchone()[0]:
                # With --model, only that model's readings count as done (a prefix: "jev-1" covers "jev-1.14.0").
                # Without it, a unit read by any model is never sent again.
                cur.execute(
                    f"SELECT video_id, start_key, sent_text_sha256 FROM {TABLE} "
                    "WHERE question_version = %s AND (%s = '' OR model LIKE %s || '%%')",
                    (version, args.model or "", args.model or ""),
                )
                done = {tuple(r) for r in cur.fetchall()}
            cur.execute(SPENT_SQL, (STAGE,))
            spent_tokens = int(cur.fetchone()[0])
            # The usage log reaches the warehouse later, so the readings already stored count too.
            cur.execute("SELECT to_regclass(%s)", (TABLE,))
            if cur.fetchone()[0]:
                cur.execute(f"SELECT coalesce(sum(input_tokens), 0) FROM {TABLE}")
                spent_tokens = max(spent_tokens, int(cur.fetchone()[0]))
        conn.commit()
        jobs, mismatched = build_jobs(rows, done, topic)
        if args.limit:
            jobs = jobs[: args.limit]
        est_tokens = sum(j.est_tokens for j in jobs)
        cap = float(args.max_usd)
        spent = spent_tokens * rate / 1_000_000
        # What the cap is checked against. It runs ahead of ``spent`` (what Jev reported) by every attempt that may
        # have been billed without being reported.
        held = spent
        summary: dict[str, Any] = {
            "topic": topic, "question_version": version, "units_in_scope": len(rows), "already_read": len(rows) - len(jobs) - mismatched,
            "text_hash_mismatch_skipped": mismatched, "to_read": len(jobs),
            "to_read_by_kind": _count(j.unit_kind for j in jobs), "estimated_input_tokens": est_tokens,
            "estimated_usd": round(est_tokens * rate / 1_000_000, 4),
            "worst_case_usd_if_every_attempt_billed": round(est_tokens * MAX_ATTEMPTS * rate / 1_000_000, 4),
            "spent_before_usd": round(spent, 4), "cap_usd": cap, "rate_usd_per_1m": rate, "read": 0, "failed": 0,
            "input_tokens": 0, "stopped": None,
        }
        logger.info("{}", json.dumps(summary, indent=1))
        if args.dry_run:
            return summary

        with JevClient(model=args.model or None, max_attempts=MAX_ATTEMPTS) as client, ThreadPoolExecutor(
            max_workers=args.workers
        ) as pool:
            batch = max(args.workers * 4, 1)
            for start in range(0, len(jobs), batch):
                chunk = jobs[start : start + batch]
                worst = sum(j.est_tokens for j in chunk) * MAX_ATTEMPTS * rate / 1_000_000
                if held + worst > cap:
                    summary["stopped"] = (
                        f"budget: ${spent:.4f} reported, ${held:.4f} held against the cap, "
                        f"next batch could add ${worst:.4f}, cap ${cap}"
                    )
                    logger.error("Stopping before the cap: {}", summary["stopped"])
                    break
                futures = [pool.submit(ask, client, j) for j in chunk]
                stop: JevError | None = None
                for j, fut in zip(chunk, futures):
                    try:
                        resp = fut.result()
                    except JevError as exc:
                        # A failed request is counted as if it had been billed, so the cap holds whatever Jev charges.
                        spent += failed_tokens(j.est_tokens) * rate / 1_000_000
                        held += failed_tokens(j.est_tokens) * rate / 1_000_000
                        summary["failed"] += 1
                        if exc.status_code in STOP_STATUSES:
                            stop = exc
                        else:
                            logger.warning("{} {}: {}", j.video_id, j.start_key, exc)
                        continue
                    with conn.cursor() as cur:
                        cur.execute(UPSERT_SQL, reading_row(j, resp, version))
                    conn.commit()
                    summary["read"] += 1
                    summary["input_tokens"] += resp.input_tokens or j.est_tokens
                    spent += (resp.input_tokens or j.est_tokens) * rate / 1_000_000
                    held += held_tokens(resp.input_tokens, j.est_tokens) * rate / 1_000_000
                if stop is not None:
                    summary["stopped"] = f"Jev {stop.status_code}: {stop}"
                    logger.error("Stopping cleanly: {}", stop)
                    break
        summary["spent_after_usd"] = round(spent, 4)
        summary["held_against_cap_usd"] = round(held, 4)
        logger.success("{}", json.dumps({k: summary[k] for k in ("read", "failed", "input_tokens", "spent_after_usd", "stopped")}))
        return summary
    finally:
        conn.close()


def _count(values: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    for v in values:
        out[v] = out.get(v, 0) + 1
    return dict(sorted(out.items()))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--state", help="two-letter state code: read every current unit of this state")
    parser.add_argument("--topic", default=TOPIC_SLUG, help="topic slug; default data-centers")
    parser.add_argument("--unit-ids-file", help="read only these reading_unit_id values (one per line)")
    parser.add_argument("--database-url", default="", help="Postgres URL (default: OPEN_NAVIGATOR_DATABASE_URL)")
    parser.add_argument("--dry-run", action="store_true", help="count the units and estimate tokens; call nothing")
    parser.add_argument("--max-usd", type=float, default=0.25, help="hard cap for this stage, all runs included")
    parser.add_argument("--limit", type=int, default=0, help="read at most this many units")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--model", default="", help="Jev model (default: the client's)")
    args = parser.parse_args(argv)
    if not args.state and not args.unit_ids_file:
        parser.error("give --state or --unit-ids-file")
    run(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
