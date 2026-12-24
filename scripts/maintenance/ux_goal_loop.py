#!/usr/bin/env python3
"""Non-blocking dual-model UX goal loop (#5104).

Captures round screenshots, runs Antigravity (`agy -p`) and Claude (`claude -p`)
as independent critics in parallel, checks for optional owner steering comments
on a GitHub issue, optionally applies the top consensus fix inside an isolated
UX worktree, sends a non-blocking ntfy alert, and continues without waiting.

Examples:
    .venv/bin/python scripts/maintenance/ux_goal_loop.py \
        --goal goals/site-nav-ux.json --issue 5104 --dry-run

    .venv/bin/python scripts/maintenance/ux_goal_loop.py \
        --goal goals/site-nav-ux.json --issue 5104 --grade-only --max-rounds 1

    .venv/bin/python scripts/maintenance/ux_goal_loop.py \
        --goal goals/site-nav-ux.json --issue 5104 --fix \
        --worktree /home/developer/projects/open-navigator-wt-ux
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _next_round_number(screenshot_root: Path) -> int:
    highest = 0
    if screenshot_root.exists():
        for entry in screenshot_root.iterdir():
            if entry.is_dir():
                match = re.fullmatch(r"r(\d+)", entry.name)
                if match:
                    highest = max(highest, int(match.group(1)))
    return highest + 1


def _fetch_steering_comments(issue: int | None, since_iso: str | None) -> list[dict[str, str]]:
    """Read new owner/steering comments from the goal GitHub issue without blocking."""
    if not issue:
        return []
    cmd = ["gh", "issue", "view", str(issue), "--json", "comments"]
    try:
        proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    try:
        payload = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    comments = payload.get("comments") or []
    out: list[dict[str, str]] = []
    for c in comments:
        created = str(c.get("createdAt") or "")
        body = str(c.get("body") or "").strip()
        author = str((c.get("author") or {}).get("login") or "unknown")
        if not body:
            continue
        if since_iso and created <= since_iso:
            continue
        # Ignore our own round-status and branch-claim comments so the loop never steers off itself.
        if body.startswith("<!-- ux-goal-loop -->") or body.startswith("Claimed on branch "):
            continue
        out.append({"createdAt": created, "author": author, "body": body})
    return out


def _build_grade_prompt(goal: dict[str, Any], round_num: int, round_dir: Path, steering: list[dict[str, str]]) -> str:
    checks = "\n".join(f"- {item}" for item in goal.get("must_pass_checks", []))
    steering_text = ""
    if steering:
        lines = [f"- [{c['author']} @ {c['createdAt']}] {c['body']}" for c in steering]
        steering_text = "\n\nRecent owner steering notes (treat as highest priority):\n" + "\n".join(lines)
    pngs = sorted(p.name for p in round_dir.glob("*.png")) if round_dir.exists() else []
    files_line = ", ".join(str(round_dir / name) for name in pngs) or f"(screenshots in {round_dir})"
    return (
        f"You are grading round {round_num} of '{goal['title']}'. "
        f"Grade ONLY from the screenshots and rubric; do not edit code.\n"
        f"Screenshots: {files_line}\n"
        f"Must-pass checks:\n{checks}\n"
        f"Be strict (target is {goal['target_score']}/10): penalize any Loading text, clipped labels, "
        f"missing color key, repeated placeholder art, missing red/teal side color, or map pushed below the fold."
        f"{steering_text}\n"
        f"Return JSON matching the required schema."
    )


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            # Both `agy --output-format json` and `claude --output-format json` may wrap result text.
            for key in ("structured_output", "result", "response"):
                inner = obj.get(key)
                if isinstance(inner, dict) and "median_score" in inner:
                    return inner
                if isinstance(inner, str):
                    parsed = _extract_json_object(inner)
                    if parsed is not None:
                        return parsed
            return obj
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            return None
    return None


def _run_critic(
    critic: dict[str, str],
    prompt: str,
    schema_path: Path,
    round_num: int,
    timeout_s: int,
    dry_run: bool,
) -> dict[str, Any]:
    name = critic["name"]
    kind = critic["kind"]
    if kind == "agy":
        cmd = [
            "agy",
            "-p",
            prompt,
            "--output-format",
            "json",
            "--json-schema",
            str(schema_path),
            "--print-timeout",
            f"{timeout_s}s",
        ]
    elif kind == "claude":
        cmd = [
            "claude",
            "-p",
            prompt,
            "--output-format",
            "json",
        ]
    else:
        raise ValueError(f"Unsupported critic kind: {kind}")

    if dry_run:
        return {
            "critic": name,
            "round": round_num,
            "median_score": None,
            "dry_run_command": cmd,
            "top_issues": [],
            "needs_data_or_api": [],
            "summary": "dry-run only",
        }

    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, timeout=timeout_s + 30, check=False)
    parsed = _extract_json_object(proc.stdout)
    if proc.returncode != 0 or not parsed or "median_score" not in parsed:
        return {
            "critic": name,
            "round": round_num,
            "median_score": None,
            "error": f"rc={proc.returncode} stderr={proc.stderr.strip()[:400]}",
            "top_issues": [],
            "needs_data_or_api": [],
            "summary": "critic failed",
        }
    parsed.setdefault("critic", name)
    parsed.setdefault("round", round_num)
    return parsed


def _run_capture(goal: dict[str, Any], round_dir: Path, dry_run: bool) -> list[str]:
    cmd = [
        part.format(base_url=goal["base_url"], round_dir=str(round_dir))
        for part in goal["capture_command"]
    ]
    if dry_run:
        print(f"[dry-run] capture: {' '.join(cmd)}")
        return cmd
    round_dir.mkdir(parents=True, exist_ok=True)
    cwd = REPO_ROOT / goal.get("capture_cwd", ".")
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=300, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Screenshot capture failed (rc={proc.returncode}): {proc.stderr.strip()[:400]}")
    return cmd


def _build_fix_prompt(
    goal: dict[str, Any],
    round_num: int,
    top_issues: list[dict[str, Any]],
    steering: list[dict[str, str]],
) -> str:
    allowed = ", ".join(goal.get("allowed_edit_paths", ["web_app/"]))
    issues_block = "\n".join(
        f"- ({i.get('view')}) {i.get('issue')} -> {i.get('proposed_fix')}"
        for i in top_issues[:3]
    ) or "- Address the biggest structural flaw from the approved sitemap doc."
    steering_block = ""
    if steering:
        steering_block = "\nOwner steering notes:\n" + "\n".join(f"- {c['body']}" for c in steering)
    return (
        f"UX Goal Loop round {round_num} for '{goal['title']}'.\n"
        f"Read {goal['doc_path']} and AGENTS.md first.\n"
        f"Allowed edit paths ONLY: {allowed}. Do NOT edit backend/data/scraping paths.\n"
        f"Fix the single highest-impact issue below, run relevant web_app tests/typecheck, "
        f"and summarize what you changed:\n{issues_block}\n{steering_block}"
    )


def _run_fixer(prompt: str, worktree: Path, timeout_s: int, dry_run: bool) -> dict[str, Any]:
    cmd = [
        "agy",
        "-p",
        prompt,
        "--mode",
        "auto",
        "--print-timeout",
        f"{timeout_s}s",
    ]
    if dry_run:
        return {"ok": True, "dry_run_command": cmd}
    proc = subprocess.run(cmd, cwd=worktree, capture_output=True, text=True, timeout=timeout_s + 30, check=False)
    return {
        "ok": proc.returncode == 0,
        "returncode": proc.returncode,
        "stdout_tail": proc.stdout.strip()[-500:],
        "stderr_tail": proc.stderr.strip()[-500:],
    }


def _send_ntfy(title: str, body: str, needs_you: bool, action_id: str | None, dry_run: bool) -> None:
    if dry_run:
        kind = "needs_you" if needs_you else "result"
        print(f"[dry-run] ntfy.{kind}: {title}\n{body}")
        return
    try:
        from core_lib.notify import ntfy  # type: ignore[import-not-found]
    except Exception as exc:
        print(f"[warn] core_lib.notify.ntfy unavailable ({exc}); skipping alert", file=sys.stderr)
        return
    try:
        if needs_you:
            ntfy.needs_you(title, body, action_id=action_id or "ux-goal-loop")
        else:
            ntfy.result(title, body)
    except Exception as exc:
        print(f"[warn] ntfy send failed ({exc})", file=sys.stderr)


def _consensus_issues(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for r in results:
        for issue in r.get("top_issues") or []:
            items.append(issue)
    items.sort(key=lambda x: float(x.get("estimated_gain") or 0.0), reverse=True)
    return items[:5]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Non-blocking dual-model UX goal loop")
    parser.add_argument("--goal", required=True, help="Path to goal JSON config")
    parser.add_argument("--issue", type=int, default=None, help="GitHub issue number for async steering comments")
    parser.add_argument("--max-rounds", type=int, default=None, help="Override max rounds from goal config")
    parser.add_argument("--timeout-s", type=int, default=600, help="Per-agent timeout in seconds")
    parser.add_argument("--grade-only", action="store_true", help="Only grade; do not run fixer")
    parser.add_argument("--fix", action="store_true", help="Run Antigravity fixer after grading each round")
    parser.add_argument("--worktree", type=Path, default=None, help="Isolated UX git worktree for --fix")
    parser.add_argument("--dry-run", action="store_true", help="Print planned actions without running agents or sending ntfy")
    args = parser.parse_args(argv)

    goal_path = (REPO_ROOT / args.goal) if not Path(args.goal).is_absolute() else Path(args.goal)
    goal = _load_json(goal_path)
    schema_path = REPO_ROOT / goal["schema_path"]
    screenshot_root = REPO_ROOT / goal.get("screenshot_dir", ".playwright-mcp")
    target = float(goal["target_score"])
    max_rounds = int(args.max_rounds if args.max_rounds is not None else goal["max_rounds"])
    plateau_limit = int(goal.get("plateau_rounds", 2))
    run_fix = bool(args.fix and not args.grade_only)
    if run_fix and (args.worktree is None or not args.worktree.exists()):
        print("Error: --fix requires an existing --worktree path", file=sys.stderr)
        return 2

    issue_url = f"https://github.com/getcommunityone/open-navigator/issues/{args.issue}" if args.issue else ""
    remote_url = goal.get("remote_control_url", "https://antigravity.google.com")
    last_check_iso: str | None = None
    best_score: float | None = None
    no_gain_rounds = 0
    start_round = _next_round_number(screenshot_root)

    for offset in range(max_rounds):
        round_num = start_round + offset
        round_dir = screenshot_root / f"r{round_num}"
        print(f"=== UX Goal Loop: {goal['name']} round {round_num} ({offset + 1}/{max_rounds}) ===")

        steering = _fetch_steering_comments(args.issue, last_check_iso)
        last_check_iso = datetime.now(timezone.utc).isoformat()
        if steering:
            print(f"Loaded {len(steering)} new steering comment(s) from issue #{args.issue}")

        _run_capture(goal, round_dir, args.dry_run)
        prompt = _build_grade_prompt(goal, round_num, round_dir, steering)

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(goal["critics"])) as pool:
            futures = [
                pool.submit(_run_critic, c, prompt, schema_path, round_num, args.timeout_s, args.dry_run)
                for c in goal["critics"]
            ]
            critic_results = [f.result() for f in futures]

        scores = [float(r["median_score"]) for r in critic_results if r.get("median_score") is not None]
        median_score = round(statistics.median(scores), 2) if scores else None
        top_issues = _consensus_issues(critic_results)

        report = {
            "goal": goal["name"],
            "round": round_num,
            "timestamp": last_check_iso,
            "median_score": median_score,
            "scores": {r["critic"]: r.get("median_score") for r in critic_results},
            "steering_count": len(steering),
            "top_issues": top_issues,
            "critics": critic_results,
        }
        if args.dry_run:
            print(json.dumps(report, indent=2))
        else:
            round_dir.mkdir(parents=True, exist_ok=True)
            (round_dir / "ux-goal-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

        if args.dry_run:
            if run_fix and args.worktree is not None:
                fix_result = _run_fixer(_build_fix_prompt(goal, round_num, top_issues, steering), args.worktree, args.timeout_s, True)
                print(json.dumps({"fixer": fix_result}, indent=2))
            _send_ntfy(
                title=f"UX goal {goal['name']} round {round_num} (dry run)",
                body=(
                    f"Dry run complete. Next round would continue automatically.\n"
                    f"Steer: {issue_url or 'no issue set'}\nRemote: {remote_url}\n"
                    f"You need to: nothing"
                ),
                needs_you=False,
                action_id=None,
                dry_run=True,
            )
            return 0

        if median_score is None:
            _send_ntfy(
                title=f"UX goal {goal['name']} round {round_num} failed",
                body=f"No critic returned a valid score.\nSteer: {issue_url}\nRemote: {remote_url}\nYou need to: check round logs",
                needs_you=True,
                action_id=f"ux-{round_num}",
                dry_run=False,
            )
            return 1

        if median_score >= target:
            _send_ntfy(
                title=f"UX goal reached: {median_score}/{target}",
                body=f"Round {round_num} hit target across critics ({report['scores']}).\nIssue: {issue_url}\nYou need to: review final PR",
                needs_you=True,
                action_id=f"ux-done-{round_num}",
                dry_run=False,
            )
            return 0

        if best_score is None or median_score > best_score:
            best_score = median_score
            no_gain_rounds = 0
        else:
            no_gain_rounds += 1

        if no_gain_rounds >= plateau_limit:
            _send_ntfy(
                title=f"UX goal plateaued at {median_score} (round {round_num})",
                body=(
                    f"No gain for {no_gain_rounds} rounds. Scores: {report['scores']}.\n"
                    f"Steer: {issue_url}\nRemote: {remote_url}\n"
                    f"You need to: add steering notes or split data/API blockers"
                ),
                needs_you=True,
                action_id=f"ux-plateau-{round_num}",
                dry_run=False,
            )
            return 0

        if run_fix and args.worktree is not None:
            fix_result = _run_fixer(_build_fix_prompt(goal, round_num, top_issues, steering), args.worktree, args.timeout_s, False)
            report["fixer"] = fix_result
            (round_dir / "ux-goal-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

        next_note = f"Continuing to round {round_num + 1}." if offset + 1 < max_rounds else "Reached max rounds for this batch."
        top_line = top_issues[0]["issue"] if top_issues else "none"
        _send_ntfy(
            title=f"UX round {round_num}: {median_score}/{target}",
            body=(
                f"Scores: {report['scores']}. Top issue: {top_line}. {next_note}\n"
                f"Steer: {issue_url}\nRemote: {remote_url}\n"
                f"You need to: nothing"
            ),
            needs_you=False,
            action_id=None,
            dry_run=False,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
