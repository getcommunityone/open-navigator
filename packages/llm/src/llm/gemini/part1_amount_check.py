"""Known-answer check: are Part 1 ``financial_items[].amount`` values plain dollar numbers? (#2166)

``prompts/policy_analysis_part_1.md`` (v3) asks for every amount as a plain JSON number of dollars: a point decimal,
no thousands separators, no ``$`` or words, or ``null`` when no single figure is stated. A decimal comma
(``258,559,25``) once inflated a figure 100x (#2091); dbt's ``parse_money_amount`` now tolerates it, but the prompt
should not produce it. This check reads saved Part 1 analyses (the JSON the model wrote) and counts the amounts
that are not in that format, so a prompt change can be checked on outputs already on disk, with no model call.

    python -m llm.gemini.part1_amount_check path/to/analyses/            # every *.json below it
    python -m llm.gemini.part1_amount_check a_part1.json b_part1.json --show 20

Exits 1 when any amount is not plain. Pure: reads files only.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

#: A plain dollar figure written as text: digits, an optional point decimal, optional leading minus.
_PLAIN_TEXT = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")


def amount_problem(value: Any) -> str | None:
    """Why ``value`` is not a plain dollar amount, or ``None`` when it is.

    Plain: ``null``, or a finite JSON number (``258559.25``, ``1200000``). Everything else gets a short reason:
    ``"string"`` for a number sent as text (``"258559.25"``, still parseable), ``"decimal comma"``,
    ``"thousands separator"``, ``"currency sign"`` or ``"free text"`` for text that is not a bare number,
    ``"boolean"`` and ``"not finite"`` for the rest.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return None if math.isfinite(value) else "not finite"
    if isinstance(value, str):
        s = value.strip()
        if _PLAIN_TEXT.match(s):
            return "string"
        if "$" in s:
            return "currency sign"
        if re.fullmatch(r"-?[0-9]+(,[0-9]{3})*,[0-9]{1,2}", s) or re.fullmatch(r"-?[0-9]{1,3}(\.[0-9]{3})+,[0-9]{1,2}", s):
            return "decimal comma"
        if re.fullmatch(r"-?[0-9]{1,3}([,.][0-9]{3})+(\.[0-9]+)?", s):
            return "thousands separator"
        return "free text"
    return "free text"


@dataclass
class AmountReport:
    files: int = 0
    unreadable: int = 0
    amounts: int = 0
    plain: int = 0
    problems: Counter = field(default_factory=Counter)
    examples: list[tuple[str, str, Any]] = field(default_factory=list)

    @property
    def not_plain(self) -> int:
        return self.amounts - self.plain


def _analysis(obj: Any) -> dict | None:
    """The Part 1 object in a saved file: the object itself, or under ``analysis`` / ``result`` when wrapped."""
    if isinstance(obj, dict):
        if isinstance(obj.get("financial_items"), list):
            return obj
        for key in ("analysis", "result", "data"):
            inner = obj.get(key)
            if isinstance(inner, dict) and isinstance(inner.get("financial_items"), list):
                return inner
    return None


def check_analysis(analysis: dict, report: AmountReport, source: str = "", keep: int = 10) -> None:
    for item in analysis.get("financial_items") or []:
        if not isinstance(item, dict) or "amount" not in item:
            continue
        report.amounts += 1
        problem = amount_problem(item["amount"])
        if problem is None:
            report.plain += 1
            continue
        report.problems[problem] += 1
        if len(report.examples) < keep:
            report.examples.append((source, problem, item["amount"]))


def _json_files(paths: Iterable[Path]) -> Iterator[Path]:
    for p in paths:
        if p.is_dir():
            yield from sorted(x for x in p.rglob("*.json") if not x.name.endswith(".meta.json"))
        else:
            yield p


def check_files(paths: Iterable[Path], keep: int = 10) -> AmountReport:
    report = AmountReport()
    for path in _json_files(paths):
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            report.unreadable += 1
            continue
        analysis = _analysis(obj)
        if analysis is None:
            continue
        report.files += 1
        check_analysis(analysis, report, source=str(path), keep=keep)
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("paths", nargs="+", type=Path, help="Part 1 analysis JSON files, or directories to search for *.json")
    ap.add_argument("--show", type=int, default=10, help="how many examples of amounts that are not plain to print")
    args = ap.parse_args(argv)

    report = check_files(args.paths, keep=args.show)
    logger.info(
        "{:,} analyses with financial_items, {:,} amounts, {:,} plain, {:,} not plain ({:,} files unreadable)",
        report.files, report.amounts, report.plain, report.not_plain, report.unreadable,
    )
    for problem, n in report.problems.most_common():
        logger.warning("{}: {:,}", problem, n)
    for source, problem, value in report.examples:
        logger.warning("{} -> {!r} ({})", source, value, problem)
    if report.not_plain:
        return 1
    logger.success("Every amount is a plain dollar number or null")
    return 0


if __name__ == "__main__":
    sys.exit(main())
