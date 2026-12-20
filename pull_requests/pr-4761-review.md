---
pr: 4761
branch: docs/4448-owner-sweep-decisions
title: "docs(agents): record owner yes for Granicus/PrimeGov sweeps and IQM2 skip (#4448)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: antigravity
verdict: approve
---

# PR Review: docs(agents): record owner yes for Granicus/PrimeGov sweeps and IQM2 skip (#4448)

## Summary

Records the owner's 2026-12-19 decisions (#4448) in `AGENTS.md` and `web_docs/docs/development/vendor-portal-sweeps.md`:
Granicus and PrimeGov polite tenant sweeps are allowed (identifying as `open-navigator`, one request at a time,
stopping on 403/429/bot check, never logging in), and a full IQM2 sweep is skipped because `Crawl-delay: 60` (~49 days)
exceeds the 3-day rule. Owner explicitly approved merging this PR. No issues found; verdict is `approve`.

## Scope of Change

- Files changed: 2 (`AGENTS.md`, `web_docs/docs/development/vendor-portal-sweeps.md`), plus this review file
- Areas touched: agents / web_docs
- Commits: `docs/4448-owner-sweep-decisions` head `a3fc1a383987`
- Range reviewed: `origin/main...docs/4448-owner-sweep-decisions`

## CI Status

All checks green on `a3fc1a383987` (10 pass, 3 skip) prior to this review-file commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean
- Fabricated data: clean
- Personal data: clean
- Privacy and data ethics: clean (records owner policy for polite public-record sweeps)
- Nonprofit and neutral: clean
- Destructive or bulky data changes: clean

## Strengths

- Minimal, targeted update to both `AGENTS.md` and the governed doc `vendor-portal-sweeps.md`.
- Keeps the ParentSquare paragraph untouched as intended.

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
| Issue first | Yes | `Refs #4448`, `Story: SRC-13.1`, Attributes table present |
| Conventional Commits | Yes | `docs(agents): ...` |
| Docs | Yes | Updates `web_docs/docs/development/vendor-portal-sweeps.md` |
| Owner merge approval | Yes | Owner approved review and merge on 2026-12-20 |

## Test Coverage

Documentation-only change; Documentation Build passes in CI.

## Verdict

approve
