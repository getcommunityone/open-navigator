"""The final pick for each voice (#2968): the free rules, then the model's answer, each through the same checks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from llm.openpublica.speaker_names import checks, clues, people

MIN_WORDS = 30  # a voice with fewer words gets no name
TRUSTED_TIERS = ("A", "B")
TRUSTED_SURE = ("high", "medium")


@dataclass(frozen=True)
class Name:
    """One named voice. ``first`` is None when only the surname is confirmed; show the title and surname then."""

    speaker: int
    first: str | None
    last: str | None
    role: str
    basis: str
    quote: str
    source: str  # "rule" or "model"
    sure: str


def _split(name: str) -> tuple[str | None, str | None]:
    words = [w for w in re.sub(r"\b(?:Jr|Sr|II|III|IV|Dr|Mr|Mrs|Ms|Miss)\b\.?", "", name).split() if w.strip(".,")]
    if not words:
        return None, None
    return (words[0] if len(words) > 1 else None, words[-1])


def _cap(word: str | None) -> str | None:
    return word if not word or word != word.lower() else "-".join(p.capitalize() for p in word.split("-"))


def choose(
    turns: list[list[Any]],
    words: dict[int, int],
    rules: dict[int, dict[str, Any]],
    answers: list[dict[str, Any]],
    minors: set[int],
    listed: list[tuple[str, str]],
    common_firsts: Any,
) -> tuple[dict[int, Name], dict[str, int]]:
    """``{speaker: Name}`` and a count of refusals by reason. A minor is never named, whichever step found them."""
    refused: dict[str, int] = {}

    def no(reason: str) -> None:
        refused[reason] = refused.get(reason, 0) + 1

    minors = minors | {int(a["v"]) for a in answers if a.get("minor")}
    minors |= {s for s, r in rules.items() if "minor" in (r.get("role") or "")}
    out: dict[int, Name] = {}

    def add(
        s: int,
        first: str | None,
        last: str | None,
        role: str,
        basis: str,
        quote: str,
        source: str,
        sure: str,
    ):
        if role.split(":")[0] not in ("official", "staff") and clues.maybe_young(turns, s):
            return no("may be a student")
        if last and checks.only_shared_roll_answers(turns, s, last, people.same):
            return no("answers the roll for several people")
        if last and checks.is_street(turns, last):
            return no("a street, not a surname")
        introduced = source == "rule" and basis in ("my_name", "i_am", "greet", "this_is")
        if introduced and not checks.surname_heard(turns, s, last, people.same):
            return no("surname never said")
        if first and last and checks.another_voice_says_it(turns, s, first, last, people.same, people.fsame):
            return no("another voice says this is their name")
        shown = checks.with_saint(turns, _cap(last)) if last else last
        if first and last:
            confirmed = (
                checks.first_name_confirmed(turns, first, name, listed, common_firsts, people.same, people.fsame)
                for name in {last, shown}
            )
            if not any(confirmed):
                no("first name not confirmed (surname kept)")
                first = None
        out[s] = Name(s, _cap(first), shown, role, basis, quote, source, sure)

    asked = {int(a["v"]): a for a in answers}
    for s, n in sorted(words.items()):
        if n < MIN_WORDS:
            continue
        if s in minors:
            no("minor")
            continue
        answer = asked.get(s)
        if answer and (answer.get("name") or "").strip() and answer.get("sure") in TRUSTED_SURE:
            name = answer["name"].strip()
            basis = checks.evidence(turns, s, name)
            if not basis:
                no("no words point to this voice")
            elif checks.reads_the_roll(turns, s, name):
                no("reads the roll")
            else:
                first, last = _split(name)
                if first is None and basis == "says own name" and last and last.lower() in common_firsts:
                    first, last = last, None
                add(
                    s,
                    first,
                    last,
                    answer.get("role") or "unknown",
                    basis,
                    answer.get("proof") or "",
                    "model",
                    answer["sure"],
                )
        rule = rules.get(s)
        if s not in out and rule and rule.get("l") and rule["tier"][0] in TRUSTED_TIERS:
            kind, _, quote = (rule.get("why") or [("", 0, "")])[0]
            add(s, rule["f"], rule["l"], rule["role"], kind, quote, "rule", rule["tier"])
    return out, refused
