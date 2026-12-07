---
pr: 2210
branch: feat/2209-title-regex
reviewer: claude (coordinator review); supersedes the automated #648 pass
reviewed_at: 2026-12-07
verdict: approve-with-nits
---

# PR Review #2210

## Summary
Optional `--title-regex` filter for shared regional channels, plus a pure helper. 2 new tests. Coordinator fix: the filter reads the attribute defensively, because tests build the loader without `__init__` (CI caught this). Shared-channel routing tests pass, 12 in total. No behaviour change when the option isn't set.

## Scans
Secrets: clean. Fabricated data: none; every row traces to IRS org data or a verified URL. Personal data: none;
these are organizations and public pages only. Destructive changes: none; new models, seeds and an opt-in flag.

## Findings
No blocking findings. Nits are tracked in follow-ups (#2228), or are noted in the PR body.

## Verdict
**approve-with-nits.**
