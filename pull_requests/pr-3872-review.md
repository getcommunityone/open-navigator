---
pr: 3872
branch: feat/3299-roll-call-parser
title: "feat(ingestion): rules-only roll-call parser for clerk minutes and spoken roll calls"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: python-packages-specialist subagent (read-only, ran adversarial inputs) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(ingestion): rules-only roll-call parser

## Summary
This PR adds the first slice of #3299 (Refs). It is a rules-only parser for officials' roll-call votes, from minutes text and from spoken roll calls, plus a writer for the bronze table, tests and a doc. The reviewer ran adversarial inputs and reproduced six real mis-reads. All six are fixed in the second commit, each with a regression test:
1. Ordinary speech was read as a vote.
2. Name suffixes and initials were split off.
3. A list ran past its line.
4. Label words inside prose were read as list labels.
5. Agenda lines were read as officials.
6. When one name had two different votes, the first was silently kept.

The parser now errs toward missing a vote rather than inventing one. Verdict: approve-with-nits.

## Scope of Change
- Files: `packages/ingestion/src/ingestion/meetings/roll_call.py` (new), `packages/ingestion/tests/test_roll_call_3299.py` (new), `web_docs/docs/development/roll-call-votes.md` (new), plus this review.

## CI Status
| Check | Status |
|---|---|
| Backend Tests (runs packages/ingestion/tests) | see PR checks |
| Frontend Build / Documentation Build / API Types / PR conventions | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The test names other than Williams are placeholders, and the test file says so. Nothing is served.
- Personal data: officials' names and votes only, which are public record. After the fixes, agenda and attendance lines are no longer read as names.
- Destructive changes: none. The table is new and the writer only upserts.

## Strengths
- Code rules only, with no paid model, as the owner asked.
- `matches_tally()` lets a caller hold back a roll call that doesn't add up to the stated tally.
- The bronze grain and primary key match the issue's contract.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
All fixed in the second commit, with tests:
- Ordinary speech ("Mayor Smith, yes we can", "No, I disagree") read as votes. An answer now has to close the call or be the whole next turn.
- Suffixes and initials ("Lee, Jr.", "J. Smith") were split or cut. They now stay with the name.
- A list ran past its line and dropped names. It now ends at the line break unless the line ends with a comma or "and".
- Label words inside prose ("voted in favor:") were read as lists. A label now counts only at the start of a record.
- Agenda lines ("Public Comment: No") were read as officials. A stop list of agenda and attendance words blocks them.
### 🔵 Nits / suggestions (Minor)
- Fixed: a name with two different votes was silently resolved to the first one. It is now dropped.
- A roster check (the meeting government's `person_government` surnames) would be stronger than the stop list. Add it when the mart joins officials.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| New Python in packages/ | ✅ |
| No paid model | ✅ |
| Privacy: officials only | ✅ after the fixes |
| Docs with the change | ✅ `roll-call-votes.md` |
| Conventional Commits, branch names issue | ✅ |

## Test Coverage
26 tests, all passing locally. They cover the known-answer shape, every list layout, spoken roll calls, adversarial prose and speech, suffixes and initials, line breaks, agenda lines, conflicting votes and the writer.

## Verdict
approve-with-nits. Merge once the required checks are green.
