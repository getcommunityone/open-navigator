---
pr: 4004
branch: feat/3912-community-site-takedown
title: "feat(api): takedown request hides a hosted community site at once"
author: claude (cloud worker 4, round 5)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(api): takedown request hides a hosted community site at once

## Summary
Adds `POST /api/community-sites/{jurisdiction_id}/takedown` and the app-owned `public.community_site_takedown` table. A request hides the page at once: the detail route answers 410 with no page content and the list leaves it out. Repeat requests are no-ops, an unknown place is a 404 that stores nothing, and the reason is never logged. Review caught that the first commit declared a foreign key to `public.jurisdictions`, which is a view in the default serving mode, so the lazy `CREATE TABLE` would have failed on every request. The second commit removes it, and the route's own id check stays. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 4 (api, tests, web_docs)
- Commits: feat(api): takedown request hides a hosted community site at once; fix(api): no foreign key from community_site_takedown to the jurisdictions view

## CI Status
| Check | Status |
|---|---|
| Frontend Build | see the PR checks |
| Documentation Build | see the PR checks |
| Backend Tests | see the PR checks |
| API Types | see the PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. A hidden page serves no content.
- Personal data / privacy: clean. No contact is collected; the reason is stored for review and never logged.
- Destructive data changes: none. `CREATE TABLE IF NOT EXISTS` only.

## Strengths
- It honours "Correction and removal": hidden at once, no verification hurdle.
- The partial unique index makes the request idempotent at the database level.

## Findings
### 🔴 Blocking (Critical)
None. (A foreign key to a view was found and fixed in this PR.)

### 🟡 Should fix (Important, non-blocking)
- Anyone can hide any page with no sign-in or rate limit, so a script could take down every hosted page. The effect can be undone (an admin restores it) and the rule asks for an immediate hide, so this does not block. A rate limit or abuse alert is filed as a follow-up issue.

### 🔵 Nits / suggestions (Minor)
- The fake `Conn` in `tests/test_api_community_sites_2754.py` skips recording takedown queries to keep the existing call-count asserts. A comment there explains why.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch name | Yes | #3912 |
| Conventional Commits | Yes | |
| Keys | Partial | PK declared; no FK, because the target is a view (stated in the PR and the doc) |
| Correction and removal | Yes | hidden at once |
| Admin pages in agile-navigator | Yes | restore UI left there |
| Docs with the change | Yes | `hosted-community-websites-design.md` |

## Test Coverage
- `tests/test_api_community_site_takedown_3912.py`: 7 pass. With the community sites, governing and person-claims tests: 43 passed (Python 3.11).

## Verdict
approve-with-nits. Merge once the required checks are green.
