---
pr: 3847
branch: feat/3362-park-venue-event-finder
title: "feat(places): find park, venue and event names in meeting turns by code"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2)
verdict: approve
---

# PR Review: feat(places): find park, venue and event names in meeting turns by code

## Summary
First slice of #3362: a pure, model-free finder (`llm.mentions.subjects`) that names parks, venues and events in a
turn's text and folds spelling variants. It doesn't change the existing mention extraction, the warehouse, the API or the
UI. The issue's first checks pass as unit tests. Verdict: approve.

## Scope of Change
-  3 files changed, 243 insertions(+)
- Areas touched: packages (llm), web_docs
- Commits: b8749c3 feat(places): find park, venue and event names in meeting turns by code
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Required checks | pending at time of writing; see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data in a served path: none (no served path). Personal data: none (place and event names
  only). Destructive data changes: none.

## Strengths
- Reuses `trim_lead` / `LEAD_STOP` from `patterns.py`, so sentence-start filler is handled the same way.
- Excludes industrial, business and trailer parks.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `Fair` and `Cup` as event words may catch "County Fair" well, but also odd phrases like "World Cup" in passing; the
  place_subject slice can require a minimum meeting count before a subject is shown.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch names issue | Yes | #3362 |
| New Python in packages/ | Yes | |
| No paid model | Yes | regex only |
| Docs with the change | Yes | `meeting-mentions.md` |

## Test Coverage
`test_subjects.py` covers the issue's first checks and edge cases; the mentions suite ran: 32 passed, 1 skipped.

## Verdict
approve.
