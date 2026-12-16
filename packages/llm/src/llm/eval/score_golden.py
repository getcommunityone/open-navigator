"""Score an analysis run against the golden meetings (#446).

A golden meeting is a hand-checked answer key for one meeting (``llm/eval/golden/<meeting_id>.json``). This command
reads an analysis run (a folder of ``<meeting_id>.json`` analyses, the Part 1 JSON of
``prompts/policy_analysis_part_1.md``, each with an optional ``<meeting_id>.meta.json``) and prints four scores, with
the prompt version(s) the run used (``llm.prompt_version``, #427):

* **decision recall**: of the checked decisions, the share the analysis found. A checked decision is found when one
  ``decisions[]`` or ``uncontested_items[]`` row has every one of its ``match`` words in its ``headline``,
  ``decision_statement`` or ``one_line_summary`` (case-insensitive).
* **quote verbatim-match rate**: of the quotes the analysis gives (every ``quote`` and ``stance_evidence``), the share
  found word for word in the meeting's transcript (``<meeting_id>.transcript.txt`` beside the golden file), ignoring
  case, punctuation and spacing. Without a transcript the checked ``quotes`` list is the reference.
* **amount accuracy**: of the checked dollar amounts, the share the analysis gives in ``financial_items[].amount``
  (within one cent).
* **speaker recall**: of the checked speakers, the share named in ``people[].full_name`` (case-insensitive; a checked
  ``"First L."`` matches a full name with that first name and initial).
* **schema conformity**: the share of analyses that parse and have the Part 1 top-level fields with the right types.

A meeting with no golden file is left out of the scores and listed. A golden meeting with no analysis counts as zero
on every score except quotes (there are none to check) and is listed.

    python -m llm.eval.score_golden --analyses <run dir> [--golden <dir>] [--json]

Nothing is sent to a model; this only reads files.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from llm.prompt_version import prompt_version_from_meta

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
QUOTE_KEYS = ("quote", "stance_evidence")
# Part 1 top-level fields and their JSON types (prompts/policy_analysis_part_1.md).
REQUIRED_FIELDS: dict[str, type] = {
    "meeting": dict,
    "people": list,
    "public_participation": list,
    "financial_items": list,
    "uncontested_items": list,
    "decisions": list,
}
AMOUNT_TOLERANCE = 0.01

_NON_WORD = re.compile(r"[^\w]+")


def normalize(text: str) -> str:
    """Lower case, punctuation and runs of spaces turned into single spaces."""
    return " ".join(_NON_WORD.sub(" ", (text or "").lower()).split())


@dataclass
class GoldenMeeting:
    meeting_id: str
    decisions: list[dict[str, Any]] = field(default_factory=list)
    quotes: list[str] = field(default_factory=list)
    amounts: list[float] = field(default_factory=list)
    speakers: list[str] = field(default_factory=list)
    transcript: str | None = None

    @classmethod
    def load(cls, path: Path) -> GoldenMeeting:
        data = json.loads(path.read_text(encoding="utf-8"))
        meeting_id = str(data.get("meeting_id") or path.stem)
        transcript_path = path.with_name(f"{path.stem}.transcript.txt")
        return cls(
            meeting_id=meeting_id,
            decisions=list(data.get("decisions") or []),
            quotes=[str(q) for q in data.get("quotes") or []],
            amounts=[float(a) for a in data.get("amounts") or []],
            speakers=[str(s) for s in data.get("speakers") or []],
            transcript=transcript_path.read_text(encoding="utf-8")
            if transcript_path.is_file()
            else None,
        )


def load_golden(golden_dir: Path) -> dict[str, GoldenMeeting]:
    meetings = {}
    for path in sorted(golden_dir.glob("*.json")):
        meeting = GoldenMeeting.load(path)
        meetings[meeting.meeting_id] = meeting
    return meetings


def schema_ok(analysis: Any) -> bool:
    return isinstance(analysis, dict) and all(
        isinstance(analysis.get(name), kind) for name, kind in REQUIRED_FIELDS.items()
    )


def _rows(analysis: dict, key: str) -> list[dict]:
    value = analysis.get(key)
    return [r for r in value if isinstance(r, dict)] if isinstance(value, list) else []


def collect_quotes(node: Any) -> list[str]:
    """Every non-empty ``quote`` / ``stance_evidence`` string anywhere in the analysis."""
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in QUOTE_KEYS and isinstance(value, str) and value.strip():
                found.append(value)
            else:
                found.extend(collect_quotes(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(collect_quotes(item))
    return found


def decision_found(check: dict[str, Any], analysis: dict) -> bool:
    words = [normalize(w) for w in check.get("match") or [] if normalize(w)]
    if not words:
        return False
    for row in _rows(analysis, "decisions") + _rows(analysis, "uncontested_items"):
        text = normalize(
            " ".join(
                str(row.get(k) or "")
                for k in ("headline", "decision_statement", "one_line_summary")
            )
        )
        if all(f" {w} " in f" {text} " for w in words):
            return True
    return False


def speaker_found(checked: str, names: list[str]) -> bool:
    want = normalize(checked)
    parts = want.split()
    for name in names:
        have = normalize(name)
        if have == want:
            return True
        # "First L." against "First Last".
        have_parts = have.split()
        if (
            len(parts) == 2
            and len(parts[1]) == 1
            and len(have_parts) >= 2
            and have_parts[0] == parts[0]
            and have_parts[-1].startswith(parts[1])
        ):
            return True
    return False


@dataclass
class MeetingScore:
    meeting_id: str
    has_analysis: bool
    schema_ok: bool
    decisions_found: int
    decisions_checked: int
    quotes_verbatim: int
    quotes_given: int
    amounts_found: int
    amounts_checked: int
    speakers_found: int
    speakers_checked: int
    prompt_version: str | None = None


def score_meeting(
    golden: GoldenMeeting, analysis: Any, meta: dict | None = None
) -> MeetingScore:
    has = analysis is not None
    ok = has and schema_ok(analysis)
    a = analysis if isinstance(analysis, dict) else {}
    reference = normalize(golden.transcript) if golden.transcript else None
    checked_quotes = [normalize(q) for q in golden.quotes]
    quotes = [normalize(q) for q in collect_quotes(a)]
    quotes = [q for q in quotes if q]
    if reference is not None:
        verbatim = sum(1 for q in quotes if f" {q} " in f" {reference} ")
    else:
        verbatim = sum(
            1 for q in quotes if any(q == c or q in c for c in checked_quotes)
        )
    given_amounts = []
    for row in _rows(a, "financial_items"):
        try:
            given_amounts.append(float(row.get("amount")))
        except (TypeError, ValueError):
            continue
    names = [str(p.get("full_name") or "") for p in _rows(a, "people")]
    return MeetingScore(
        meeting_id=golden.meeting_id,
        has_analysis=has,
        schema_ok=ok,
        decisions_found=sum(1 for d in golden.decisions if decision_found(d, a)),
        decisions_checked=len(golden.decisions),
        quotes_verbatim=verbatim,
        quotes_given=len(quotes),
        amounts_found=sum(
            1
            for amt in golden.amounts
            if any(abs(amt - g) <= AMOUNT_TOLERANCE for g in given_amounts)
        ),
        amounts_checked=len(golden.amounts),
        speakers_found=sum(1 for s in golden.speakers if speaker_found(s, names)),
        speakers_checked=len(golden.speakers),
        prompt_version=prompt_version_from_meta(meta) if meta else None,
    )


def _rate(found: int, total: int) -> float | None:
    return round(found / total, 4) if total else None


@dataclass
class RunScore:
    meetings_scored: int
    decision_recall: float | None
    quote_verbatim_rate: float | None
    amount_accuracy: float | None
    speaker_recall: float | None
    schema_conformity: float | None
    prompt_versions: list[str]
    missing_analyses: list[str]
    not_in_golden: list[str]
    meetings: list[MeetingScore]


def score_run(analyses_dir: Path, golden: dict[str, GoldenMeeting]) -> RunScore:
    scores: list[MeetingScore] = []
    missing: list[str] = []
    for meeting_id, meeting in sorted(golden.items()):
        path = analyses_dir / f"{meeting_id}.json"
        analysis: Any = None
        meta = None
        if path.is_file():
            try:
                analysis = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                analysis = "unparseable"
            meta_path = analyses_dir / f"{meeting_id}.meta.json"
            if meta_path.is_file():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    meta = None
        else:
            missing.append(meeting_id)
        scores.append(score_meeting(meeting, analysis, meta))
    present = {
        p.stem for p in analyses_dir.glob("*.json") if not p.name.endswith(".meta.json")
    }
    total = lambda attr: sum(getattr(s, attr) for s in scores)
    return RunScore(
        meetings_scored=len(scores),
        decision_recall=_rate(total("decisions_found"), total("decisions_checked")),
        quote_verbatim_rate=_rate(total("quotes_verbatim"), total("quotes_given")),
        amount_accuracy=_rate(total("amounts_found"), total("amounts_checked")),
        speaker_recall=_rate(total("speakers_found"), total("speakers_checked")),
        schema_conformity=_rate(sum(1 for s in scores if s.schema_ok), len(scores)),
        prompt_versions=sorted({s.prompt_version for s in scores if s.prompt_version}),
        missing_analyses=missing,
        not_in_golden=sorted(present - set(golden)),
        meetings=scores,
    )


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value:.1%}"


def report(run: RunScore) -> str:
    lines = [
        f"Golden meetings scored: {run.meetings_scored}",
        f"Prompt version(s): {', '.join(run.prompt_versions) or 'not recorded'}",
        f"Decision recall:          {_pct(run.decision_recall)}",
        f"Quote verbatim-match rate: {_pct(run.quote_verbatim_rate)}",
        f"Amount accuracy:          {_pct(run.amount_accuracy)}",
        f"Speaker recall:           {_pct(run.speaker_recall)}",
        f"Schema conformity:        {_pct(run.schema_conformity)}",
    ]
    if run.missing_analyses:
        lines.append(f"No analysis for: {', '.join(run.missing_analyses)}")
    if run.not_in_golden:
        lines.append(f"Not in the golden set (left out): {len(run.not_in_golden)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--analyses",
        type=Path,
        required=True,
        help="folder of <meeting_id>.json analyses",
    )
    parser.add_argument(
        "--golden",
        type=Path,
        default=GOLDEN_DIR,
        help="folder of golden <meeting_id>.json files",
    )
    parser.add_argument("--json", action="store_true", help="print the scores as JSON")
    args = parser.parse_args(argv)
    if not args.analyses.is_dir():
        logger.error("not a folder: {}", args.analyses)
        return 2
    golden = load_golden(args.golden)
    if not golden:
        logger.error(
            "no golden meetings in {}: add hand-checked meetings first (#446)",
            args.golden,
        )
        return 2
    run = score_run(args.analyses, golden)
    print(json.dumps(asdict(run), indent=2) if args.json else report(run))
    return 0


if __name__ == "__main__":
    sys.exit(main())
