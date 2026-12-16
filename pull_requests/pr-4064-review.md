---
pr: 4064
branch: feat/2767-save-page-queue-ui
title: "feat(website-lookup): \"Save a page\" queue on the website lookup admin page"
author: jcbowyer (cloud worker 3)
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 3)
verdict: approve-with-nits
---

# PR Review: feat(website-lookup): "Save a page" queue on the website lookup admin page

## Summary
Adds admin-only API routes over the existing save-a-page queue (#3953) and a Save a page view on
`/admin/website-lookup`: one task at a time with its link, what to look for, a paste box, Submit/Skip/Back to the
queue, Previous/Next to do, progress, and the links a save yielded. Refusals (bot-check, empty, over-long, already
saved) come back as 422/409 with the queue's own reason, and nothing is written. Tests fake the queue and store; no
network or database. Approve with nits.

## Scope of Change
- Files changed: 12 files changed, 781 insertions(+), 5 deletions(-)
- Areas touched: api, packages (scrapers docstring), web_app, web_docs, tests
- Commits: 93d9792 feat(website-lookup): "Save a page" queue on the website lookup admin page
- Range reviewed: `a598a8200..93d9792`

## CI Status
| Check | Status |
|---|---|
| Frontend Build, Documentation Build, Backend Tests, API Types, PR conventions | read from the PR before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (counts and links come from the store; an empty queue says so).
  Personal data: clean; directory pages list governments, and the paste is never logged. Destructive data changes:
  clean; the store creates its table if missing and never deletes.
- Scraping rule: nothing fetches a page; a pasted bot-check page is refused, which keeps the "person saves it in their
  own browser" path from AGENTS.md.

## Strengths
- Stays in this repo under the #3473 exception (warehouse + this machine's `data/cache`).
- Only http(s) task URLs become links, so a bad cache record can't inject a `javascript:` link.
- The batch keyboard shortcuts are switched off while the queue is open, so typing "v" can't submit a batch paste.
- Lazy import of `scrapers` keeps the API starting where that package isn't installed.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- The API tests fake the queue module; the real queue's semantics are covered by
  `packages/scrapers/tests/test_save_page_queue.py`, but no test runs the routes against the real module, because CI's
  backend job doesn't install `scrapers`.
- After a save the view stays on the saved task (to show what it yielded); the person clicks Next to do. A small
  auto-advance could come later if it proves slow.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch and PR name it | ✅ | `feat/2767-…`, `Refs #2767` |
| Conventional Commits | ✅ | |
| Admin pages live in agile-navigator | ✅ | #3473 exception (warehouse + data/cache) |
| No bot-check bypass | ✅ | bot-check pastes refused; nothing fetched |
| OpenTelemetry spans (API and client) | ✅ | `admin.save_page.*`, `withSpan` |
| Docs with the change | ✅ | `data-sources/google-website-lookup.md` |
| dbt untouched | ✅ | no hold needed |

## Test Coverage
`tests/test_api_save_page_queue_2767.py` (admin-only, next/what to look for/progress, submit and resave 409, bot-check
and empty refusals write nothing, skip/reopen/previous/404, 503 without a database);
`SavePageQueue.test.tsx` (task view, saved view, no non-http link, empty queue); `savePageQueue.test.ts` (helpers).

## Verdict
approve-with-nits: ready to merge once the required checks are green.
