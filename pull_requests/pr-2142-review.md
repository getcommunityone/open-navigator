---
pr: 2142
branch: fix/2133-split-title-question-menu
title: "fix(topics): home tabs never carry another topic's question; full question labels; split titles name the question"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: coordinator (urgent owner bug reports; small frontend diff)
verdict: approve-with-nits
---

# PR Review: home tabs never carry another topic's question

## Summary
Fixes three owner-reported home-page bugs. A foreign `?proposition=` was kept across topic tabs: it 422'd (short-term
rentals went grey with no menu) or showed the previous topic's kept map (Flock under Traffic safety). The Question menu
was capped at 18rem. Split titles named only the topic. The hook now checks the slug against this topic's
`/default-proposition` list, drops a foreign slug and keeps previous data only within a topic. Approve with nits.

## Scope of Change
- web_app: useTopicReading.tsx, QuestionMenu.tsx, topicPositions.ts, storyCaption.ts, storyCaptionPosition.test.ts
- Commits: 50f5ec8a, 8d5cf7fc

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)
Clean on all four: frontend logic and words only.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None verified.
### 🔵 Nits / suggestions (Minor)
- `/default-proposition` is now fetched even when the URL names a question, which costs one extra cached request per
  page. That is needed to validate the slug.
- The page waits for that answer before drawing (`pickSettled`). It is cached for 5 minutes per topic and scope.
- No component test covers the tab-switch path. The hook logic is small and type-checked; a Playwright check across tabs
  would be the right test once the machine is free.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/2133-…`, Closes #2133 |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| Scope label matches filter | yes | the question shown is always this topic's; the URL is cleaned |
| Tests | partly | split-title and count tests added; tab switch not covered by a test |

## Test Coverage
tsc clean; vitest: 105 caption tests and 51 hook/menu/readingKey tests passed.

## Verdict
approve-with-nits. Merge when the required checks are green.
