"""Which side an Open Publica resident comment takes on a topic's OWN questions (#3933).

``gold.openpublica_meeting_comment.side`` is about whatever was on the agenda, so it can't be counted for a topic's
question: a resident asking to turn pickleball courts back into tennis courts is ``for`` there, and against "spend public
money to build pickleball courts". This asks Claude Haiku once per comment, for every question of the topic
(:func:`llm.gemini.audio_extract.tier1_subquestions`), which side the comment takes and the words that show it.

Code checks every answer before it is kept (:func:`check_answer`): a side needs ``evidence`` whose words are in the
comment, in order, and a speaker who isn't a resident gets no side. An answer that breaks the format is not stored, so
the next run asks again.

Privacy (AGENTS.md): the speaker's name and street addresses are replaced before sending, a comment that may involve a
student or a minor is never sent, and neither is a school board meeting (the same rules as
``llm.typesafe.screen_openpublica_comments``).

Answers land in ``bronze.bronze_openpublica_comment_question_side``, one row per comment, question and prompt version,
as each batch of calls returns. A stopped run resumes with the same command and pays nothing twice.

Cost: the run stops before a call whose worst case would pass ``--max-usd``, and sends nothing unless the whole run fits
the spending budget (``llm.usage.budget``, #3031). Every paid run needs the owner's yes.

    python -m llm.claude.openpublica_question_side --topic entertainment --dry-run
    LLM_BUDGET_USD_OPENPUBLICA_QUESTION_SIDE=1 python -m llm.claude.openpublica_question_side --topic entertainment --max-usd 1

Without a paid run (#4029): ``--export`` writes the comments, redacted the same way, for an agent session or a person to
read; ``--answers`` puts what they answered through the same checks and stores it under :data:`SESSION_VERSION`.

    python -m llm.claude.openpublica_question_side --topic access-to-health-care --export comments.jsonl
    python -m llm.claude.openpublica_question_side --topic access-to-health-care --answers answers.jsonl --model "<who read them>"
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.claude.comment_stance import find_verbatim, parse_reply
from llm.typesafe.screen_openpublica_comments import MINOR_RE, redact

TABLE = "bronze.bronze_openpublica_comment_question_side"
STAGE = "openpublica_question_side"
#: Entertainment's paid prompt (#3933). Changes whenever the prompt, the answer format or the checks change.
PROMPT_VERSION = "op-question-side-v2"
#: The paid prompt for the topics in TOPIC_NOTES (#4133). Its own version, so Entertainment's answers stay valid.
#: v3 was a pilot of 169 comments; v4 tightens what it got wrong.
NOTES_PROMPT_VERSION = "op-question-side-v4"
#: The version stored for answers read outside a paid run (``--answers``). Changes whenever the reading rules change.
SESSION_VERSION = "op-question-side-session-v1"
DEFAULT_MODEL = "claude-haiku-5-5"
MAX_OUTPUT_TOKENS = 1_200
#: About what one answer writes, for the expected cost. The worst case uses MAX_OUTPUT_TOKENS.
TYPICAL_OUTPUT_TOKENS = 150
CHARS_PER_TOKEN = 3.0
COMMENT_CHARS = 4_000
WORKERS = 8

SIDES = ("for", "against", "mixed", "none")
SPEAKER_KINDS = ("resident", "official_or_staff", "applicant", "unclear")

#: The comments worth asking about, per topic: Postgres regular expressions on the comment's own words.
COMMENT_PATTERNS = {
    "entertainment": (
        r"\m(ballparks?|stadiums?|arenas?|sports? (complex|facilit|venue)\w*|sportsplex|pickle ?ball"
        r"|concerts?|festivals?|amphitheat\w+|live music)\M"
    ),
    "access-to-health-care": (
        r"(fluorid"
        r"|\mmethadone|\mdetox|\mrecovery (center|facilit|home|hous)|\msober (living|home)"
        r"|\m(addiction|substance (use|abuse)|drug|opioid|mental health|behavioral health) (treatment|recovery|center|facilit)"
        r"|\mtreatment (center|facilit)"
        r"|\mnaloxone|\mnarcan|\msyringe|\mneedle exchange|\mharm reduction|\moverdose prevention|\msafe injection"
        r"|\mcrisis (response|team|intervention|responder)|\mmobile crisis|\mco-?respon(der|se)"
        r"|\m(clinician|social worker|mental health (worker|professional|responder))"
        r"|\mhospitals?\M.*\m(clos(e|ed|es|ing|ure)|levy|tax(es)?|district|authority|fund(s|ed|ing)?|subsid\w+|bonds?|sale|sell|save)\M"
        r"|\m(clos(e|ed|es|ing|ure)|levy|tax(es)?|district|authority|fund(s|ed|ing)?|subsid\w+|bonds?|sale|sell|save)\M.*\mhospitals?\M)"
    ),
    # The comments that name a data center (#4040), as dbt's data_center_regex() matches them.
    "data-centers": r"\m(data[ -]?cent(er|re)s?|datacent(er|re)s?|hyperscal(e|er|ers)?)\M",
    # #4133. "shelter" alone is often an animal shelter or a bus shelter, so it needs a word that says which.
    "homelessness-and-shelters": (
        r"(\mhomeless|\munhoused|\mencampments?\M|\mpoint[- ]in[- ]time count|\mtiny home village"
        r"|\m(emergency|overnight|family|winter|women'?s|men'?s|warming|low[- ]barrier) shelters?\M"
        r"|\mwarming (center|station)s?\M|\mnavigation centers?\M|\m(permanent )?supportive housing\M"
        r"|\m(public|urban|street) camping\M|\mcamping ban|\msleeping (outside|outdoors|on the street))"
    ),
    "traffic-safety": (
        r"(\mspeed(ing)? (limit|bump|hump|table|cushion|camera)s?\M|\m(red[- ]light|traffic|speed) cameras?\M"
        r"|\mcrosswalks?\M|\mtraffic[- ](calming|signal|light)s?\M|\mstop ?(sign|light)s?\M"
        r"|\m(bike|bicycle|cycle|protected) lanes?\M|\mroad diets?\M"
        r"|\mpedestrian (safety|signal|beacon|island|crossing)s?\M)"
    ),
    # Labor standards, industrial sites and tax breaks: what the topic's questions ask. "Workforce housing" and
    # "nuisance abatement" are about something else.
    "jobs-and-workforce": (
        r"(\mprevailing wages?\M|\mliving wages?\M|\mproject labor agreements?\M|\mlocal[- ]hir(e|es|ing)\M"
        r"|\mwarehouses?\M|\mdistribution (center|facilit)\w*|\mmanufacturing (plant|facilit)\w*"
        r"|\mindustrial (park|project|development|facilit|site)\w*"
        r"|\mtax[- ](abatement|incentive|increment|break)s?\M|\mTIFs?\M|\mabatement (agreement|request)s?\M|\mpayments? in lieu of tax)"
    ),
    "short-term-rentals": r"\m(STRs?|short[- ]term (vacation )?rent(al|ing)s?|air ?b ?(n|and|&) ?bs?|vrbo|vacation rentals?)\M",
    "license-plate-readers": r"\m(flock|license[- ]plate (reader|camera|recognition|scanner)s?|alprs?|lprs?)\M",
}

#: What each question's two directions look like in a comment, for the topics whose paid prompt is written this way
#: (#4133). Where "for" means for a limit or a ban, it says so: that is where a model gets the direction wrong.
TOPIC_NOTES = {
    "data-centers": """- Every question's "for" is for the data center. Backing a ban, a moratorium, a pause or limits on data centers is
  "against" p2-siting, and so is opposing data centers in the town or county in general. It is never "for".
- Opposing or lifting a ban or moratorium, or wanting a data center to come, is "for" p2-siting.
- p1-approve-project needs one particular project: wanting it approved or denied. A ban or moratorium on data centers in
  general is "none" there.
- q-incentive needs a tax break, abatement or other incentive for a data center in the comment. Someone against the
  project but silent on incentives is "none" there.
- Worries about water, power, noise or secrecy, or asking for a study or more information, are "none" on their own.""",
    "homelessness-and-shelters": """- p5-site needs a particular place or project: wanting a shelter, service site or supportive housing there, or not there.
- q-enforcement: "for" is wanting camps cleared or camping banned. Opposing sweeps, a camping ban or fines for sleeping
  outside is "against".
- q-spending: "for" is asking the government for more money, beds, housing or services for people without a home, or to
  keep them funded. "against" is wanting that spending cut or refused. Complaints about city spending or taxes in
  general, and support for a rule, an ID or a bill with no money, beds or services in it, are "none".
- Complaining about homeless people, litter or crime, telling one's own story, or thanking a program is "none".
- Affordable housing in general is "none". An animal shelter is "none".""",
    "traffic-safety": """- q-dangerous-road: "for" is asking for a signal, crosswalk, lower speed or other fix at a named road or intersection,
  where the comment itself mentions a crash, an injury, a death or a near miss there. Without that, it is "none" here.
- p2-lower-speed-limit: only a comment that asks for a lower speed limit, or opposes lowering one.
- q-street-change: speed humps or bumps, stop signs or closing a street to through traffic, on a particular street.
  "against" is not wanting them there, or wanting them taken out.
- q-lanes: "for" is wanting bike lanes, a sidewalk or a road diet that takes a driving lane or parking. "against" is
  wanting to keep the lane or the parking, or to take the bike lanes out.
- q-cameras: automatic speed or red-light cameras that issue tickets. License plate readers are "none".
- Complaining about speeding or traffic, asking for more police, or opposing a housing or building project because of
  its traffic is "none".""",
    "jobs-and-workforce": """- labor-standards: "for" is wanting prevailing wage, local hiring or a project labor agreement on public or subsidized
  work. Asking for a raise for city staff, or a higher minimum wage, is "none".
- q-project-site: a warehouse, plant or other large industrial project at a particular place. Always "none" when
  the project is a data center, a stadium, housing, a shop, a battery or solar site, or a small business.
- abatement: a local tax abatement, tax increment financing (TIF) or other tax break for a particular company or project.
  "against" is wanting it refused, even when the project itself is welcome. A tax break for homeowners, seniors or
  veterans is "none".
- Nuisance, asbestos or noise abatement is "none".""",
    "short-term-rentals": """- q-restrict: "for" means for RESTRICTING short-term rentals: wanting a ban, a cap, a moratorium, or tighter rules or
  enforcement. "against" is opposing those limits, or wanting short-term rentals allowed in more places.
- Someone who likes short-term rentals and opposes new rules is "against" q-restrict. Someone who wants them out of the
  neighborhood is "for" it.
- p1-permit needs one particular property or application: wanting it approved or denied. On its own that is "none" on
  q-restrict.
- Only a tax or a fee on short-term rentals is "none".""",
    "license-plate-readers": """- q-cameras: "for" is wanting to buy, keep, renew or add license plate cameras. "against" is wanting them banned,
  removed, paused or the contract ended or refused. Backing a ban is "against", never "for".
- p2-limits: "for" is asking for rules on how long the data is kept, who can see it or who it is shared with. "against" is
  opposing those rules.
- Asking for rules on the data is not a side on q-cameras. Wanting the cameras gone is not a side on p2-limits.
- Privacy worries, a data breach or questions about the contract, without asking to end or keep it, are "none".""",
}
#: The topics a paid prompt is written for. The rest can only be read with --export and --answers.
PROMPTED_TOPICS = frozenset({"entertainment", *TOPIC_NOTES})

#: Topics whose "for" means for the thing itself, so a yes on a ban, pause or limit of it is never "for" (#4040).
RESTRICTION_GUARDED_TOPICS = frozenset({"data-centers"})
#: Words that make an ask a restriction: a yes on these is against data centers, not for them.
RESTRICTION_RE = re.compile(
    r"\b(ban|bans|banned|banning|moratori(um|ums|a)|pause|paused|pausing|halt|halted|prohibit\w*|restrict\w*"
    r"|limits?|limiting|setbacks?|freeze)\b",
    re.IGNORECASE,
)
#: Words that turn a restriction around: opposing, lifting or ending a ban can be "for".
AGAINST_RESTRICTION_RE = re.compile(
    r"\b(oppose[sd]?|opposing|against|reject\w*|vote no|no on|lift\w*|end(ing)? (the|this|a|that)|repeal\w*|overturn\w*|drop)\b"
    r"|\b(don'?t|do not|does not|doesn'?t) (want|support|need)\b",
    re.IGNORECASE,
)


#: Single questions where a yes on ending, banning or pausing the thing is never "for" it (#4133). Narrower than the
#: data center rule: "keep the cameras, with limits on sharing" is for the cameras.
BAN_GUARDED_QUESTIONS = frozenset({"license-plate-readers.q-cameras", "jobs-and-workforce.q-project-site"})
BAN_RE = re.compile(r"\b(ban|bans|banned|banning|moratori(um|ums|a)|pause|paused|pausing|halt|halted|prohibit\w*)\b", re.IGNORECASE)


def backs_ban(evidence: str) -> bool:
    """Do the evidence words back a ban or a pause (rather than oppose one)?"""
    return bool(BAN_RE.search(evidence)) and not AGAINST_RESTRICTION_RE.search(evidence)


def backs_restriction(evidence: str) -> bool:
    """Do the evidence words back a ban, pause or limit (rather than oppose one)?"""
    return bool(RESTRICTION_RE.search(evidence)) and not AGAINST_RESTRICTION_RE.search(evidence)


Call = Callable[[str, str, str], Any]


@dataclass(frozen=True)
class Question:
    slug: str
    verb: str


def topic_questions(topic: str) -> list[Question]:
    from llm.gemini.audio_extract import tier1_subquestions

    found = [Question(slug, " ".join(verb.split())) for t, slug, verb in tier1_subquestions() if t == topic]
    if not found:
        raise SystemExit(f"{topic}: no questions in the registry")
    return found


def prompt_version(topic: str) -> str:
    return NOTES_PROMPT_VERSION if topic in TOPIC_NOTES else PROMPT_VERSION


def system_for(topic: str, questions: Sequence[Question]) -> str:
    """The topic's paid prompt: the notes prompt where the topic has notes, else Entertainment's."""
    return build_notes_system(questions, TOPIC_NOTES[topic]) if topic in TOPIC_NOTES else build_system(questions)


def build_notes_system(questions: Sequence[Question], notes: str) -> str:
    listed = "\n".join(f'- {q.slug}: "for" means for this: {q.verb}' for q in questions)
    return f"""You read one public comment from a local government meeting, as a meeting summary records it. It is a short
paraphrase, and may cover one speaker or several, on one subject or many.

Questions. Each has a fixed direction: "for" always means for the phrase, whatever was on the agenda.
{listed}

For every question give a side:
- "for": they say they want that to happen.
- "against": they say they don't want that to happen.
- "mixed": the comment reports some speakers for and some against this question, however uneven the numbers. Never pick
  the larger side.
- "none": anything else. Use it when the comment only mentions the subject, gives facts, thanks or a story, asks a
  question, raises a worry without saying what they want, or is about another subject. Most comments are "none" on most
  questions.

How to read these questions:
{notes}

Rules:
- The side is on the QUESTION, not on the agenda item or the ordinance. Supporting an ordinance that bans a thing is
  being against that thing.
- The comment itself must say they want it or don't want it. Never work a side out from a worry, a fact or a
  complaint. When you can't tell, the side is "none".
- evidence is REQUIRED for "for", "against" and "mixed": copy 4 to 30 consecutive words exactly as they appear in the
  comment, the words that say they want it or don't. It is null for "none".
- speaker_kind: "resident" for a member of the public, a local business, a community group or several speakers from the
  public, and for someone whose role isn't given; "official_or_staff" for an elected or appointed official or
  government staff; "applicant" for a developer, an owner, a vendor or their agent asking for their own project or
  permit; "unclear" only when the comment itself points both ways.
- Never name anyone, and never infer a health condition, housing status, religion, immigration status or other
  sensitive trait.

Return ONLY one JSON object, no markdown fences:
{{"speaker_kind": str, "answers": [{{"question": str, "side": str, "evidence": str|null}}]}}
with one entry in answers for each question above, in that order. Copy each question's name exactly."""


def build_system(questions: Sequence[Question]) -> str:
    listed = "\n".join(f'- {q.slug}: "for" means for: {q.verb}' for q in questions)
    return f"""You read one public comment from a local government meeting, as a meeting summary records it. It is a short
paraphrase, and may cover one speaker or several.

Questions. Each has a fixed direction: "for" always means for the phrase.
{listed}

For every question give a side:
- "for": they want the government to do it: build, buy, fund, keep or expand it with public money, public land or staff.
- "against": they don't want the government to do it: they oppose building, buying or funding it, want the money spent on
  something else, or don't want other courts or fields turned into it.
- "mixed": the comment covers several speakers on different sides of this question.
- "none": anything else. Use it when the comment only mentions the thing, announces or invites people to an event, gives
  thanks or facts, asks a question, raises a concern (cost, secrecy, noise, parking, traffic) without opposing the
  thing itself, is about the rules, hours or upkeep of something that already exists, asks for another sport or group to
  be included, is about a private project or a private event with no public money, land or staff in it, or is about
  another subject.

Rules:
- The side is on the QUESTION, not on the agenda item. Someone in favour of turning pickleball courts back into tennis
  courts is against pickleball courts.
- The comment itself must say they want it or don't want it. Never work a side out from a worry, a fact or a
  complaint. When you can't tell, the side is "none".
- evidence is REQUIRED for "for", "against" and "mixed": copy 4 to 30 consecutive words exactly as they appear in the
  comment, the words that say they want it or don't. It is null for "none".
- speaker_kind: "resident" for a member of the public, a local business, a community group or several speakers from the
  public, and for someone whose role isn't given; "official_or_staff" for an elected or appointed official or
  government staff; "applicant" for a developer, a team, a vendor or their agent asking for their own project; "unclear"
  only when the comment itself points both ways.
- Never name anyone, and never infer a health condition, religion, immigration status or other sensitive trait.

Return ONLY one JSON object, no markdown fences:
{{"speaker_kind": str, "answers": [{{"question": str, "side": str, "evidence": str|null}}]}}
with one entry in answers for each question above, in that order."""


def check_answer(data: Mapping[str, Any], comment: str, questions: Sequence[Question]) -> tuple[list[dict[str, Any]], list[str]]:
    """One row per question, and what was dropped. Raises ``ValueError`` for an answer that can't be kept."""
    kind = str(data.get("speaker_kind") or "").strip().lower()
    if kind not in SPEAKER_KINDS:
        raise ValueError(f"speaker_kind {kind!r} is not one of {SPEAKER_KINDS}")
    answers = data.get("answers")
    if not isinstance(answers, list) or not all(isinstance(a, dict) for a in answers):
        raise ValueError("answers is not a list of objects")
    by_slug = {str(a.get("question") or "").strip(): a for a in answers}
    if len(by_slug) != len(answers) or set(by_slug) != {q.slug for q in questions}:
        raise ValueError(f"answers don't cover each question once: {sorted(by_slug)}")
    rows: list[dict[str, Any]] = []
    dropped: list[str] = []
    for q in questions:
        a = by_slug[q.slug]
        side = str(a.get("side") or "").strip().lower()
        if side not in SIDES:
            raise ValueError(f"side {side!r} is not one of {SIDES}")
        evidence = None
        if side != "none" and kind != "resident":
            dropped.append(f"{q.slug} {side}: speaker is {kind}")
            side = "none"
        if side != "none":
            evidence = find_verbatim(str(a.get("evidence") or ""), comment)
            if evidence is None:
                dropped.append(f"{q.slug} {side}: evidence isn't in the comment")
                side = "none"
            elif side == "for" and q.slug.split(".", 1)[0] in RESTRICTION_GUARDED_TOPICS and backs_restriction(evidence):
                # "urged a yes vote on the measure to ban data centers" is against data centers (#4040).
                dropped.append(f"{q.slug} for: evidence backs a ban, pause or limit")
                evidence, side = None, "none"
            elif side == "for" and q.slug in BAN_GUARDED_QUESTIONS and backs_ban(evidence):
                dropped.append(f"{q.slug} for: evidence backs a ban or pause")
                evidence, side = None, "none"
        rows.append({"proposition_slug": q.slug, "speaker_kind": kind, "side": side, "evidence": evidence})
    return rows, dropped


CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    openpublica_meeting_comment_id  text NOT NULL,
    proposition_slug                text NOT NULL,
    prompt_version                  text NOT NULL,
    model                           text NOT NULL,
    speaker_kind                    text NOT NULL,
    side                            text NOT NULL,
    evidence                        text,
    classified_at                   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (openpublica_meeting_comment_id, proposition_slug, prompt_version)
)
"""

INSERT_SQL = f"""
INSERT INTO {TABLE} (openpublica_meeting_comment_id, proposition_slug, prompt_version, model, speaker_kind, side,
                     evidence, classified_at)
VALUES (%(openpublica_meeting_comment_id)s, %(proposition_slug)s, %(prompt_version)s, %(model)s, %(speaker_kind)s,
        %(side)s, %(evidence)s, %(classified_at)s)
ON CONFLICT DO NOTHING
"""


def select_sql(topic: str, questions: Sequence[Question], since: date, limit: int, *, table_exists: bool,
               version: str | None = None) -> tuple[str, list[Any]]:
    """The topic's resident comments not yet answered for every question, newest meetings first."""
    stored = ""
    params: list[Any] = [since, COMMENT_PATTERNS[topic]]
    if table_exists:
        stored = f"""AND (SELECT count(*) FROM {TABLE} b
                          WHERE b.openpublica_meeting_comment_id = g.openpublica_meeting_comment_id
                            AND b.prompt_version = %s AND b.proposition_slug = ANY(%s)) < %s"""
        params += [version or prompt_version(topic), [q.slug for q in questions], len(questions)]
    sql = f"""
        SELECT g.openpublica_meeting_comment_id, s.comment_text, s.speaker_name
        FROM gold.openpublica_meeting_comment g
        JOIN intermediate.int_openpublica_comment__speaker s USING (openpublica_meeting_comment_id)
        JOIN gold.meeting_openpublica m ON m.meeting_id = g.meeting_id
        WHERE NOT coalesce(g.is_official, false)
          AND m.meeting_date BETWEEN %s AND current_date
          AND s.comment_text ~* %s
          AND coalesce(m.body_name, '') !~* '(school|education|student)'
          AND NOT EXISTS (SELECT 1 FROM intermediate.int_school_board_recording b
                          WHERE b.video_id IN ('openpublica:' || m.meeting_id, m.video_id))
          {stored}
        ORDER BY m.meeting_date DESC, g.openpublica_meeting_comment_id
        LIMIT %s
    """
    return sql, [*params, limit]


def prepare(rows: Sequence[Mapping[str, Any]]) -> list[tuple[str, str]]:
    """(comment id, text to send). A comment that may involve a student or a minor is dropped here."""
    out = []
    for r in rows:
        text = str(r.get("comment_text") or "")
        if text.strip() and not MINOR_RE.search(text):
            out.append((str(r["openpublica_meeting_comment_id"]), redact(text, r.get("speaker_name"))[:COMMENT_CHARS].strip()))
    return out


class PgStore:
    """The warehouse. Tests pass a fake with the same methods."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def _run(self, work: Callable[[Any], Any]) -> Any:
        import psycopg2
        from psycopg2.extras import RealDictCursor

        conn = psycopg2.connect(self.dsn)
        try:
            with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
                return work(cur)
        finally:
            conn.close()

    def table_exists(self) -> bool:
        def work(cur: Any) -> bool:
            cur.execute("SELECT to_regclass(%s) IS NOT NULL AS found", [TABLE])
            return bool(cur.fetchone()["found"])

        return self._run(work)

    def ensure_table(self) -> None:
        self._run(lambda cur: cur.execute(CREATE_SQL))

    def fetch(self, sql: str, params: list[Any]) -> list[dict[str, Any]]:
        def work(cur: Any) -> list[dict[str, Any]]:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

        return self._run(work)

    def save(self, rows: Sequence[Mapping[str, Any]]) -> None:
        self._run(lambda cur: cur.executemany(INSERT_SQL, rows))


def usd(model: str, input_tokens: int, output_tokens: int) -> float:
    from llm.claude.meeting_pass2 import estimate_usd

    return estimate_usd(model, input_tokens, output_tokens=output_tokens)


def input_tokens(system: str, comment: str) -> int:
    return int((len(system) + len(comment)) / CHARS_PER_TOKEN) + 20


def _default_call(model: str, system: str, user_text: str) -> Any:
    from llm.claude.text_client import call_claude_text

    return call_claude_text(model=model, system=system, user_text=user_text, max_tokens=MAX_OUTPUT_TOKENS, effort="low")


def _send(call: Call, model: str, system: str, comment: str) -> Any:
    """One call, logged in the usage log whether it worked or not."""
    from llm.usage.calls import LLMCallUsage, record_llm_call

    started = time.monotonic()
    try:
        res = call(model, system, comment)
    except Exception as exc:  # noqa: BLE001 - one failed call must not lose the others; the comment is asked next run
        record_llm_call(provider="anthropic", model=model, usage=None, is_ok=False, error_type=type(exc).__name__, stage=STAGE)
        return exc
    usage = LLMCallUsage(
        input_token_count=res.input_tokens,
        output_token_count=res.output_tokens,
        latency_seconds=time.monotonic() - started,
    )
    record_llm_call(provider="anthropic", model=model, usage=usage, is_ok=True, stage=STAGE)
    return res


#: Stop after this many calls in a row failed: the key is out of credit, or the network is down.
MAX_FAILURES_IN_A_ROW = 8


def export(args: argparse.Namespace, *, store: Any) -> dict[str, Any]:
    """Write the comments to read, one JSON object per line: the id and the redacted text. Nothing is sent or stored."""
    questions = topic_questions(args.topic)
    sql, params = select_sql(args.topic, questions, args.since, args.limit, table_exists=store.table_exists(), version=SESSION_VERSION)
    jobs = prepare(store.fetch(sql, params))
    Path(args.export).write_text("".join(json.dumps({"id": cid, "text": text}) + "\n" for cid, text in jobs))
    logger.success("{:,} comments written to {}", len(jobs), args.export)
    return {"comments": len(jobs), "questions": [q.slug for q in questions]}


def load_answers(args: argparse.Namespace, *, store: Any) -> dict[str, Any]:
    """Check and store answers read outside a paid run: one JSON object per line, ``id`` plus the paid reply's fields.

    The comment text comes from the warehouse, never from the file, so evidence is checked against the real comment."""
    questions = topic_questions(args.topic)
    answers: dict[str, dict[str, Any]] = {}
    for line in Path(args.answers).read_text().splitlines():
        if line.strip():
            a = json.loads(line)
            if str(a["id"]) in answers:
                raise SystemExit(f"{a['id']}: answered twice")
            answers[str(a["id"])] = a
    sql, params = select_sql(args.topic, questions, args.since, args.limit, table_exists=store.table_exists(), version=SESSION_VERSION)
    texts = dict(prepare(store.fetch(sql, params)))
    summary: dict[str, Any] = {"prompt_version": SESSION_VERSION, "answered": 0, "rejected": 0, "dropped_sides": 0,
                               "unknown": len(answers.keys() - texts.keys()), "unanswered": len(texts.keys() - answers.keys())}
    stamp = datetime.now(UTC)
    rows: list[dict[str, Any]] = []
    for cid in [c for c in texts if c in answers]:
        try:
            checked, dropped = check_answer(answers[cid], texts[cid], questions)
        except ValueError as err:
            summary["rejected"] += 1
            logger.warning("{}: answer not kept ({})", cid, err)
            continue
        for d in dropped:
            logger.info("{}: {}", cid, d)
        summary["answered"] += 1
        summary["dropped_sides"] += len(dropped)
        rows += [{"openpublica_meeting_comment_id": cid, "prompt_version": SESSION_VERSION, "model": args.model,
                  "classified_at": stamp, **a} for a in checked]
    if rows and not args.dry_run:
        store.ensure_table()
        store.save(rows)
    logger.success("{answered:,} answers checked, {rejected} not kept, {dropped_sides} sides dropped", **summary)
    return summary


def run(
    args: argparse.Namespace,
    *,
    store: Any,
    call: Call = _default_call,
    check_budget: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    if args.topic not in PROMPTED_TOPICS and not args.dry_run:
        raise SystemExit(f"{args.topic}: the paid prompt isn't written for this topic; use --export and --answers")
    questions = topic_questions(args.topic)
    system = system_for(args.topic, questions)
    version = prompt_version(args.topic)
    sql, params = select_sql(args.topic, questions, args.since, args.limit, table_exists=store.table_exists())
    jobs = prepare(store.fetch(sql, params))
    tokens = sum(input_tokens(system, text) for _, text in jobs)
    summary: dict[str, Any] = {
        "prompt_version": version,
        "comments": len(jobs),
        "expected_usd": round(usd(args.model, tokens, TYPICAL_OUTPUT_TOKENS * len(jobs)), 4),
        "worst_usd": round(usd(args.model, tokens, MAX_OUTPUT_TOKENS * len(jobs)), 4),
        "answered": 0, "rejected": 0, "failed": 0, "dropped_sides": 0, "spent_usd": 0.0, "stopped": None,
    }
    logger.info("{comments:,} comments to read; expected ${expected_usd}, worst case ${worst_usd}", **summary)
    if args.dry_run or not jobs:
        return summary

    if check_budget is None:
        from llm.usage.budget import check_budget
    decision = check_budget(model=args.model, stage=STAGE, estimate_usd=min(summary["worst_usd"], args.max_usd))
    if not decision.allowed:
        summary["stopped"] = decision.reason
        logger.warning("STOP: budget: {}; nothing sent", decision.reason)
        return summary

    store.ensure_table()
    spent, failures = 0.0, 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for start in range(0, len(jobs), WORKERS):
            batch = jobs[start : start + WORKERS]
            worst = sum(usd(args.model, input_tokens(system, text), MAX_OUTPUT_TOKENS) for _, text in batch)
            if spent + worst > args.max_usd:
                summary["stopped"] = f"the next calls could pass --max-usd {args.max_usd}"
                break
            replies = list(pool.map(lambda job: _send(call, args.model, system, job[1]), batch))
            rows: list[dict[str, Any]] = []
            for (cid, text), res in zip(batch, replies, strict=True):
                if isinstance(res, Exception):
                    summary["failed"] += 1
                    failures += 1
                    logger.warning("{}: {}", cid, type(res).__name__)
                    continue
                failures = 0
                spent += usd(args.model, int(res.input_tokens or 0), int(res.output_tokens or 0))
                try:
                    answers, dropped = check_answer(parse_reply(res.text), text, questions)
                except ValueError as err:
                    summary["rejected"] += 1
                    logger.warning("{}: answer not kept ({}); asked again next run", cid, err)
                    continue
                summary["answered"] += 1
                summary["dropped_sides"] += len(dropped)
                stamp = datetime.now(UTC)
                rows += [
                    {"openpublica_meeting_comment_id": cid, "prompt_version": version, "model": args.model,
                     "classified_at": stamp, **a}
                    for a in answers
                ]
            if rows:
                store.save(rows)
            if failures >= MAX_FAILURES_IN_A_ROW:
                summary["stopped"] = f"{failures} calls in a row failed"
                break
    summary["spent_usd"] = round(spent, 4)
    if summary["stopped"]:
        logger.warning("Stopped: {}", summary["stopped"])
    logger.success("{answered:,} answered, {rejected} not kept, {failed} failed, ${spent_usd}", **summary)
    return summary


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Read Open Publica resident comments against a topic's own questions (#3933)")
    p.add_argument("--topic", required=True, choices=sorted(COMMENT_PATTERNS))
    p.add_argument("--since", type=date.fromisoformat, default=date(2026, 1, 1), help="first meeting date (default 2026-01-01)")
    p.add_argument("--limit", type=int, default=10_000)
    p.add_argument("--max-usd", type=float, default=1.0, help="stop before a call that could pass this spend")
    p.add_argument("--model", default=DEFAULT_MODEL, help="the paid model, or with --answers who read the comments")
    free = p.add_mutually_exclusive_group()
    free.add_argument("--export", metavar="FILE", help="write the redacted comments to read; sends and stores nothing")
    free.add_argument("--answers", metavar="FILE", help="check and store answers read outside a paid run")
    p.add_argument("--dry-run", action="store_true", help="count and price; send and write nothing")
    p.add_argument("--dsn", default="")
    return p


def main(argv: Sequence[str] | None = None) -> int:
    from dotenv import load_dotenv

    from llm.typesafe.screen_transcripts import _database_url

    load_dotenv()
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.answers and args.model == DEFAULT_MODEL:
        parser.error("--answers needs --model: who read the comments")
    work = export if args.export else load_answers if args.answers else run
    summary = work(args, store=PgStore(_database_url(args.dsn)))
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
