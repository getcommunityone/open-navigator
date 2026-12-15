---
pr: 3887
branch: fix/2887-general-comment-no-position
title: "fix(dbt): general public comment with no item and no candidate vote takes no side"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: coordinator (small diff, read in full; DAG checked with dbt ls)
verdict: approve-with-nits
---

# PR Review: fix(dbt): general public comment takes no side

## Summary
This PR adds the first slice of #2887 (Refs). In `openpublica_meeting_comment`, a Jev `for` or `against` at P ≥ 0.8 becomes `no_position` when the comment names no item and has no word-match vote candidate. That targets the misses the 2026-12-09 hand check found (a ceasefire call or a social media complaint read as "for"). Rule sides, `side_method`, the vote link and every column name are unchanged. `no_position` is already an accepted value. **dbt change: on hold (`hold: dbt rebuild`). The agent doesn't merge it.**

## Scope of Change
- `dbt_project/models/marts/openpublica_meeting_comment.sql` (header, one `exists` column in `linked`, one `case` arm), plus a doc section.

## CI Status
| Check | Status |
|---|---|
| Required checks | see PR checks (CI doesn't build dbt) |
| Local `dbt parse --no-partial-parse` | passes |
| `dbt ls --select openpublica_meeting_comment+` | 21 downstream models, listed in the PR. None reads a changed column shape. |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets, fabricated data, personal data: clean.
- Destructive changes: none. It is a view of the same rows with fewer misread sides.

## Strengths
- The rule uses what the comment points at, because every Open Publica comment shares the same section.
- It is narrow: it only moves Jev for/against readings with nothing to be for or against. Wording-rule sides are untouched.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `side_confidence` on a moved comment is still Jev's probability for the for/against choice, not for `no_position`. It reads as "Jev was this sure", which still holds, but the column description could say so.
- A comment that names an item only in words, with no number and no word-match candidate, now loses Jev's side. The candidate model is the word match, so this should be rare. The labelled sample will show it.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Transformations in dbt | ✅ |
| No contract change | ✅ |
| Downstream checked with the DAG | ✅ |
| Docs with the change | ✅ |
| dbt PR not merged by agent | ✅ `hold: dbt rebuild` |

## Test Coverage
The existing accepted-values test covers `side`. The labelled 100/50 sample on the issue is the real test of the rule and waits for a person.

## Verdict
approve-with-nits. Leave it for the owner's dbt rebuild before merging.
