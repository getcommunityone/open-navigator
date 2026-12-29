---
pr: 5380
branch: feat/5367-watch-right-moment
title: "feat(web_app): Watch starts where the decision is taken up"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: coordinator (self-review by the authoring agent)
head_sha: 046b8e5ae7f7cdcc81e802ee59b3bdbbe2e9b8fe
verdict: approve-with-nits
---

# PR Review: feat(web_app): Watch starts where the decision is taken up

## Summary

The Watch button names a time only when a strict search is sure where the item is taken up, and otherwise says "Watch the
full recording". The hand check passed 19 of 20 on new meetings, above the bar of 18. **The owner merges this one.** This
is a self-review by the agent that wrote the change, not an independent read, and the same agent did the hand check.

## Scope of Change

- Web app: `transcriptMatch.ts` (new `findItemStart`), `MeetingVideoContext.tsx`, `MeetingPlayer.tsx`,
  `DecisionDetail.tsx`, two test files. Docs: `decision-page-wording.md`. Three pictures. No API, data or dbt change.

## CI Status

See the PR's Checks tab. Not run locally: the full type check, build and suites (`AGENTS.md`).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data: clean. Every time comes from the served transcript; no match means no time.
- Personal data: clean. The quote under the player is the served, redacted transcript. No person is named in the pictures.
- Neutral line: unchanged. Destructive or bulky changes: none (three pictures, about 720 KB).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None in this change. The time pills still use the older, looser search: #5377.

### 🔵 Nit (Minor)

1. A run of near-identical items can start at the first of them (number 14 in the PR's table).
2. The search takes up to about 0.2 seconds on the longest transcripts measured, once per page.
3. The button reads "Watch the full recording" until the transcript has loaded, then changes to the time.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | #5367, four parts, CORE-4.2, Jira SCRUM-3107 |
| Conventional Commits | Pass | |
| Our numbers always match | Pass | Watch, Check the recording and Watch & verify share one search |
| Docs with the change | Pass | How it was checked and what it misses |
| Tests | Pass | Found, and each reason to give up; both button labels |

## Test Coverage

The changed tests and the tests that read source files passed locally. Opened in Chromium at 1440, 768 and 390 wide and in
WebKit with iPhone settings. Not checked on a real phone.

## Verdict

**approve-with-nits**
