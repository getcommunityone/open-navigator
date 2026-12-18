---
pr: 4482
branch: cursor/fix-3479-home-topic-request-budget-c8ad
title: "fix(web_app): idle data-centers home fetches when another topic is shown (#3479)"
reviewed_at: 2026-12-18
reviewer: cursor-cloud-agent
verdict: approve
---

# PR #4482 review

## Scans

| Scan | Result |
|---|---|
| Secrets | Clean |
| Fabricated data | Clean — no figures added |
| Personal data | Clean |
| Privacy / nonprofit | Clean |
| Destructive data | Clean |

## Compliance

| Rule | Notes |
|---|---|
| Issue first | Refs #3479; branch `cursor/fix-3479-…-c8ad` |
| Conventional Commits | Yes |
| Docs with behaviour | `home-topic-request-budget.md` |
| Tests | `homeDataCenterQueriesActive` + idle `useStoryScope` |

## Findings

None blocking. Remaining #3479 Done-when (API threadpool + load measure) left for a follow-up slice.

## Verification

- `npx vitest run src/utils/homeTopic.test.ts src/hooks/useStoryScope.test.tsx` — 13 passed
