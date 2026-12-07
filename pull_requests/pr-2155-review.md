---
pr: 2155
branch: chore/1372-delete-home-topic-strip
title: "chore(home): delete unused HomeTopicStrip"
author: claude (agent session)
reviewed_at: 2026-12-06
reviewer: coordinator
verdict: approve
---

# PR Review: chore(home): delete unused HomeTopicStrip

## Summary
This deletes the `HomeTopicStrip` component, which nothing imported after #1371, and its now-dead CSS in `HomeV9.tsx`, and updates the four docs that still described the strip. A clean dead-code removal. The checks pass, and no live class lost its styles.

## Scope of Change
- Files changed: 6 (+5 / -354)
- Areas touched: web_app / web_docs
- Commits: a1ae4fe chore(home): delete unused HomeTopicStrip (#1372)
- Range reviewed: `61324da..a1ae4fe`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean. Personal data: clean. Destructive data changes: none (code only).

## Strengths
- Every removed selector is scoped to the strip's own classes: `.home-topics*`, `.home-topic`, and the strip's tile parts and states (`.home-topic.is-on`, `.home-topic.is-picked`, …). Verified by listing the removed selectors. `.is-picked` stays in use by `SitesTimelinePanel` under its own rules. The title control's `.home-topic-word`, `-select`, `-blank`, `-tail` and `-last` (in `styles/home-place.css`) and `.home-topic-companies*` are untouched.
- The docs are updated in the same PR.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
None.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `chore/1372-…`, `Closes #1372` |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| Docs | Yes | Four `web_docs/docs/development/` pages updated |
| Tests | n/a | Removal only; tsc, vitest and build guard against a lingering import |
| Others | n/a | |

## Test Coverage
`tsc --noEmit` clean; `vitest run` 1696 passed; `npm run build` OK.

## Verdict
approve. Merge once the required CI is green.
