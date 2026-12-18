---
pr: 4494
branch: feat/4492-municode-other-vendors
title: "feat(scrapers): Municode sweep can also check places that already have another meeting vendor"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: coordinator
verdict: approve
---

# PR Review: feat(scrapers): Municode sweep can also check places that already have another meeting vendor

## Summary

The PR adds `--include-other-vendors` to `python -m scrapers.discovery.municode_sweep`, so governments already on
Legistar, Granicus and other vendors are checked too, after the rest. The selection moved into a pure function,
`select_places`, with a test. Without the flag, behaviour is unchanged: the same places are skipped and the order is
the same, because the new leading sort key is False for every place. Verdict: approve.

## Scope of Change

- Files changed: 3 (+58 / -9)
- Areas touched: packages (scrapers), web_docs
- Commits: the feat commit for #4492, plus this review
- Range reviewed: `origin/main...feat/4492-municode-other-vendors`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| Backend Tests | pass |
| API Types | pass |
| CodeQL | pass |
| PR conventions | failed only for the missing review file; the bot couldn't push it (GH013 branch rule). This file fixes that |

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean. No served path, no credentials, no personal data. No data change: the flag only widens which places get
checked, and `write_found` stays insert-or-update.

## Strengths

- The default path is untouched. A place already on Municode Meetings is never checked again, with or without the
  flag.
- The doc gives the sums: 3,261 places and 9,703 guesses, about 1.5 hours.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #4492, Story SRC-3.1, Jira SCRUM-2716 |
| Conventional Commits | yes | |
| New Python in `packages/` | yes | |
| Docs | yes | `meeting-platform-readers.md`, "Places on another meeting vendor (#4492)" |
| Tests | yes | `test_places_on_other_vendors_are_checked_only_when_asked_and_last` |
| Shared libraries | yes | the scrapers Municode tests pass (19) |

## Test Coverage

19 passed in `packages/scrapers/tests/test_municode_meetings_4433.py`. `ruff` is clean. The local count was taken
against the warehouse.

## Verdict

approve
