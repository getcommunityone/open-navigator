---
pr: 4640
branch: fix/4620-coming-up-load-error
title: "fix(town): show a load error when Coming up fails"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve-with-nits
head_sha: cb5863724
---

# PR Review: show a load error when Coming up fails

## Summary
Coming up now tells a failed upcoming-meetings load from an empty list. The town front page and home's Your town block show a skeleton while the meetings load, and `LoadError` with Try again when the load fails. Neither page shows its empty message until Coming up has settled. The hook tests cover success, pending, failure with Retry, and a county roll-up that does not fetch. Verdict is approve-with-nits.

## Scope of Change
- Files changed: 6 (+159 / -16)
- Areas touched: web_app, web_docs
- Commits: c72ea9010 fix(town): show a load error when Coming up fails; cb5863724 Merge remote-tracking branch 'origin/main'
- Range reviewed: `b9298de87..cb5863724`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pending at review |
| Documentation Build (Docusaurus) | pending at review |
| Backend Tests (Python) | pending at review |
| API Types (OpenAPI -> TypeScript) | pending at review |

Local vitest for `useTownComingUp.test.tsx`, `HomeYourTown.test.tsx`, and `town.test.tsx` passed (50). `npx tsc --noEmit` and `npm run build` in `web_app` succeeded. `web_docs` build succeeded, with a pre-existing broken-anchor warning on `/docs/guides/data-stories`. Browser: Tuscaloosa front page and home showed real Coming up meetings; with `upcoming-meetings` forced to fail, both pages showed "The meetings coming up could not be loaded right now." and Try again. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. A failed load is shown as a load error, not as an empty list.
- Personal data: clean.
- Destructive data changes: clean.
- Privacy and nonprofit neutrality: clean. No new served personal data, and no position on legislation, candidates, or religion.

## Strengths
- The hook contract matches the issue: `{ items, isPending, isError, refetch }`.
- A missing `id` is not pending, so home can still say there is no page.
- A county roll-up still uses the edition and does not fetch.
- Empty copy waits for Coming up to settle on both pages.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `web_app/src/hooks/useTownComingUp.test.tsx` still builds a meeting with `topic_upcoming_id`. After #4571, `meetingsComingUp` keys items by `upcoming_meeting_id`. The success test only checks titles, so it still passes. Updating the fixture would match the current type.
- Home shows the Coming up load error above Top stories, while the town front page shows it in the Coming up column. Both meet the issue; the home placement is a layout difference only.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4620-coming-up-load-error`; PR closes #4620; issue has the four parts |
| Conventional Commits | yes | `fix(town): show a load error when Coming up fails` |
| No fabricated data | yes | Failed load is an explicit error state |
| Docs | yes | `weekly-edition-design.md` and `your-town-pages.md` |
| Tests | yes | Hook tests cover success, pending, failure with Retry, and county roll-up |

## Test Coverage
- `web_app/src/hooks/useTownComingUp.test.tsx`: success, pending, failure and Retry, county roll-up
- Existing `HomeYourTown.test.tsx` and `town.test.tsx` still pass
- Browser happy path and forced-failure path on the Tuscaloosa front page and home
- Page-level tests do not yet assert the LoadError markup; the issue asked for the hook tests

## Verdict
approve-with-nits. Merge when Frontend Build, Documentation Build, Backend Tests, and API Types are green on the latest commit.
