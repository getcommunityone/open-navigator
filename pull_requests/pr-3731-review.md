---
pr: 3731
branch: feat/2565-mcp-plan-your-trip
title: "feat(mcp): plan your trip in help results and scripts"
author: cloud worker 9 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(mcp): plan your trip in help results and scripts

## Summary
Adds `actions.trip_plan` and wires a `trip` block into `local_issue` meetings and `find_help` places, a `getting_there`
line into the resident call/text/email result (beside the script, not in it), and a "Plan how to get there" step to
the family guide. Travel time stays on the person's device: links per mode, no starting point, no computed number. Parking is
only quoted from a record or replaced by a call-the-office line with a real phone, otherwise left out. The versions are
bumped, the docs page is regenerated, and 10 new tests pass locally. Approve with nits.

## Scope of Change
- Files changed: 6 (+~220 / -18)
- Areas touched: packages (mcp-server), web_docs (generated page)
- Commits: feat(mcp): plan your trip in help results and scripts
- Range reviewed: `origin/main..feat/2565-mcp-plan-your-trip`

## CI Status
| Check | Status |
|---|---|
| Required checks | see PR checks on head commit; note the mcp-server tests aren't part of Backend Tests (#3730) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. No travel time is computed. Parking is quoted only from `parking_text`, and the fallback uses a real phone or nothing. The "15 minutes" arrival note is standing advice from the issue, not a measured figure.
- Personal data: clean. No starting point or location is taken or put in a URL (tested). A withheld DV shelter gets no trip.
- Destructive data changes: none.

## Strengths
- Keeps the old `directions_url` field, so existing clients don't break.
- `getting_there` is kept out of the words sent to an official.
- The new family step is credited to Open Navigator, so it isn't presented as SAMHSA's guidance.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- The mcp-server tests are not collected by CI (`pytest.ini` testpaths; package not installed in Backend Tests). They are pre-existing, not caused by this PR, and filed as #3730.
### 🔵 Nits / suggestions (Minor)
- Meetings never get a parking line today, because no served upcoming record carries parking text or an office phone. The `trip_plan` path is ready for when one does.
- `trip_plan` breaks out of the mode loop on the first `None`. All modes share a destination, so this is equivalent to checking once, but reads a little indirectly.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/2565-…`, `Closes #2565`; contract addition recorded as a dated issue comment |
| Conventional Commits | ✅ | |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | |
| Docs | ✅ | script-templates.md regenerated from code |
| Tests | ✅ | 10 new tests; templates/versions tested |
| Context engineering (versioned templates) | ✅ | SCRIPTS/ACTIONS/tool versions bumped |

## Test Coverage
`pytest packages/mcp-server/tests` (Python 3.11, package installed editable): 107 passed, 1 skipped. `ruff check`: only
pre-existing findings in untouched lines.

## Verdict
approve-with-nits. Merge when the required CI is green.
