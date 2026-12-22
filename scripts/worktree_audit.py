#!/usr/bin/env python3
"""Audit linked git worktrees against merged GitHub PRs.

Read-only by default. Pass ``--remove-merged`` to remove only clean, unlocked,
non-detached linked worktrees whose exact HEAD SHA matches a merged PR (never
forces removal, never removes the main checkout or branches).

Usage:
    python3 scripts/worktree_audit.py
    python3 scripts/worktree_audit.py --remove-merged
    python3 scripts/worktree_audit.py --limit 1000
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Dict, List


def _run(cmd: List[str], cwd: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)


def list_worktrees() -> List[Dict[str, object]]:
    out = _run(["git", "worktree", "list", "--porcelain"])
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "git worktree list failed")
    wts: List[Dict[str, object]] = []
    cur: Dict[str, object] = {}
    for line in out.stdout.splitlines():
        if line.startswith("worktree "):
            if cur:
                wts.append(cur)
            cur = {"path": line[9:], "branch": None, "head": None, "detached": False, "locked": False}
        elif line.startswith("HEAD "):
            cur["head"] = line[5:]
        elif line.startswith("branch "):
            cur["branch"] = line[7:].removeprefix("refs/heads/")
        elif line == "detached":
            cur["detached"] = True
        elif line.startswith("locked"):
            cur["locked"] = True
    if cur:
        wts.append(cur)
    return wts


def fetch_merged_prs(limit: int) -> Dict[str, List[Dict[str, str]]]:
    out = _run(
        [
            "gh",
            "pr",
            "list",
            "--state",
            "merged",
            "--limit",
            str(limit),
            "--json",
            "number,headRefName,headRefOid",
        ]
    )
    if out.returncode != 0:
        raise RuntimeError(out.stderr.strip() or "gh pr list failed")
    by_branch: Dict[str, List[Dict[str, str]]] = {}
    for pr in json.loads(out.stdout):
        by_branch.setdefault(pr["headRefName"], []).append(pr)
    return by_branch


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit linked git worktrees against merged PRs.")
    parser.add_argument(
        "--remove-merged",
        action="store_true",
        help="Remove clean, unlocked, non-detached linked worktrees whose exact HEAD matches a merged PR.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=1000,
        help="Maximum number of merged PRs to query via gh (default: 1000).",
    )
    args = parser.parse_args()

    wts = list_worktrees()
    if not wts:
        print("No worktrees found.")
        return 0
    main_path = str(wts[0]["path"])
    merged_prs = fetch_merged_prs(args.limit)

    exact_clean = []
    sha_mismatch = []
    no_merged_pr = []
    dirty = []
    detached = []
    locked = []
    missing = []

    for wt in wts[1:]:
        path = str(wt["path"])
        if wt["locked"]:
            locked.append(wt)
            continue
        if wt["detached"] or not wt["branch"]:
            detached.append(wt)
            continue
        if not os.path.isdir(path):
            missing.append(wt)
            continue
        st = _run(["git", "-C", path, "status", "--short", "--untracked-files=all"])
        if st.returncode != 0:
            missing.append(wt)
            continue
        if st.stdout.strip():
            dirty.append((wt, len(st.stdout.strip().splitlines())))
            continue
        prs = merged_prs.get(str(wt["branch"]), [])
        exact = [pr for pr in prs if pr["headRefOid"] == wt["head"]]
        if exact:
            exact_clean.append((wt, exact[0]["number"]))
        elif prs:
            sha_mismatch.append((wt, prs[0]["number"]))
        else:
            no_merged_pr.append(wt)

    print(f"Main checkout: {main_path}")
    print(f"Linked worktrees: {len(wts) - 1}")
    print(f"  Clean & exact merged PR match: {len(exact_clean)}")
    print(f"  Clean, PR merged, HEAD mismatch: {len(sha_mismatch)}")
    print(f"  Clean, no merged PR in last {args.limit}: {len(no_merged_pr)}")
    print(f"  Dirty (uncommitted/untracked): {len(dirty)}")
    print(f"  Detached HEAD: {len(detached)}")
    print(f"  Locked: {len(locked)}")
    print(f"  Missing/unreadable: {len(missing)}")

    if args.remove_merged and exact_clean:
        removed = 0
        for wt, pr_num in exact_clean:
            path = str(wt["path"])
            res = _run(["git", "-C", main_path, "worktree", "remove", path])
            if res.returncode == 0:
                print(f"REMOVED (#{pr_num} {wt['branch']}): {path}")
                removed += 1
            else:
                print(f"REFUSED (#{pr_num} {wt['branch']}): {path} -> {res.stderr.strip()}", file=sys.stderr)
                return 1
        print(f"Removed {removed} worktree(s).")
    elif exact_clean:
        print("\nRun with --remove-merged to remove:")
        for wt, pr_num in exact_clean:
            print(f"  #{pr_num} {wt['branch']} | {wt['path']}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
