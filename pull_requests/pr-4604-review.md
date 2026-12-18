---
pr: 4604
branch: fix/4594-close-on-one-segment-pages
title: "fix(web_app): Close returns on one-segment sub-pages such as where-towns-stand and decision-stance"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve
head_sha: e5b6ef3a9
---

# PR Review: Close returns on one-segment sub-pages such as where-towns-stand and decision-stance

## Summary
After #4583, `showsPageClose` hid Close on every one-segment path. That removed Close from `/where-towns-stand` and `/decision-stance`. This change names the hubs in `HUBS` and shows Close on every other path, including those two one-segment sub-pages. Stories still keep their own Close. The unit tests cover the hubs and the two sub-pages the issue names. Local browser checks matched that. Verdict is approve.

## Scope of Change
- Files changed: 3 (+71 / -12)
- Areas touched: web_app, web_docs
- Commits: e5b6ef3a9 fix(web_app): show Close on one-segment sub-pages
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | in progress at review |
| Documentation Build (Docusaurus) | queued at review |
| Backend Tests (Python) | in progress at review |
| API Types (OpenAPI -> TypeScript) | queued at review |

Local `npx vitest run src/lib/pageClose.test.ts` passed (11 tests). Local `npx tsc --noEmit` passed. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No figures are shown or changed.
- Personal data: clean.
- Destructive data changes: clean.

## Strengths
- The rule matches the issue Contract: same `showsPageClose` signature, named `HUBS` set, used only by `Layout.tsx`.
- The regression tests name `/where-towns-stand` and `/decision-stance`.
- The #4568 docs section now describes the hub list and that those hubs are reached from the site menu or the footer.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- One-segment pages that are not hubs, such as `/browse-causes` and `/unsubscribe`, now show Close. That follows the named-hub rule. No change required for this issue.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4594-close-on-one-segment-pages`; PR closes #4594; issue has the four parts |
| Conventional Commits | yes | `fix(web_app): show Close on one-segment sub-pages` |
| No fabricated data | yes | |
| New Python in packages | n/a | |
| Docs | yes | `site-look-and-navigation.md` updated in the same change |
| Tests | yes | `pageClose.test.ts` would have failed on the old segment count |

## Test Coverage
- `pageClose.test.ts`: hubs hidden; sub-pages including the two one-segment paths shown; stories still hidden.
- Browser: Close present on `/where-towns-stand?topic=data-centers` and `/decision-stance?state=AL`; Close from decision-stance went to `/?state=AL`; `/browse-topics` and `/search` hid Close; `/browse-topics/all` still showed Close.

## Verdict
approve. Merge when Frontend Build, Documentation Build, Backend Tests, and API Types are green on the latest commit.
