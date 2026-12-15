"""Score side-reason tags against the hand-labelled check set, with the 85% gate (#3566).

The check set (``side_reasons_check_set.tsv`` beside this file) holds sides a person labelled: ``gold_kind`` (reason,
no_reason_given, other, or unlabelled), up to two gold reasons, and ``label_basis`` (``quote``: labelled from the 5 to 30
word quote only; ``speech``: from the speaker's turns). It starts with the 120 rows of the design prototype and has room
for 30 more per question.

Scored against known answers, never by asking another model:

- **main reason** (the gate): on rows labelled with a reason or other, the tag's rank-1 reason is one of the gold reasons
  (or both are other). Rows labelled ``no_reason_given`` count too when they were labelled from the speech; a
  ``no_reason_given`` labelled from the quote alone is not scored for the gate, because the classifier reads the whole
  speech and the quote often leaves the reason out (9 of 10 such speeches gave one in the design's check). Those rows
  are reported apart.
- **reason vs no reason**: whether the tag and the label agree that a reason was given.

Nothing is served until the main-reason agreement is at least the gate (85%) over at least ``--min-rows`` scored rows.

Usage::

    python -m llm.claude.side_reasons_agreement --tags data/cache/side_reasons/side-reasons-v1-<stamp>.jsonl
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

CHECK_SET = Path(__file__).with_name("side_reasons_check_set.tsv")
GATE = 0.85
MIN_ROWS = 50
SCORED_KINDS = ("reason", "other", "no_reason_given")


def load_check_set(path: Path = CHECK_SET) -> list[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def load_tags(paths: Iterable[Path]) -> dict[str, dict[str, Any]]:
    """The latest tag per side id from the classifier's JSON lines."""
    latest: dict[str, dict[str, Any]] = {}
    for p in paths:
        for line in Path(p).read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                sid = row["meeting_reading_side_id"]
                if sid not in latest or str(row.get("tagged_at")) >= str(
                    latest[sid].get("tagged_at")
                ):
                    latest[sid] = row
    return latest


def main_key(tag: dict[str, Any]) -> str:
    """The tag's rank-1 answer as a key: the reason slug, or other / no_reason_given / off_topic."""
    reasons = sorted(tag.get("reasons") or [], key=lambda r: r.get("rank") or 0)
    if not reasons:
        return "no_reason_given"
    r = reasons[0]
    return (
        r.get("reason_slug")
        or (r.get("reason_id") or "").rsplit(":", 1)[-1]
        or r.get("kind")
        or "other"
    )


def gave_reason(key: str) -> bool:
    return key not in ("no_reason_given", "off_topic")


@dataclass
class Score:
    scored: int = 0
    agree: int = 0
    reason_rows: int = 0
    reason_agree: int = 0
    quote_only_no_reason: int = 0
    quote_only_tag_found_reason: int = 0
    missing: int = 0
    disagreements: list[dict[str, str]] = field(default_factory=list)

    @property
    def rate(self) -> float:
        return self.agree / self.scored if self.scored else 0.0

    @property
    def reason_rate(self) -> float:
        return self.reason_agree / self.reason_rows if self.reason_rows else 0.0


def score(
    check: Sequence[dict[str, str]], tags: dict[str, dict[str, Any]]
) -> tuple[Score, dict[str, Score]]:
    """The overall score and one per question."""
    total = Score()
    per: dict[str, Score] = defaultdict(Score)
    for row in check:
        kind = row.get("gold_kind")
        sid = row.get("meeting_reading_side_id")
        if kind not in SCORED_KINDS or not sid:
            continue
        q = row["proposition_slug"]
        tag = tags.get(sid)
        for s in (total, per[q]):
            if tag is None:
                s.missing += 1
        if tag is None:
            continue
        got = main_key(tag["tag"])
        gold = {g for g in (row.get("gold_reason_1"), row.get("gold_reason_2")) if g}
        gold_gave = kind in ("reason", "other")
        for s in (total, per[q]):
            s.reason_rows += 1
            s.reason_agree += int(gave_reason(got) == gold_gave)
        if kind == "no_reason_given" and row.get("label_basis") != "speech":
            for s in (total, per[q]):
                s.quote_only_no_reason += 1
                s.quote_only_tag_found_reason += int(gave_reason(got))
            continue
        ok = (got in gold) if kind == "reason" else (got == kind)
        for s in (total, per[q]):
            s.scored += 1
            s.agree += int(ok)
        if not ok:
            total.disagreements.append(
                {
                    "side": sid,
                    "question": q,
                    "gold": kind if not gold else "|".join(sorted(gold)),
                    "tag": got,
                }
            )
    return total, dict(per)


def report(total: Score, per: dict[str, Score], gate: float, min_rows: int) -> bool:
    for q, s in sorted(per.items()):
        logger.info(
            "{}: main reason {}/{} ({:.0%}); reason vs none {}/{}; quote-only no-reason rows {} (tag found a reason in {}); untagged {}",
            q, s.agree, s.scored, s.rate, s.reason_agree, s.reason_rows, s.quote_only_no_reason, s.quote_only_tag_found_reason, s.missing,
        )  # fmt: skip
    for d in total.disagreements[:40]:
        logger.info("disagree {side} {question}: label {gold}, tag {tag}", **d)
    passed = total.scored >= min_rows and total.rate >= gate
    msg = f"Main reason {total.agree}/{total.scored} ({total.rate:.1%}), gate {gate:.0%} over at least {min_rows} rows"
    (logger.success if passed else logger.error)(
        "{}: {}", msg, "PASS" if passed else "FAIL"
    )
    return passed


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="python -m llm.claude.side_reasons_agreement",
        description="Score side-reason tags against the check set (#3566)",
    )
    ap.add_argument(
        "--tags",
        nargs="+",
        required=True,
        help="JSONL tag files from llm.claude.side_reasons",
    )
    ap.add_argument("--check-set", default=str(CHECK_SET))
    ap.add_argument("--gate", type=float, default=GATE)
    ap.add_argument("--min-rows", type=int, default=MIN_ROWS)
    ns = ap.parse_args(argv)
    total, per = score(
        load_check_set(Path(ns.check_set)), load_tags(Path(p) for p in ns.tags)
    )
    return 0 if report(total, per, ns.gate, ns.min_rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
