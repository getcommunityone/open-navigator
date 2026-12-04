---
pr: 1713
branch: feat/1711-hates-loves-strong-lean
title: "feat(stories): \"hates\" and \"loves\" only when the public's lean is strong and well supported"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: read-only subagent (Sonnet) and coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(stories): "hates" and "loves" only when the public's lean is strong and well supported

## Summary

The PR carries out the owner's decision of December 3, 2026 (#1711): a story headline says "hates" or "loves" only when
the public spoke in at least 20 meetings at the scope and at least 70% of them leaned one way; a smaller majority reads
"mostly opposes" or "mostly supports". It works: on the live counts the national title is unchanged (283 of 341) and
Texas reads "mostly opposes" (17 of 18). The review found one Important gap, a national "loves" under the 50-meeting
floor, and it is fixed on the branch with a test that failed first.

## Scope of Change

- Files changed: 13 (+249 / -32 before the review fix), plus this review file
- Areas touched: web_app, web_docs
- Commits:
  - ad894327 feat(stories): "hates" and "loves" only when the public's lean is strong and well supported
  - a docs commit saying where the rule is shown
  - a follow-up commit with the review fix below
- Range reviewed: merge base with `main`..ad894327 and the docs commit

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | re-runs on the head commit |
| Documentation Build (Docusaurus) | re-runs on the head commit |
| Backend Tests (Python) | re-runs on the head commit |
| API Types (OpenAPI -> TypeScript) | re-runs on the head commit |
| PR conventions (linked issue) | pass |

Local, on the head commit: `npx vitest run` 139 files and 1,191 tests pass; `npx tsc --noEmit` clean; `npx eslint` on
the changed files 0 errors. The `e2e/` checks were not run (they need the local API).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. The two thresholds are named constants. The sentence under the map is built
  from them. Test counts are test stand-ins and stay in tests.
- Personal data, privacy and data ethics: clean. No person is involved.
- Destructive or bulky data changes: clean.

## Strengths

- One function decides (`positionTemplate`), so a place's own conclusion and a broader scope's headline shown beside
  a thin place follow the same rule on the broader scope's own counts.
- The comparison `count / of >= 0.7` was checked against the integer form for every pair with 20 to 2,000 meetings:
  no mismatch, including 14 of 20.
- The evidence check that can rewrite a stance headline still reads a "loves" title as a stance on the for side.
- All 12 changed expectations follow from their fixtures (under 20 meetings, under 70%, or a legacy rule with no
  share). None was changed only to pass.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`web_app/src/utils/storyCaption.ts:408`, the lower tier. Fixed on the branch.** The lower tier (5 to 49 meetings
   nationally) removed `hates` from its copy but left `loves`. With 14 for, 3 against and 3 split (20 meetings) the
   country read "America loves data centers.", under the national floor of 50 the docs say still applies. Verified by a
   test that failed with exactly that title. Fix made: the lower tier drops `loves` too; three tests cover the floor
   for both verbs.

### 🔵 Nits / suggestions (Minor)

1. **`web_app/src/utils/dataStory.ts:143` and `storyConclusion()`.** The fixed sentence "America hates data centers."
   can still be returned from counted speakers alone. Nothing renders it (no component calls `useStoryConclusion`;
   `DataStory.tsx:171` only gates a query). Dead copy that would bypass the rule if wired up: #1714.
2. **`positionClaim`** still keys its basis wording on `copy.hates`. Harmless: the sentence ("the public was against
   … in N of M meetings where it spoke") is neutral and doesn't use the verb.
3. **"America loves data centers."** reads oddly, but it mirrors "hates" as the owner asked, and it needs 70% of at
   least 50 meetings nationally.
4. **The tests were written after the change**, not before. The PR says so and shows they guard the rule: with the
   constants loosened, 8 of 16 failed.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/1711-hates-loves-strong-lean`; `Closes #1711`; the issue has the four parts and records the owner's decision; the follow-up is #1714 |
| Conventional Commits | Yes | `feat(stories): ...` and `docs(web_docs): ...` with the co-author trailer |
| No fabricated data | Yes | Scan clean; no caption states a zero (existing rule, untouched) |
| Docs | Yes | A dated decision section and a thresholds row in `development/story-captions.md`; `guides/data-stories.md` |
| Tests | Yes | Both sides of both thresholds, the Texas case, "loves", the borrowed headline, the national floor, the note |
| Python, dbt, naming, keys, years, scope label, match evidence, telemetry | n/a | Frontend and docs only |

## Test Coverage

Unit tests cover the rule and its boundaries, the legacy rules never saying "hates", counted speakers alone giving no
stance title, and the sentence under the map. Checked by hand in a browser against the live API: the national and
Texas titles and the sentence under the Overview map. Not covered: the home page and the topic stories in a browser;
page titles or share text built outside `web_app/`.

## Verdict

approve-with-nits. The Important finding is fixed on the branch. Merge when the required checks are green on the head
commit.
