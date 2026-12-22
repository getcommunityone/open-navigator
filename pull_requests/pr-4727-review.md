---
pr: 4727
branch: feat/3244-obituary-directory-pages
title: "feat(web): obituary directory, notice page with reuse drawer, and open-data page"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(web): obituary directory, notice page with reuse drawer, and open-data page

## Summary
Adds the three public obituary pages (`/obituaries`, `/obituaries/:slug`, `/obituaries/open-data`) reading the free public API, and flips `NOTICES_CAN_BE_READ` so the submit form opens (#4255). Nothing is fabricated: an empty answer shows a plain empty state. Tests pass and `tsc` is clean. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 9 (+642 / -5)
- Areas touched: web_app, web_docs
- Commits: db7b56a54 feat(web): obituary directory, notice page with reuse drawer, and open-data page (#3244)
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at review time; read again before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No numbers or notices in served code; the empty state is text only.
- Personal data: clean. Pages show only what the public API serves (already redacted, published only); nothing is stored or logged.
- Destructive data changes: clean.
- Neutrality: the pages are not about legislation, candidates, worship or giving; no give links. Share buttons only link out to share the notice.

## Strengths
- Match snippets render through `highlightSnippet` (no `dangerouslySetInnerHTML`).
- The livestream link is shown only for `http(s)` URLs (tested); the HTML embed escapes text (tested).
- The scope line, URL parameters and API query move together.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The new routes are not in `web_app/src/data/seo/routes.json`, so they are not in the sitemap or footer. Left out on purpose until notices exist.
- `npm run build` was not run locally (timed out in the shell); CI's Frontend Build covers it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3244-...`, `Closes #3244`, four parts present |
| Conventional Commits | Yes | with co-author trailer |
| No fabricated data | Yes | explicit empty state |
| Scope label matches filter | Yes | `scopeLabel` from the same params |
| Match evidence | Yes | `match_snippet` via `highlightSnippet` |
| Docs | Yes | `obituary-module.md` updated |
| Tests | Yes | `ObituaryPages.test.tsx`; `reachable.test.tsx` updated |

## Test Coverage
vitest: 17 passed, 0 failed (ObituaryPages, reachable, ObituarySubmitPage). `npx tsc --noEmit` clean. Empty state, licence badge, copy formats, unsafe link and open-data content are covered. The fetch/effect wiring is not unit tested.

## Verdict
approve-with-nits. Merge once required checks are green.
