---
pr: 3210
branch: fix/3191-redact-name-words
title: "fix(dbt): transcript filter redacts the name words instead of hiding whole sentences (#3191)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator, an adversarial privacy reviewer subagent (two passes, about 545 probes) and a data-dbt code reviewer subagent (Sonnet)
head_sha: ec07c9deafda03ca2430d9944bc2224448a55d5e
verdict: approve
---

# PR Review: fix(dbt): transcript filter redacts the name words instead of hiding whole sentences (#3191)

## Summary
The speaker-turn transcript now replaces only the words the allowlist name filter can't prove safe with "[name]", and
serves the rest of the turn. A turn is held back whole only when the filter can't tell which words are the name. The
redacted text must pass the same allowlist check again before it is served. The scan also closes the shapes that served
a full name on main ("Lee, Henry", 'Henry "Lee" Walker', "Henry I. Pruitt", "Phil Campbell" and the rest of the #3164
probe set). Map quotes keep whole-quote holding, and that decision is recorded. Turns held back whole fell from 35,993
(24.1%) to 234 (0.2%) of 149,367. Privacy was reviewed adversarially in two passes. Every leak the first pass found is
fixed and covered by fixtures. What still passes is documented as accepted gaps: none is a full name in one run or
chain. Verdict: approve.

## Scope of Change
- Files changed: 12 (macros, two marts, schema yml and ODCS contract, two fixture tests, the transcript component and
  its test, docs, this review)
- Areas touched: dbt_project, web_app, web_docs
- Commits: ec07c9dea fix(dbt): transcript filter redacts the name words ...; e4e9aee6a docs(pr-3210): auto-write rubric
  review (overwritten by this file); plus the review commit (two review fixtures and this file)
- Range reviewed: `06553cbae..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pass |
| Documentation Build | pass |
| PR conventions | pass |
| Backend Tests | pending at review time |
| API Types | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (the pre-commit secret hooks passed, and the diff has no credentials).
- Fabricated data in a served path: clean. The fixture strings live only in the dbt tests. The counts in the docs and
  the PR come from read-only queries and the local build.
- Personal data: the change serves more text, so this was the focus.
  - Every served turn passes the allowlist re-check.
  - No turn served on main was held back, and 491 turns served on main are now redacted.
  - I read a sample of 50 changed lines in the private warehouse: 40 newly served redacted turns and 10 newly redacted
    ones. None holds a private person's full name. I don't quote them here.
  - `assert_meeting_reading_turn_no_heard_private_name` passes on the rebuilt mart.
  - The marts stay NON_SERVING for Neon and Lakebase.
- Destructive data changes: none. Only the two named marts were rebuilt locally, with no `+` selector.

## Strengths
- The redaction never decides alone. The served text is re-checked with the same allowlist, so "served" still means
  "passes the check".
- Every flagged spelling is replaced everywhere in the turn, so a name that is flagged once can't reappear later
  ("Randall Pruitt spoke. Pruitt said no." serves "[name] spoke. [name] said no.").
- The 52 probe strings from the #3164 review are fixtures now, each with the exact text the transcript serves. So are
  the adversarial review's leak shapes.
- Performance: an `offset 0` fence and a `materialized` CTE stop the planner from copying the scan into each use. The
  full mart builds in about 10 minutes. Before the fix, a draft took 11 times as long per video.

## Findings
### 🔴 Blocking (Critical)
None. The adversarial reviewer's first pass found full names getting through in six shapes on the first draft:
- "Henry I Walker" (an "I" with no dot);
- particles missing from the list (do, ter, zu ...);
- hyphenated names ("Henry-Walker");
- a proof word before the name ("County Commissioner Phil Campbell", "Board Member Susan Moore");
- "Marion Parish";
- civic words that are names ("Don Street", "Meta Good").

It also found official roster chains ("Henry, Smith"), lookalike letters, and ways around the "my name is" cue. All were
fixed before this review, with fixtures. The second pass confirmed the fixes and found "Henry, I, Walker", which is
fixed too.

### 🟡 Should fix (Important, non-blocking)
1. **Place lists are masked** (`meeting_reading_name_filter.sql`, `wj.name_word` and the chain rule). A safe lone
   place name counts as a name word in a chain, so "Northport, Tuscaloosa and Cottondale" serves "[name], [name] and
   [name]". This is deliberate: it can't be told apart from a reversed name ("Lee, Henry"), and privacy wins. **Fixed
   as a pinned behaviour:** fixture `place list masked`, and the docs list it as over-redaction to tune.

### 🔵 Nits / suggestions (Minor)
2. The mart passes `official_words` to `mr_turn_text_redact`, but the fixtures only exercised the fallback branch.
   **Fixed:** the turn fixture test now runs both branches and asserts they give the same text.
3. The mask collapse lets dots and quotes merge masks, so "Thank you [name]. [name] voted" becomes "[name] voted". It
   is safe, but a sentence boundary is lost. Left as is.
4. A flagged single letter (an initial) is replaced everywhere, so "Plan B" becomes "[name]" in the same turn.
   Over-redaction only. Left as is.
5. A dot after a title counts as a sentence end for the one-word-sentence rule. This only joins more chains (it
   over-flags). Left as is.
6. Accepted gaps, listed in the docs (#3116):
   - a digit or an ordinary lower-case word between name parts;
   - a sentence end between the parts;
   - a lower-case name after "I am" or "this is", or in a text with no capital;
   - a hyphenated name with a lower-case part;
   - a lone surname opening a sentence or after a title;
   - a government name that is also a person's, ending on a body word ("Phil Campbell Police").

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `fix/3191-redact-name-words`, `Closes #3191`; the issue has the four parts |
| Conventional Commits | yes | with the co-author trailer |
| No fabricated data | yes | counts measured; fixtures test-only |
| New Python in `packages/` | n/a | no Python |
| dbt for transformations | yes | all logic in macros and marts |
| Naming / Keys | yes | no new columns; PK and FKs unchanged; `text_filter` gains `redacted` per the issue contract |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | |
| Docs | yes | `meeting-reading-tables.md`: the rules, the quote decision and the counts; the decision is also a dated comment on #3191 |
| ODCS | yes | `python -m models.odcs --write` regenerated `meeting_reading_turn.odcs.yaml` |
| Privacy (AGENTS.md) | yes | adversarial review in two passes, a 50-line sample read, re-check invariant |
| Tests | yes | probe and redaction fixtures; a vitest case for "[name]" |

## Test Coverage
- `dbt build --select meeting_reading_turn meeting_reading_side assert_meeting_reading_name_filter_fixtures
  assert_meeting_reading_turn_filter_fixtures`: PASS=35, ERROR=0. This covers every test on both marts. Both fixture
  tests were re-run read-only after the review fixtures: 0 rows.
- Mutation check: changing one expected redaction, or adding a forbidden word that is present, makes the fixture test
  return rows.
- `npx vitest run src/components/SpeakerTurnTranscript.test.tsx`: 6 passed. `npx tsc --noEmit`: clean.
- The meeting page needed no code change: the turn component already shows text as written. Only the ⓘ copy changed.

## Verdict
**approve.** No blocking findings. Merge once Backend Tests and API Types are green.
