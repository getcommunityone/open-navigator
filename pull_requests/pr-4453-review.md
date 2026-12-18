---
pr: 4453
branch: chore/4451-cursor-cloud-branches
title: "chore(ci): accept Cursor cloud agent branch names in PR conventions (#4451)"
author: cursor-cloud-agent
reviewed_at: 2026-12-18
reviewer: overnight coordinator (Cursor cloud bc-3f9e4dc4)
verdict: approve
---

# PR Review: chore(ci): accept Cursor cloud agent branch names in PR conventions (#4451)

## Summary
Extends PR conventions so Cursor cloud agent branches `cursor/<type>-<issue>-<slug>-c8ad` pass the same issue-number rules as `<type>/<issue>-<slug>`. Unit tests cover accept, reject, and issue mismatch. One-line AGENTS.md note. Verdict: approve — unblocks overnight cloud PRs such as #4450.

## Scope of Change
- `.github/scripts/pr_conventions.py`
- `tests/test_pr_conventions.py`
- `AGENTS.md`

## CI Status
Pending at review write time.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean.
- Personal data: clean.
- Privacy / nonprofit neutrality: clean.
- Destructive data: clean.

## Strengths
- Minimal surface: one regex + shared matcher used by `check` and `main`.
- Keeps existing branch form unchanged.
- Tests pin the cloud form and invalid variants.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
None.

## Checks run locally
- `pytest tests/test_pr_conventions.py` → 36 passed
