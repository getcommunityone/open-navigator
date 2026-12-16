---
pr: 4000
issue: 1292
verdict: approve-with-nits
---

# PR #4000 review

Reviewed against `.claude/review-rubric.md`, with an independent read-only frontend reviewer.

## Summary
The Overview's **meeting passages** count opens the quoted passages behind it. The drill calls
`/data-centers/meeting-mentions` with the same state and city as the tile's own fetch, plus `limit`/`offset`; the
ungrouped `total` is `counts.passages`, so the list adds up to the tile. Verdict: approve-with-nits.

## Scope of Change
`web_app/src/api/storyDrill.ts`, `KpiDrill.tsx`, `StatRow.tsx`, `utils/dataStory.ts`, their tests, and
`web_docs/docs/guides/data-stories.md`.

## CI Status
Read on the head commit before merge; all required checks must be green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
None. Rows show the verbatim passage, meeting title, place and date, no speaker fields; the API already passes text
through `redact_response`. A missing table reads as "not loaded", never 0. Test values stay in tests.

## Strengths
- Scope parity verified: `recordDrillScope('passages')` returns the tile's state and city.
- `highlightSnippet` renders escaped text nodes; links go through `internalMeetingUrl` (in-app paths only).

## Findings
None blocking.

## Nits
- `scopeParams` sends `city` without a state, where `fetchChartData` drops it; the UI never sets a city without a
  state, so no mismatch today.
- (fixed) The docs paragraph said the drills were still to come; reworded with the fourth-part date.

## Repo-Rule Compliance
Branch `feat/1292-passages-drill`, `Refs #1292`, Conventional Commits, governed doc updated, no backend or dbt change.

## Test Coverage
`npx vitest run src/components/stance src/utils` (1928 tests) and `tsc --noEmit` pass.

## Verdict
approve-with-nits
