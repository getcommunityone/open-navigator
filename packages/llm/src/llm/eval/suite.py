"""Unified LLM eval runner and versioned scorecard (#5606).

Aggregates every eval layer across ``open-navigator`` into a single command and structured report:

1. **Part 1 Golden Meetings** (``llm.eval.score_golden``): validates shipped golden files under
   ``packages/llm/src/llm/eval/golden/`` and scores an optional ``--analyses`` run directory.
2. **Closed-Loop Production Coverage** (``llm.eval.promote_reviewed``): verifies every human-reviewed
   correction in ``dbt_project/seeds/reviewed_meeting_summary.csv`` has a golden regression file.
3. **Free-Text Neutrality, Safety & Faithfulness** (``llm.eval.text_rubric``): evaluates reviewed
   golden summaries plus negative sentinel cases against ``AGENTS.md`` rules (#4493, #4997, #5465).
4. **Speaker Stance Gold** (``llm.typesafe.speaker_stance_gold``): recomputes committed round-1 +
   round-2 accuracy and flip counts against the 85% gate.
5. **News Headline Gold** (``llm.typesafe.screen_news_headlines``): verifies committed headline gold
   accuracy and pinned question version against the 85% gate.
6. **Side Reasons Check Set** (``llm.claude.side_reasons_agreement``): checks hand-labelled row
   inventory and scores an optional ``--side-reasons-tags`` JSONL file against the 85% gate.

Every run stamps exact ``prompts/*.md`` SHA-256 versions (``llm.prompt_version``), git SHA, and UTC
timestamp, and can append results to a JSONL history file (``--record``) for version-over-version
comparisons.

Usage::

    python -m llm.eval.suite --gate --markdown
    python -m llm.eval.suite --analyses <dir> --record eval_history.jsonl --json
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from loguru import logger

from llm.claude import side_reasons_agreement as sra
from llm.eval import promote_reviewed as pr
from llm.eval import score_golden as sg
from llm.eval import text_rubric as tr
from llm.prompt_version import prompt_file_sha256, prompt_version_label
from llm.typesafe import screen_news_headlines as snh
from llm.typesafe import speaker_stance as ss
from llm.typesafe import speaker_stance_gold as ssg

REPO_ROOT = Path(__file__).resolve().parents[5]
DEFAULT_PROMPTS_DIR = REPO_ROOT / "prompts"


@dataclass
class SuiteCheck:
    name: str
    passed: bool
    summary: str
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass
class EvalSuiteReport:
    run_at: str
    git_sha: str | None
    duration_ms: int
    overall_passed: bool
    prompt_versions: dict[str, str]
    checks: list[SuiteCheck]


def _git_sha(repo_root: Path = REPO_ROOT) -> str | None:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(repo_root),
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return out or None
    except Exception:  # noqa: BLE001
        return None


def collect_prompt_versions(prompts_dir: Path = DEFAULT_PROMPTS_DIR) -> dict[str, str]:
    """Compute ``name@sha12`` labels for every Markdown prompt file under ``prompts_dir``."""
    versions: dict[str, str] = {}
    root = Path(prompts_dir)
    if not root.is_dir():
        return versions
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root).as_posix()
        sha = prompt_file_sha256(path)
        label = prompt_version_label(path.stem, sha)
        if label:
            versions[rel] = label
    return versions


def check_golden_meetings(
    golden_dir: Path = sg.GOLDEN_DIR,
    analyses_dir: Path | None = None,
) -> SuiteCheck:
    """Validate shipped golden meeting files and optionally score a Part 1 analyses directory."""
    gdir = Path(golden_dir)
    paths = sorted(gdir.glob("*.json"))
    problems: list[str] = []
    for path in paths:
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            problems.append(f"{path.name}: invalid JSON")
            continue
        if not (doc.get("checked_by") and doc.get("checked_on") and doc.get("source_url")):
            problems.append(f"{path.name}: missing checked_by/checked_on/source_url")
        if not (doc.get("decisions") or doc.get("quotes")):
            problems.append(f"{path.name}: empty decisions and quotes")

    metrics: dict[str, Any] = {
        "golden_meetings": len(paths),
        "validation_errors": problems,
    }
    if not paths:
        return SuiteCheck(
            name="golden_meetings",
            passed=False,
            summary="0 golden meetings in folder (populate via promote_reviewed or hand-checked meetings)",
            metrics=metrics,
        )

    if analyses_dir is not None:
        golden = sg.load_golden(gdir)
        run = sg.score_run(Path(analyses_dir), golden)
        metrics["run"] = {
            "meetings_scored": run.meetings_scored,
            "decision_recall": run.decision_recall,
            "quote_verbatim_rate": run.quote_verbatim_rate,
            "amount_accuracy": run.amount_accuracy,
            "speaker_recall": run.speaker_recall,
            "schema_conformity": run.schema_conformity,
            "prompt_versions": run.prompt_versions,
            "missing_analyses": run.missing_analyses,
        }
        passed = not problems and (run.schema_conformity or 0.0) == 1.0 and not run.missing_analyses
        summary = (
            f"{len(paths)} golden meetings scored: decision_recall={_fmt_pct(run.decision_recall)}, "
            f"quotes={_fmt_pct(run.quote_verbatim_rate)}, schema={_fmt_pct(run.schema_conformity)}"
        )
        return SuiteCheck(name="golden_meetings", passed=passed, summary=summary, metrics=metrics)

    passed = not problems
    summary = (
        f"{len(paths)} real golden meeting(s) validated (checked_by + checked_on + source_url)"
        if passed
        else f"{len(problems)} invalid golden file(s): {'; '.join(problems[:3])}"
    )
    return SuiteCheck(name="golden_meetings", passed=passed, summary=summary, metrics=metrics)


def check_reviewed_promotion(
    seed_csv: Path = pr.DEFAULT_SEED_CSV,
    golden_dir: Path = sg.GOLDEN_DIR,
) -> SuiteCheck:
    """Confirm every row in ``reviewed_meeting_summary.csv`` is promoted to ``golden/``."""
    cov = pr.check_coverage(seed_csv, golden_dir)
    return SuiteCheck(
        name="reviewed_promotion",
        passed=cov.passed,
        summary=f"{cov.promoted}/{cov.total_reviewed} human-reviewed corrections promoted to golden/",
        metrics=asdict(cov),
    )


def check_text_rubric(golden_dir: Path = sg.GOLDEN_DIR) -> SuiteCheck:
    """Evaluate reviewed summaries and negative sentinels on neutrality, safety, privacy, and faithfulness."""
    rep = tr.evaluate_golden_summaries(golden_dir)
    return SuiteCheck(
        name="text_rubric",
        passed=rep.passed,
        summary=(
            f"{rep.cases_passed}/{rep.cases_checked} reviewed summaries passed, "
            f"{rep.sentinels_caught}/{rep.sentinels_checked} negative sentinels caught"
        ),
        metrics={
            "rubric_version": rep.rubric_version,
            "cases_checked": rep.cases_checked,
            "cases_passed": rep.cases_passed,
            "sentinels_checked": rep.sentinels_checked,
            "sentinels_caught": rep.sentinels_caught,
            "failed_sentinels": rep.failed_sentinels,
            "failures": [asdict(r) for r in rep.results if not r.passed],
        },
    )


def check_speaker_stance_gold() -> SuiteCheck:
    """Recompute committed speaker-stance gold accuracy across round 1 and round 2."""
    combined = ssg.combined(
        [ssg.GOLD_FILE, ssg.ROUND2_GOLD_FILE],
        [ssg.RESULTS_FILE, ssg.ROUND2_RESULTS_FILE],
    )
    missing_released = sorted(set(ss.RELEASED) - set(combined))
    released = {slug: combined[slug] for slug in ss.RELEASED if slug in combined}
    released_pass = sum(1 for v in released.values() if v.get("passes"))
    total_items = sum(v.get("items", 0) for v in combined.values())
    total_clear = sum(v.get("clear", 0) for v in combined.values())
    total_swaps = sum(v.get("swaps", 0) for v in released.values())
    weighted_acc = (
        round(
            sum((v.get("clear_accuracy") or 0.0) * v.get("clear", 0) for v in combined.values()) / total_clear,
            4,
        )
        if total_clear
        else None
    )
    passed = len(ss.RELEASED) > 0 and not missing_released and released_pass == len(ss.RELEASED) and total_swaps == 0
    return SuiteCheck(
        name="speaker_stance_gold",
        passed=passed,
        summary=(
            f"{released_pass}/{len(ss.RELEASED)} released topics pass >=85% gate "
            f"({total_items} items, clear_acc={_fmt_pct(weighted_acc)}, released_swaps={total_swaps})"
        ),
        metrics={
            "topics_total": len(combined),
            "released_topics": len(ss.RELEASED),
            "released_passing": released_pass,
            "missing_released": missing_released,
            "items_total": total_items,
            "clear_total": total_clear,
            "clear_accuracy_weighted": weighted_acc,
            "released_swaps": total_swaps,
        },
    )


def check_news_headline_gold() -> SuiteCheck:
    """Recompute committed news-headline screening gold accuracy and question version."""
    labels = {i["news_item_id"]: bool(i["label"]) for i in snh.load_gold(snh.GOLD_FILE)}
    results = snh.load_results(snh.RESULTS_FILE)
    doc = json.loads(snh.RESULTS_FILE.read_text(encoding="utf-8"))
    version_ok = doc.get("question_version") == snh.QUESTION_VERSION
    agr = snh.agreement(labels, results)
    acc = agr.get("accuracy")
    passed = version_ok and agr["n"] == len(labels) and acc is not None and acc >= snh.PASS_ACCURACY
    return SuiteCheck(
        name="news_headline_gold",
        passed=passed,
        summary=(
            f"n={agr['n']}, accuracy={_fmt_pct(acc)} (gate >=85%, "
            f"false_yes={agr['false_yes']}, false_no={agr['false_no']}, version_match={version_ok})"
        ),
        metrics={
            **agr,
            "question_version": doc.get("question_version"),
            "expected_question_version": snh.QUESTION_VERSION,
            "version_match": version_ok,
            "model": doc.get("model"),
            "run_date": doc.get("run_date"),
        },
    )


def check_side_reasons(tags_paths: list[Path] | None = None) -> SuiteCheck:
    """Check hand-labelled side-reasons inventory and optionally score a classifier tags JSONL."""
    rows = sra.load_check_set()
    scored_rows = [r for r in rows if (r.get("gold_kind") or "").strip() in sra.SCORED_KINDS]
    metrics: dict[str, Any] = {
        "check_set_rows": len(rows),
        "labelled_rows": len(scored_rows),
        "gate": sra.GATE,
        "min_rows": sra.MIN_ROWS,
    }
    if tags_paths:
        tags = sra.load_tags(tags_paths)
        total, _per = sra.score(rows, tags)
        rate = round(total.rate, 4) if total.scored else None
        passed = total.scored >= sra.MIN_ROWS and (total.rate or 0.0) >= sra.GATE
        metrics["agreement"] = {
            "main_agree": total.agree,
            "main_total": total.scored,
            "main_rate": rate,
            "passed": passed,
        }
        return SuiteCheck(
            name="side_reasons_check_set",
            passed=passed,
            summary=f"main_reason={_fmt_pct(rate)} ({total.agree}/{total.scored}, gate >=85%)",
            metrics=metrics,
        )

    passed = len(scored_rows) >= sra.MIN_ROWS
    return SuiteCheck(
        name="side_reasons_check_set",
        passed=passed,
        summary=f"{len(scored_rows)}/{len(rows)} hand-labelled rows ready (min {sra.MIN_ROWS} for 85% gate)",
        metrics=metrics,
    )


def run_suite(
    *,
    golden_dir: Path = sg.GOLDEN_DIR,
    seed_csv: Path = pr.DEFAULT_SEED_CSV,
    prompts_dir: Path = DEFAULT_PROMPTS_DIR,
    analyses_dir: Path | None = None,
    side_reasons_tags: list[Path] | None = None,
) -> EvalSuiteReport:
    """Run every registered eval check and return one unified ``EvalSuiteReport``."""
    t0 = time.monotonic()
    prompt_versions = collect_prompt_versions(prompts_dir)
    checks = [
        check_golden_meetings(golden_dir=golden_dir, analyses_dir=analyses_dir),
        check_reviewed_promotion(seed_csv=seed_csv, golden_dir=golden_dir),
        check_text_rubric(golden_dir=golden_dir),
        check_speaker_stance_gold(),
        check_news_headline_gold(),
        check_side_reasons(tags_paths=side_reasons_tags),
    ]
    duration_ms = int((time.monotonic() - t0) * 1000)
    return EvalSuiteReport(
        run_at=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        git_sha=_git_sha(),
        duration_ms=duration_ms,
        overall_passed=all(c.passed for c in checks),
        prompt_versions=prompt_versions,
        checks=checks,
    )


def _fmt_pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.1f}%"


def format_markdown(report: EvalSuiteReport) -> str:
    """Render ``EvalSuiteReport`` as a compact Markdown scorecard (suitable for GitHub Step Summary)."""
    status_badge = "PASS" if report.overall_passed else "FAIL"
    lines = [
        f"## LLM Eval Suite — {status_badge}",
        "",
        f"- **Run at:** `{report.run_at}` · **Git SHA:** `{report.git_sha or 'unknown'}` · **Duration:** `{report.duration_ms}ms` · **Prompts tracked:** `{len(report.prompt_versions)}`",
        "",
        "| Suite | Status | Summary |",
        "| --- | :---: | --- |",
    ]
    for chk in report.checks:
        icon = "PASS" if chk.passed else "FAIL"
        lines.append(f"| `{chk.name}` | **{icon}** | {chk.summary} |")
    if report.prompt_versions:
        lines.extend(["", "<details><summary>Tracked prompt versions (SHA-256)</summary>", ""])
        for rel, ver in sorted(report.prompt_versions.items()):
            lines.append(f"- `{rel}` → `{ver}`")
        lines.extend(["", "</details>"])
    return "\n".join(lines) + "\n"


def append_history(report: EvalSuiteReport, history_path: Path) -> None:
    """Append one compact JSONL line per run for version-over-version tracking."""
    target = Path(history_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(asdict(report), separators=(",", ":")) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the unified CommunityOne LLM eval suite.")
    parser.add_argument("--golden", type=Path, default=sg.GOLDEN_DIR, help="Golden meetings folder")
    parser.add_argument("--seed", type=Path, default=pr.DEFAULT_SEED_CSV, help="Reviewed summaries seed CSV")
    parser.add_argument("--prompts", type=Path, default=DEFAULT_PROMPTS_DIR, help="Prompts directory for version stamping")
    parser.add_argument("--analyses", type=Path, default=None, help="Optional Part 1 analyses directory to score")
    parser.add_argument("--side-reasons-tags", type=Path, nargs="*", default=None, help="Optional side-reasons JSONL tag files")
    parser.add_argument("--record", type=Path, default=None, help="Optional JSONL history file to append this run to")
    parser.add_argument("--json", action="store_true", help="Print JSON report")
    parser.add_argument("--markdown", action="store_true", help="Print Markdown scorecard (default)")
    parser.add_argument("--gate", action="store_true", help="Exit 1 if any eval check fails")
    args = parser.parse_args(argv)

    report = run_suite(
        golden_dir=args.golden,
        seed_csv=args.seed,
        prompts_dir=args.prompts,
        analyses_dir=args.analyses,
        side_reasons_tags=args.side_reasons_tags,
    )
    if args.record:
        append_history(report, args.record)
        logger.info("Recorded eval suite run to {}", args.record)

    if not report.overall_passed:
        failed = [c.name for c in report.checks if not c.passed]
        logger.warning("LLM eval suite failed checks: {}", ", ".join(failed))

    if args.json:
        print(json.dumps(asdict(report), indent=2))
    else:
        print(format_markdown(report), end="")

    if args.gate and not report.overall_passed:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
