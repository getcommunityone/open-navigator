---
pr: 4578
branch: fix/4569-decision-page-outcome-ai-voice
title: "fix(decisions): label the outcome, say when only discussed, flag the AI and machine transcript, keep goals out of our voice (#4569)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: subagent (general-purpose, api + frontend briefs) and coordinator (Claude Code cloud session)
verdict: approve-with-nits
---

# PR Review: fix(decisions): label the outcome, say when only discussed, flag the AI and machine transcript, keep goals out of our voice (#4569)

## Summary

The decision page now labels its outcome chip ("Outcome: X" / "Outcome: not recorded"), says "What was discussed" for
discussion-only outcomes, puts the AI notice first, flags machine transcripts on speaker turns and caption cues, and the
API drops or trims sentences in `why_it_matters` / `big_picture` that state a goal or judgement in our own voice. Every
"Done when" line of #4569 is met. The review found two real defects in the serve-time filter; both are fixed on this
branch (commit "fix(decisions): keep decimals whole when trimming a trailing clause…") with regression tests. Verdict:
approve-with-nits.

## Scope of Change

- Files changed: 12 (+493 / -44, excluding this review file)
- Areas touched: api, web_app, web_docs, prompts, packages/llm (tests)
- Commits:
  - afd6eb9 fix(decisions): label the outcome, say when only discussed, flag the AI and machine transcript, keep goals out of our voice (#4569)
  - 43076c9 Merge remote-tracking branch 'origin/main' (branch was behind)
  - review fix commit (this review)
- Range reviewed: `origin/main..fix/4569-decision-page-outcome-ai-voice`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | failed on afd6eb9 and 5868d22: `DecisionDetail.test.tsx` failed to load on Node 20 because it pulled in `DocumentViewer` → react-pdf, whose pdfjs calls `Promise.withResolvers` (Node 22+). Fixed by mocking `DocumentViewer` as the other page tests do; passes under Node 20.20.2 locally. Re-run on the new head |
| Documentation Build | pass on afd6eb9; re-run on the new head |
| Backend Tests | pass on afd6eb9; re-run on the new head |
| API Types | pass on afd6eb9; re-run on the new head |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: no constants added. The trailing-clause trim could garble a real number (Should fix 1, fixed).
- Personal data / privacy: clean; test fixtures are public meeting records.
- Nonprofit and neutral: an improvement; new UI strings are plain and measured.
- Destructive or bulky data changes: none.

## Strengths

- The filter never rewrites AI text: a sentence is kept, trimmed of a trailing clause, or dropped; quotes and attributed speech are always kept.
- Tests use the real Hancock County values that prompted the issue.
- The prompt rule and the serve-time filter move together, with a docs page explaining both.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking) — both fixed on this branch

1. `api/neutral_voice.py` `_TRAILING_CLAUSE` used `[^.!?]*`, so it stopped at a decimal point inside the clause.
   "The fee rises to $4.50, ensuring the fund covers 2.5 years of repairs." was served as "The fee rises to
   $4.50.5 years of repairs." Verified by running the function. Fixed: the clause now runs to the end of the sentence;
   tests `test_trailing_clause_with_a_decimal_keeps_the_number_whole` and `test_trailing_clause_keeps_the_following_sentence`.
2. `drop_site_voice_sentences` could leave a dict whose only filled fields were emptied. `DecisionDetail.tsx`
   `isEmpty()` treats that dict as non-empty, falls back to `JsonValue`, and draws bare "Why It Matters" / "Big Picture"
   headings. Fixed in the API: a smart_brevity with no text left is served as `null`; test
   `test_smart_brevity_with_nothing_left_is_none`.

### 🔵 Nits / suggestions (Minor)

- `api/neutral_voice.py` `_JUDGEMENT` matches `ensur(e|es|ing)` anywhere, so plain statements of what a measure does
  ("The ordinance ensures 20% of new units are affordable.") are dropped. It hides a fact rather than inventing one.
- "aims to" is named in the issue, but "The plan aims to balance growth and parks." is kept (`balanc` needs
  "with"/"against").
- `DecisionDetail.tsx` `NO_ACTION_RE`: "Reviewed and accepted" reads as discussion-only, because "accept" isn't in
  `ACTION_RE`.
- `tests/test_api_decision_site_voice.py:94`: ruff DTZ001 (naive `datetime`) in a test fixture.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `fix/4569-…`, `Closes #4569`, issue has the four parts |
| Conventional Commits | Yes | |
| No fabricated data | Yes | after Should fix 1 |
| New Python in `packages/` | Yes | the new module is API code in `api/` |
| Docs | Yes | `web_docs/docs/development/decision-page-wording.md`, `reader-reports.md` |
| Tests | Yes | every behaviour change has a test |

## Test Coverage

Run locally: `pytest tests/test_api_decision_site_voice.py` (16 passed, Python 3.11 with CI's dependencies),
`packages/llm/tests/test_policy_prompt_neutral_voice.py` (3 passed), full `npx vitest run` in `web_app` (467 files
passed), `vitest` on `DecisionDetail.test.tsx` and `MeetingPlayer.test.tsx` (22 passed).

## Verdict

approve-with-nits. The two should-fix defects are fixed on the branch; merge once the required checks pass on the new
head.
