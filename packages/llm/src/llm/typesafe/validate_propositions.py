"""Known-answer harness for the v4 proposition questions (#1792, epic #1788; design v4 section 3).

Written passages whose answers are fixed when they are written check the question wording **before** any reading is
published. Nothing here is a manual coding step, and nothing asks another model whether a result looks right.

Fixtures
    ``packages/llm/tests/fixtures/propositions/<topic_slug>.yaml``::

        topic: guns
        question_versions: {<proposition slug>: <12 hex, propositions.question_version(prop)>}
        items:
          - {id, passage, proposition, axis, expected_label, case}

    ``proposition`` is a registry slug, ``axis`` one of :data:`AXES`, ``expected_label`` a label of that axis (for
    ``outcome`` the proposition's own ``outcome_labels``), and ``case`` one of the section 3.1 cases. A reworded
    question changes ``question_version`` and the fixtures are then reported stale until they are re-checked.

Command line
    ``python -m llm.typesafe.validate_propositions --topic <slug>[,<slug>...] [--dry-run] [--max-usd X]``

    ``--dry-run`` loads and checks the fixtures, builds the exact requests Jev would get, prints the request and token
    counts and the estimated cost at the listed Jev price (:func:`llm.usage.prices.model_price`), and sends nothing.
    Without ``--dry-run`` it calls Jev through :class:`llm.typesafe.client.JevClient`. That is a **paid** step: it needs
    ``--max-usd`` and the owner's yes for the run (AGENTS.md, "GPU and paid compute"), and it refuses when the
    estimate is above ``--max-usd``.

Requests
    Four per fixture item: ``base``, ``rerun`` (same request again), ``shuffle`` (the label options in reverse order)
    and ``paraphrase`` (the question reworded). Each carries the call state from :func:`propositions.build_state` for
    that one proposition and only the item's axis question.

Results file (read later by the publish rule, #1794)
    ``data/cache/proposition_validation/<topic_slug>.json`` (``--out-dir`` to change), written only by a live run::

        {"schema_version": 1, "topic": str, "generated_at": ISO-8601, "model": str,
         "estimated_usd": float, "input_tokens": int | null,
         "propositions": {<slug>: {"question_version": str, "question_version_current": bool,
           "axes": {<axis>: {"n": int, "directional": int, "negatives": int, "correct": int, "accuracy": float,
              "false_directional": int, "counts_ok": bool, "written_passed": bool,
              "consistency": {"rerun": float, "shuffle": float, "paraphrase": float, "wrong_topic": float},
              "consistency_passed": bool, "validation_passed": bool, "failures": [str],
              "misses": [{"id": str, "case": str, "expected": str, "got": str | null}]}}}}}

    ``validation_passed`` is the written-passage bar (section 3.5) plus the consistency checks, with the fixtures
    current for the question wording.

Prefilter items (#1982)
    The screen first asks a cheap pre-filter (``questions_for(full=False)``: ``no_item`` / ``unclear`` /
    ``item_present``) and skips the full questions on ``no_item``. A false ``no_item`` silently loses a reading, so the
    harness also asks that question, as axis ``prefilter``, on passages derived from each topic's written
    officials-axis passages by case (:data:`PREFILTER_PRESENT_CASES` expect ``item_present``,
    :data:`PREFILTER_ABSENT_CASES` expect ``no_item``; ambiguous cases are left out). They are not in the YAML files,
    so they follow the passages. Their bar is :func:`score_axis` with ``false_no_item``: item passages read as
    ``no_item``, at most :data:`MAX_FALSE_NO_ITEM`. The recorded-outcome and recorded-tally checks come from minutes and are not in
    this file.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from loguru import logger

from llm.typesafe.propositions import (
    OFFICIALS_LABELS,
    PROPOSITIONS,
    PUBLIC_BALANCE_LABELS,
    PUBLIC_PRESENCE_LABELS,
    Proposition,
    build_state,
    question_version,
    questions_for,
)
from llm.typesafe.screen_transcripts import CHARS_PER_TOKEN

SCHEMA_VERSION = 1
FIXTURE_DIR = (
    Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "propositions"
)
DEFAULT_OUT_DIR = Path("data/cache/proposition_validation")

AXES = ("public_presence", "public_balance", "officials", "outcome")
# #1982: the screen's cheap pre-filter question, asked on passages derived from the officials-axis fixtures.
PREFILTER_AXIS = "prefilter"
PREFILTER_LABELS = ("no_item", "unclear", "item_present")
# Officials-axis cases whose passage handles an item on the proposition: the prefilter must say item_present.
PREFILTER_PRESENT_CASES = frozenset(
    {
        "plain_for", "plain_against", "both_sides", "conditional_support", "amendment_request", "rhetorical_ask",
        "same_reason_both_ways", "long_opponent_short_supporters", "public_for_officials_against", "independence",
        "council_question_to_staff", "officials_only", "consent_vote", "procedural_continuance", "no_public_comment",
        "public_only", "alternative_site",
    }
)  # fmt: skip
# Cases whose passage is about something else: the prefilter must say no_item. passing_mention, routine_update,
# staff_paraphrase and reason_not_position are left out: whether "an item came up" there is a judgement call.
PREFILTER_ABSENT_CASES = frozenset({"wrong_topic", "unrelated_sense"})
MAX_FALSE_NO_ITEM = 1

# Design 3.5 bars.
MIN_DIRECTIONAL = 25
MIN_NEGATIVE = 20
ACCURACY_BAR = 0.90
MAX_FALSE_DIRECTIONAL = 1
CONSISTENCY_BAR = 0.95
VARIANTS = ("base", "rerun", "shuffle", "paraphrase")

# Directional vs negative labels per axis. ``unclear`` counts as neither.
DIRECTIONAL: dict[str, frozenset[str]] = {
    "public_presence": frozenset({"for_only", "against_only", "both_heard"}),
    "public_balance": frozenset(PUBLIC_BALANCE_LABELS),
    "officials": frozenset({"for_only", "against_only", "both_heard"}),
    "outcome": frozenset(
        {
            "adopted", "adopted_with_changes", "pilot_approved", "rejected", "repealed_or_removed",
            "referred_or_studied", "placed_on_ballot", "continued",
        }
    ),
    PREFILTER_AXIS: frozenset({"item_present"}),
}  # fmt: skip
NEGATIVE: dict[str, frozenset[str]] = {
    "public_presence": frozenset({"no_stance", "did_not_speak"}),
    "public_balance": frozenset(),
    "officials": frozenset({"no_stance", "consent_vote", "procedural_only"}),
    "outcome": frozenset({"discussed_no_action", "no_item"}),
    PREFILTER_AXIS: frozenset({"no_item"}),
}
WRONG_TOPIC_OK = frozenset({"did_not_speak", "no_item"})
# The officials axis has no did_not_speak or no_item label: an item on another subject leaves the officials with no
# side on this proposition (no_stance) or nothing readable about it (unclear) (#2039).
WRONG_TOPIC_OK_OFFICIALS = frozenset({"no_stance", "unclear"})

# Owner decision 2026-12-06 (#2039): on the officials axis the map reads every non-directional label the same way (no
# side), so scoring counts them as one answer. Directions (for_only, against_only, both_heard) must still match exactly.
# Exact scoring failed every proposition at ~0.76 almost entirely on no_stance vs unclear vs procedural_only.
OFFICIALS_NO_SIDE = frozenset(
    {"no_stance", "consent_vote", "procedural_only", "unclear"}
)
SCORING = "officials-no-side-merged-v1"


def scored_label(axis: str, label: str | None) -> str | None:
    """The label as scoring compares it: officials no-side labels collapse to ``no_side``; everything else as is."""
    if axis == "officials" and label in OFFICIALS_NO_SIDE:
        return "no_side"
    return label


# Section 3.1 cases every proposition's fixtures must cover; siting and per-item propositions add alternative_site.
REQUIRED_CASES = frozenset(
    {
        "plain_for", "plain_against", "both_sides", "conditional_support", "amendment_request", "rhetorical_ask",
        "same_reason_both_ways", "long_opponent_short_supporters", "public_for_officials_against", "independence",
        "reason_not_position", "passing_mention", "unrelated_sense", "routine_update", "wrong_topic",
        "staff_paraphrase", "council_question_to_staff", "officials_only", "consent_vote",
        "procedural_continuance", "no_public_comment",
    }
)  # fmt: skip
SITE_CASE = "alternative_site"
SITE_KINDS = frozenset({"siting", "per_item"})


def axis_labels(axis: str, prop: Proposition) -> tuple[str, ...]:
    if axis == "public_presence":
        return PUBLIC_PRESENCE_LABELS
    if axis == "public_balance":
        return PUBLIC_BALANCE_LABELS
    if axis == "officials":
        return OFFICIALS_LABELS
    if axis == "outcome":
        return prop.outcome_labels
    if axis == PREFILTER_AXIS:
        return PREFILTER_LABELS
    raise ValueError(f"unknown axis {axis!r}")


def required_cases(prop: Proposition) -> frozenset[str]:
    return REQUIRED_CASES | ({SITE_CASE} if prop.kind in SITE_KINDS else frozenset())


@dataclass(frozen=True)
class FixtureItem:
    id: str
    passage: str
    proposition: str
    axis: str
    expected_label: str
    case: str


@dataclass
class FixtureFile:
    topic: str
    question_versions: dict[str, str]
    items: list[FixtureItem] = field(default_factory=list)


# Axes Jev is no longer asked (#3043): it can't tell who is speaking from captions. Their fixtures still load and
# pass check_fixtures, but a run neither estimates, sends nor scores them, so no money goes on a retired question.
RETIRED_AXES = frozenset({"public_presence", "public_balance"})


def prefilter_items(ff: FixtureFile) -> list[FixtureItem]:
    """The prefilter items (#1982) derived from ``ff``'s officials-axis passages by case (module docstring)."""
    out: list[FixtureItem] = []
    for it in ff.items:
        if it.axis != "officials":
            continue
        if it.case in PREFILTER_PRESENT_CASES:
            expected = "item_present"
        elif it.case in PREFILTER_ABSENT_CASES:
            expected = "no_item"
        else:
            continue
        out.append(FixtureItem(f"{it.id}:prefilter", it.passage, it.proposition, PREFILTER_AXIS, expected, it.case))
    return out


def asked_items(ff: FixtureFile) -> FixtureFile:
    """``ff`` without the items on :data:`RETIRED_AXES`, plus the derived prefilter items (#1982)."""
    kept = [i for i in ff.items if i.axis not in RETIRED_AXES]
    return FixtureFile(ff.topic, ff.question_versions, kept + prefilter_items(ff))


def question_key(item: FixtureItem) -> str:
    """The answer key the request asks: the prefilter is the screen's reduced ``outcome`` question."""
    return "1.outcome" if item.axis == PREFILTER_AXIS else f"1.{item.axis}"


def load_fixture_file(path: Path) -> FixtureFile:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    items = [
        FixtureItem(**{k: str(v) for k, v in row.items()})
        for row in raw.get("items", [])
    ]
    return FixtureFile(
        str(raw.get("topic", path.stem)),
        dict(raw.get("question_versions") or {}),
        items,
    )


def load_topic(topic: str, fixture_dir: Path = FIXTURE_DIR) -> FixtureFile:
    path = fixture_dir / f"{topic}.yaml"
    if not path.exists():
        raise SystemExit(f"no fixtures for {topic}: {path} does not exist")
    return load_fixture_file(path)


def group(items: Sequence[FixtureItem]) -> dict[tuple[str, str], list[FixtureItem]]:
    out: dict[tuple[str, str], list[FixtureItem]] = defaultdict(list)
    for it in items:
        out[(it.proposition, it.axis)].append(it)
    return dict(out)


def _registry() -> dict[str, Proposition]:
    return {p.slug: p for props in PROPOSITIONS.values() for p in props}


def check_fixtures(ff: FixtureFile) -> list[str]:
    """Every problem in a fixture file: unknown proposition or label, stale question_version, counts, cases."""
    reg = _registry()
    problems: list[str] = []
    ids = Counter(i.id for i in ff.items)
    problems += [f"duplicate id {i}" for i, n in ids.items() if n > 1]
    for it in ff.items:
        prop = reg.get(it.proposition)
        if prop is None:
            problems.append(f"{it.id}: unknown proposition {it.proposition}")
            continue
        if prop.topic_slug != ff.topic:
            problems.append(
                f"{it.id}: proposition {it.proposition} is not in topic {ff.topic}"
            )
        if it.axis not in AXES:
            problems.append(f"{it.id}: unknown axis {it.axis}")
        elif it.expected_label not in axis_labels(it.axis, prop):
            problems.append(
                f"{it.id}: label {it.expected_label} is not a {it.axis} label for {it.proposition}"
            )
        if not it.passage.strip():
            problems.append(f"{it.id}: empty passage")
    for slug in {i.proposition for i in ff.items} & set(reg):
        current = question_version(reg[slug])
        if ff.question_versions.get(slug) != current:
            problems.append(
                f"{slug}: question_version {ff.question_versions.get(slug)} != current {current}; "
                "the wording changed, re-check these fixtures"
            )
    for (slug, axis), rows in group(ff.items).items():
        if slug not in reg or axis not in AXES:
            continue
        directional = sum(r.expected_label in DIRECTIONAL[axis] for r in rows)
        negatives = sum(r.expected_label in NEGATIVE[axis] for r in rows)
        if directional < MIN_DIRECTIONAL:
            problems.append(
                f"{slug} {axis}: {directional} directional passages, need {MIN_DIRECTIONAL}"
            )
        if negatives < MIN_NEGATIVE:
            problems.append(
                f"{slug} {axis}: {negatives} negative passages, need {MIN_NEGATIVE}"
            )
        missing = required_cases(reg[slug]) - {r.case for r in rows}
        if missing:
            problems.append(f"{slug} {axis}: missing cases {sorted(missing)}")
    missing_props = {p.slug for p in PROPOSITIONS.get(ff.topic, ())} - {
        i.proposition for i in ff.items
    }
    problems += [f"{s}: no fixtures" for s in sorted(missing_props)]
    return problems


# --- Requests ---------------------------------------------------------------------------------------------------
_LEAD = re.compile(r"^(?P<lead>.+?) (?:on )?proposition (?P<n>\d+): (?P<phrase>.+)\.$")


def paraphrase_questions(
    questions: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """The same questions, worded differently. The label options are unchanged."""
    out: dict[str, dict[str, Any]] = {}
    for key, q in questions.items():
        text = str(q["instructions"])
        m = _LEAD.match(text)
        if m:
            lead = m["lead"][0].lower() + m["lead"][1:]
            text = f"Regarding proposition {m['n']}, which is to {m['phrase']}: {lead}?"
        else:
            text = f"Reading only the passage: {text}"
        out[key] = {**q, "instructions": text}
    return out


def shuffle_questions(
    questions: Mapping[str, Mapping[str, Any]],
) -> dict[str, dict[str, Any]]:
    """The same questions with the label options in reverse order."""
    return {
        k: {**q, "criteria": dict(reversed(list(q["criteria"].items())))}
        for k, q in questions.items()
    }


def build_request(
    item: FixtureItem, variant: str = "base"
) -> tuple[str, dict[str, dict[str, Any]]]:
    """``(state, questions)`` for one fixture item and variant: the call state for the one proposition, and only
    the item's axis question."""
    prop = _registry()[item.proposition]
    if item.axis == PREFILTER_AXIS:  # #1982: exactly the screen's cheap question
        questions, _ = questions_for([prop], balance=False, full=False, public=False)
    else:
        questions, _ = questions_for(
            [prop], balance=item.axis == "public_balance", full=True
        )
    q = {question_key(item): questions[question_key(item)]}
    if variant == "shuffle":
        q = shuffle_questions(q)
    elif variant == "paraphrase":
        q = paraphrase_questions(q)
    elif variant not in ("base", "rerun"):
        raise ValueError(f"unknown variant {variant!r}")
    return build_state(item.passage, [prop]), q


def estimate(items: Sequence[FixtureItem], rate_usd_per_1m: float) -> dict[str, Any]:
    tokens = 0
    for it in items:
        for variant in VARIANTS:
            state, q = build_request(it, variant)
            tokens += (len(state) + len(json.dumps(q))) // CHARS_PER_TOKEN
    return {
        "items": len(items),
        "requests": len(items) * len(VARIANTS),
        "input_tokens": tokens,
        "usd": tokens * rate_usd_per_1m / 1_000_000,
    }


# --- Scoring ----------------------------------------------------------------------------------------------------
def stability(
    a: Mapping[str, str], b: Mapping[str, str], axis_of: Mapping[str, str] | None = None
) -> float:
    """Share of items answered in both runs that got the same label (1.0 when none overlap). ``axis_of`` (item id ->
    axis) applies ``scored_label``, so officials no-side labels count as one answer."""
    common = [k for k in a if k in b]
    ax = axis_of or {}
    same = lambda k: (
        scored_label(ax.get(k, ""), a[k]) == scored_label(ax.get(k, ""), b[k])
    )
    return sum(same(k) for k in common) / len(common) if common else 1.0


def wrong_topic_rate(items: Sequence[FixtureItem], answers: Mapping[str, str]) -> float:
    """Share of wrong-topic passages answered ``did_not_speak`` or ``no_item`` (``no_stance`` or ``unclear`` for the
    officials axis)."""
    rows = [i for i in items if i.case == "wrong_topic" and i.id in answers]
    ok = lambda i: OFFICIALS_NO_SIDE if i.axis == "officials" else WRONG_TOPIC_OK
    return sum(answers[i.id] in ok(i) for i in rows) / len(rows) if rows else 1.0


def score_axis(
    items: Sequence[FixtureItem], answers: Mapping[str, str], axis: str
) -> dict[str, Any]:
    """The written-passage bar (3.5) for one proposition and axis. A missing answer counts as wrong."""
    n = len(items)
    hit = lambda i: (
        scored_label(axis, answers.get(i.id)) == scored_label(axis, i.expected_label)
    )
    correct = sum(hit(i) for i in items)
    directional = sum(i.expected_label in DIRECTIONAL[axis] for i in items)
    negatives = [i for i in items if i.expected_label in NEGATIVE[axis]]
    false_directional = sum(answers.get(i.id) in DIRECTIONAL[axis] for i in negatives)
    accuracy = correct / n if n else 0.0
    # The prefilter (#1982) has few no_item passages per proposition (wrong topic, unrelated sense); its risk is the
    # other way round, an item read as no_item, so its count bar is the item passages and it fails on false_no_item.
    prefilter = axis == PREFILTER_AXIS
    counts_ok = directional >= MIN_DIRECTIONAL and (len(negatives) >= (1 if prefilter else MIN_NEGATIVE))
    false_no_item = (
        sum(answers.get(i.id) == "no_item" for i in items if i.expected_label == "item_present") if prefilter else 0
    )
    failures = []
    if not counts_ok:
        failures.append("too few fixtures")
    if false_no_item > MAX_FALSE_NO_ITEM:
        failures.append(f"{false_no_item} item passages read as no_item (max {MAX_FALSE_NO_ITEM})")
    if accuracy < ACCURACY_BAR:
        failures.append(f"accuracy {accuracy:.2f} < {ACCURACY_BAR}")
    if false_directional > MAX_FALSE_DIRECTIONAL:
        failures.append(
            f"{false_directional} directional labels among negatives (max {MAX_FALSE_DIRECTIONAL})"
        )
    # Every item the base run answered differently from its expected label (#1991), so a failure can be read item
    # by item without paying for another run.
    misses = [
        {
            "id": i.id,
            "case": i.case,
            "expected": i.expected_label,
            "got": answers.get(i.id),
        }
        for i in items
        if not hit(i)
    ]
    return {
        "n": n, "directional": directional, "negatives": len(negatives), "correct": correct,
        "accuracy": round(accuracy, 4), "false_directional": false_directional, "counts_ok": counts_ok,
        "written_passed": not failures, "failures": failures, "misses": misses,
        **({"false_no_item": false_no_item} if prefilter else {}),
    }  # fmt: skip


def score_consistency(
    items: Sequence[FixtureItem], runs: Mapping[str, Mapping[str, str]]
) -> dict[str, float]:
    base = runs.get("base", {})
    axis_of = {i.id: i.axis for i in items}
    return {
        "rerun": stability(base, runs.get("rerun", {}), axis_of),
        "shuffle": stability(base, runs.get("shuffle", {}), axis_of),
        "paraphrase": stability(base, runs.get("paraphrase", {}), axis_of),
        "wrong_topic": wrong_topic_rate(items, base),
    }


def report(
    ff: FixtureFile, runs: Mapping[str, Mapping[str, str]], *, model: str = "", estimated_usd: float = 0.0,
    input_tokens: int | None = None,
) -> dict[str, Any]:  # fmt: skip
    """The results document (see the module docstring) from the answers of every variant."""
    reg = _registry()
    props: dict[str, Any] = {}
    for (slug, axis), rows in sorted(group(ff.items).items()):
        entry = props.setdefault(
            slug,
            {
                "question_version": ff.question_versions.get(slug, ""),
                "question_version_current": ff.question_versions.get(slug)
                == question_version(reg[slug]),
                "axes": {},
            },
        )
        sc = score_axis(rows, runs.get("base", {}), axis)
        cons = score_consistency(rows, runs)
        cons_ok = all(v >= CONSISTENCY_BAR for v in cons.values())
        if not cons_ok:
            sc["failures"] += [
                f"{k} {v:.2f} < {CONSISTENCY_BAR}"
                for k, v in cons.items()
                if v < CONSISTENCY_BAR
            ]
        sc["consistency"] = {k: round(v, 4) for k, v in cons.items()}
        sc["consistency_passed"] = cons_ok
        sc["validation_passed"] = (
            sc["written_passed"] and cons_ok and entry["question_version_current"]
        )
        entry["axes"][axis] = sc
    return {
        "schema_version": SCHEMA_VERSION, "topic": ff.topic, "generated_at": datetime.now(UTC).isoformat(),
        "model": model, "estimated_usd": round(estimated_usd, 6), "input_tokens": input_tokens, "propositions": props,
        "scoring": SCORING,
        # Every variant's raw answers (item id -> label), so a scoring change can be re-applied without paying again.
        "answers": {variant: dict(ans) for variant, ans in runs.items()},
    }  # fmt: skip


# --- Live run (paid) --------------------------------------------------------------------------------------------
def _pick(resp: Any, key: str) -> str | None:
    ans = resp.answers.get(key)
    if ans is None:
        return None
    if ans.choice:
        return str(ans.choice)
    return (
        max(ans.probabilities, key=ans.probabilities.get) if ans.probabilities else None
    )


def run_live(
    ff: FixtureFile, *, model: str | None = None
) -> tuple[dict[str, dict[str, str]], int, str]:
    """Send every request to Jev. Paid. Returns ``(answers by variant then item id, input tokens, model)``."""
    from llm.typesafe.client import JevClient
    from llm.usage.calls import llm_call_context

    runs: dict[str, dict[str, str]] = {v: {} for v in VARIANTS}
    tokens, used_model = 0, ""
    with (
        JevClient(model=model or None) as client,
        llm_call_context(stage=f"validate_propositions:{ff.topic}"),
    ):
        for it in ff.items:
            for variant in VARIANTS:
                state, q = build_request(it, variant)
                resp = client.system_one(state=state, questions=q)
                tokens += resp.input_tokens or 0
                used_model = resp.model or used_model
                label = _pick(resp, question_key(it))
                if label:
                    runs[variant][it.id] = label
    return runs, tokens, used_model


# --- CLI --------------------------------------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m llm.typesafe.validate_propositions",
        description=__doc__.split("\n")[0],
    )
    p.add_argument(
        "--topic", required=True, help="topic slug, or several separated by commas"
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        help="check the fixtures and estimate the cost; send nothing",
    )
    p.add_argument(
        "--max-usd",
        type=float,
        default=None,
        help="required for a live run; refuse above this estimate",
    )
    p.add_argument("--fixtures-dir", type=Path, default=FIXTURE_DIR)
    p.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    p.add_argument("--model", default="")
    return p


def _rate() -> float:
    from llm.usage.prices import load_prices, model_price

    rate = (model_price("jev-", "interactive", load_prices()) or {}).get(
        "input_usd_per_1m"
    )
    if not rate:
        raise SystemExit(
            "No sourced Jev price in llm/usage/prices.yaml: refusing to run without a cost bound"
        )
    return float(rate)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.dry_run and args.max_usd is None:
        parser.error(
            "a live run calls Jev and is paid: pass --max-usd (or use --dry-run)"
        )
    topics = [t.strip() for t in args.topic.split(",") if t.strip()]
    rate = _rate()
    files = {t: load_topic(t, args.fixtures_dir) for t in topics}
    bad = 0
    total = {"requests": 0, "input_tokens": 0, "usd": 0.0}
    for t, ff in list(files.items()):
        problems = check_fixtures(ff)
        files[t] = asked = asked_items(ff)
        if len(asked.items) < len(ff.items):
            logger.info(
                "{}: leaving out {} item(s) on {} (not asked since #3043)",
                t, len(ff.items) - len(asked.items), ", ".join(sorted(RETIRED_AXES)),
            )  # fmt: skip
        ff = asked
        est = estimate(ff.items, rate)
        for k in total:
            total[k] += est[k]
        bad += len(problems)
        counts = {k: len(v) for k, v in group(ff.items).items()}
        logger.info(
            "{}: {} items over {} proposition x axis group(s), {:,} requests, ~{:,} input tokens, ~${:,.4f}",
            t, est["items"], len(counts), est["requests"], est["input_tokens"], est["usd"],
        )  # fmt: skip
        for pr in problems:
            logger.warning("{}: {}", t, pr)
    logger.info(
        "All: {:,} requests, ~{:,} input tokens, ~${:,.4f} at ${}/1M input tokens. {}",
        total["requests"],
        total["input_tokens"],
        total["usd"],
        rate,
        "Nothing sent." if args.dry_run else "",
    )
    if args.dry_run:
        return 1 if bad else 0
    if bad:
        raise SystemExit(f"{bad} fixture problem(s): fix them before a paid run")
    if total["usd"] > args.max_usd:
        raise SystemExit(
            f"estimated ${total['usd']:.4f} is above --max-usd ${args.max_usd:.4f}: refusing to run"
        )
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for t, ff in files.items():  # pragma: no cover - paid path, not run in tests
        runs, tokens, model = run_live(ff, model=args.model or None)
        doc = report(
            ff,
            runs,
            model=model,
            estimated_usd=estimate(ff.items, rate)["usd"],
            input_tokens=tokens,
        )
        out = args.out_dir / f"{t}.json"
        out.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
        logger.success("{}: wrote {}", t, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
