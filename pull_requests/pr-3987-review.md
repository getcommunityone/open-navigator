---
pr: 3987
branch: feat/237-ordinance-detail-page
title: "feat(web_app): ordinance detail page at /ordinances/:ordinanceUid"
author: claude (cloud worker 4, round 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(web_app): ordinance detail page at /ordinances/:ordinanceUid

## Summary
Adds the CORE-1.1.3 detail page at `/ordinances/:ordinanceUid`, reading `GET /api/ordinances/{uid}` (#3950). It shows identifier, title, the status in plain words (or the source's own wording labelled as such, never a guess), dates, full text, the source link and amendments with their own source links. `available:false`, 404 and errors each get a plain message, and nothing is invented. Until the marts are published the page shows "Ordinance records aren't published yet". Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (+345 / -2)
- Areas touched: web_app, web_docs
- Commits: 9240d2b feat(web_app): ordinance detail page at /ordinances/:ordinanceUid

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see the PR checks |
| Documentation Build | see the PR checks |
| Backend Tests | see the PR checks (no backend change) |
| API Types | see the PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. Missing values read "Not reported"; no stand-in text or numbers.
- Personal data / privacy: clean. Public law text only.
- Destructive data changes: none.

## Strengths
- Only `http(s)` source links render (`safeUrl`), so a bad `source_url` can't become a `javascript:` link.
- Null status falls back to `status_raw` with "(the source's wording)", matching the no-guess rule in `ordinance-schema.md`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- Response types are hand-written in `web_app/src/api/ordinances.ts`; regenerate `api.types.ts` (`npm run gen:api`) next time it is refreshed and switch to the generated type.
- The plain error state has no test of its own (the 503 rethrow is tested at the client).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #237 |
| Conventional Commits | Yes | |
| No fabricated data | Yes | explicit unavailable / not-found states |
| Docs with the change | Yes | `ordinance-schema.md`, "Detail page (CORE-1.1.3)" |
| Charts in ChartFrame | n/a | no chart |

## Test Coverage
- `web_app/src/pages/OrdinanceDetail.test.tsx`: 5 pass (full ordinance with amendments, null status, `available:false`, 404, 503 rethrown). `tsc --noEmit` and `npm run build` pass.

## Verdict
approve-with-nits. Merge once the required checks are green.
