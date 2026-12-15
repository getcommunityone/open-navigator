---
pr: 3733
branch: feat/2762-community-governing
title: "feat(web): community pages say which town or county governs them"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 6), against .claude/review-rubric.md
verdict: approve-with-nits
---
# PR Review: feat(web): community pages say which town or county governs them

## Summary
The place page's jurisdiction detail (`/api/jurisdictions/{id}/bodies`) now carries the governing place from
`jurisdictions` (#2753). The page says, in plain words, which town or county governs a community, and keeps the
Census reason behind the ⓘ. It shows the governing place's bodies and meetings instead of an empty section. Older
served copies degrade to nulls. Tests cover a community, a government and the fallback. Approve with nits.

## Scope of Change
- Files changed: 6 (API route + test, web helper, component + test, docs)
- Areas touched: api / web_app / web_docs
- Commits: feat(web): community pages say which town or county governs them
- Range reviewed: `origin/main..feat/2762-community-governing`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. The names come from `public.jurisdictions`; no figures are added.

## Strengths
- UX rule "plain words up front, the technical description behind the ⓘ" is followed literally.
- The nested `PlaceGovernance` is capped at one level (`followGoverning={false}`), so a cycle can't loop.
- The scope label still names the place in the URL: the heading for the nested section names the governing place.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `api/routes/governing_bodies.py`: the new `Optional[...]` fields match the file's existing style, which ruff's UP045 flags across the file (pre-existing).
- `governing_basis` may be `consolidated_city` (#2777) besides the issue contract's two values. The PR body notes it.
- The meeting-documents list lower on the page still reads the community's own id (usually empty). The governing place's bodies above give the meetings. If the owner wants that list to follow the governing place too, it's a small change.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2762-...`, `Closes #2762` |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| Scope label matches filter | ✅ | |
| Docs | ✅ | governing-bodies.md |
| Telemetry | ✅ | existing span |
| Tests | ✅ | API (community, government, fallback) and frontend |

## Test Coverage
`pytest tests/test_api_community_governing_2762.py tests/test_api_governing_bodies.py` (8 passed), `npx vitest run
src/components/bodies` (9 passed), `npx tsc --noEmit`. No browser run against the warehouse.

## Verdict
approve-with-nits: merge when the required checks are green.
