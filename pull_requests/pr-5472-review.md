---
pr: 5472
branch: feat/5432-reels-clips-endpoint
title: "feat(reels): serve decision clips from /api/reels and switch the Reels page to them (#5432)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: read-only reviewer subagent (Sonnet), findings verified and fixed by the coordinator (Claude Fable 5.2)
verdict: approve-with-nits
---

# PR Review: feat(reels): serve decision clips from /api/reels and switch the Reels page to them (#5432)

## Summary
The PR adds two served tables (`decision_clip`, `decision_clip_topic`), the endpoint `GET /api/reels`, and moves the Reels
page and the home strip onto it. Before, Reels asked for one topic's clips at a time and showed nothing for most readers.
Now it opens on a clip with a picture, the outcome, the place and a one-line AI summary. The first review round found one
privacy gap (a city council clip about students or a youth group could play), one thin test and one missing test with a
retry bug. All three are fixed on the branch and checked. Nothing blocks the merge.

## Scope of Change
- Files changed: 27 (+1,867 / -235, excluding this review file)
- Areas touched: dbt_project (models, macro, tests, contracts, publish list), packages/hosting (serving list), api
  (route, registration, tests), web_app (page, hook, client, tests, generated types), web_docs
- Commits:
  - ea9c04619, 76536ddc4, 8f9f5352e feat(dbt): the two clip tables, the cap, the repeats rule, outcome and votes
  - aab4c4c70, 29aa39102 feat(api): `GET /api/reels`, outcome and votes, the place filter
  - c87abf23d feat(web_app): Reels and the home strip list clips from `/api/reels`
  - 897873a68, 088ef4939 docs(web_docs): the Reels page
  - 64e5d3b2e, daa1ddec2 fix(dbt): hold young people's moments and USD bodies out of the clips (review fix)
  - 5396c9cf8 fix(web_app): retry a failed page; test follow and paging (review fix)
- Range reviewed: `origin/main...088ef4939`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass on daa1ddec2; runs again on the head commit |
| Documentation Build (Docusaurus) | pass on 5396c9cf8; runs again on the head commit |
| Backend Tests (Python) | runs again on the head commit |
| API Types (OpenAPI -> TypeScript) | runs again on the head commit |
| PR conventions (linked issue) | pass |
| Trusted author | pass |

The merge waits for all four required checks on the head commit.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Six patterns over the diff, 0 matches.
- Fabricated data in a served path: clean. Every field comes from `event_decision`, `event_meeting` or the anchor table.
  A missing outcome, vote count or place stays null and the page leaves it out. Sample values are only in tests.
- Personal data: one gap found and fixed (Should fix 1). The endpoint runs the shared name and address redaction on the
  headline and outcome; seen working in the browser ("Approves landing and steps at (address removed)"). One gap is left
  and logged as #5471 (Nits).
- Unsafe content: the SQL filter (`safe_sql`) and a second check in Python both run; a test covers an unsafe headline
  dropping out of the items and the total.
- Destructive data changes: none. The models are new tables; the dbt hooks only create indexes; the API only reads.

## Strengths
- The clip window is worked out once, in dbt, with the rule in one place (15 to 60 seconds, repeats of a moment dropped,
  one clip per meeting first). The page no longer does arithmetic on turns.
- A failed query answers 503, never an empty list, so the page can tell "no clips" from "could not load".
- Both tables have a primary key and foreign keys declared and tested, and contracts for the published copy.
- The follow button follows the town, which is what the weekly email is built on, and is absent when the record has no
  town, instead of following something the reader didn't choose.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
All three were found by the reviewer, reproduced, and fixed on the branch.

1. `dbt_project/models/marts/decision_clip.sql`: only school bodies were held out. A city council decision whose
   headline names students, a youth group or a child could play as a clip, against "Minors and students" in `AGENTS.md`.
   Fix (`64e5d3b2e`, `daa1ddec2`): a decision whose headline, outcome or statement has a word for a young person is left
   out, with every other decision at the same second of the same video; bodies named "USD" are held out too. The words
   live in one macro (`decision_clip_minor_filters.sql`). Result on the local warehouse: 2,373 clips became 2,325.
   When unsure, the clip is left out: that costs some harmless clips (a "Youth Sports Complex" contract, say) and that is
   the intended side to err on.
2. `dbt_project/tests/assert_decision_clip_is_safe_to_play_5432.sql`: the test re-checked only some of the model's
   exclusions, so a removed rule could pass. Fix: the test and the model read the same macro, and a unit test
   (`decision_clip_holds_out_unsafe_moments_5432`) feeds one row per rule and expects none to come out.
3. `web_app/src/pages/ReelsPage.tsx`: no test covered the follow action or paging, and a next page that failed was never
   asked for again, so the list ended early with "You skipped every clip here." Fix (`5396c9cf8`): `followStep`,
   `nextOffset` and `emptyReelsText` are small functions the page uses, each tested; "next" at the last loaded clip asks
   for the failed page again; a failed load is said before "you skipped every clip". Checked: 28 tests pass in the three
   files.

### 🔵 Nits / suggestions (Minor)
- Following shows each followed town's or topic's 12 newest clips and doesn't load more. Now said in the docs page.
- If one followed town's request fails and another succeeds, the reader sees the clips that loaded and no notice.
- With every loaded clip skipped and a page failed, only the down-arrow key retries. On a phone the reader reloads.
- The sign-in prompt for a signed-out follow is tested as a decision (`followStep`), not as drawn on screen: the test
  environment has no browser.
- `body_name` and `jurisdiction_name` are not run through the name redaction. They are names of governments and their
  bodies, not people.
- A "Presentation by First Last" headline keeps the full name when the person is not in our officials table. 72 of
  12,840 decision headlines have that shape, mostly not people. Logged as #5471.
- `web_app/src/components/reels/reelTopics.ts` is no longer used. It is kept compiling because agents can't remove files
  here; it should be taken out by hand.
- Coverage limits, logged, not defects of this PR: the newest clips (Atlanta, Tuscaloosa) have no town to follow
  (#5470), and only 147 of 2,325 clips carry a topic (#5469).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | #5432 has the four parts; branch and `Closes #5432` match; contract changes are a dated note on the issue |
| Conventional Commits | yes | co-author trailers present |
| No fabricated data | yes | nulls stay null; counts in the docs were recounted after the last data change |
| New Python in `packages/` | yes | only the serving list in `packages/hosting`; nothing added under `scripts/` |
| dbt for transformations | yes | the window, cap, exclusions and numbering are SQL in dbt; the API only reads |
| Naming | yes | `state_code` and `state` both served; no dim/fact names |
| Keys | yes | `decision_clip` PK `event_decision_id`, FKs to `event_meeting` and `jurisdictions`; `decision_clip_topic` PK `(event_decision_id, topic_id)`, FKs to `decision_clip` and `civicsearch_topic` |
| Calendar years | n/a | `meeting_date` is a date |
| Trends are shares | n/a | no trend or comparison is shown |
| Scope label matches filter | yes | "For you" and "Following" each say what they hold; empty states name the reason |
| Match evidence on filtered tiles | n/a | clips are not a filtered search result |
| Tiles open our own pages | yes | the summary line opens `/decisions/<id>`; "Full meeting" is a separate link |
| Neutral words | yes | outcome labels come from the shared `decisionOutcome` helper; counts shown as "6–0" only when both exist |
| Privacy (minors, private people) | yes | after fix 1; #5471 is the logged remainder |
| Content safety filter and test | yes | SQL and Python filters, with a test |
| Docs | yes | `web_docs/docs/development/reels-design.md` |
| Router in both entry points | yes | `api/main.py` and `api/app.py` |

## Test Coverage
- dbt (data specialist's report, final round): `run` PASS=19, `test` PASS=41, including the unit test and the singular
  safety test; 52 Python contract and publish-list tests pass.
- API: `tests/test_api_reels_5432.py`, 15 cases (order, topic, place, both, paging bounds, unsafe headline, shortened
  name, failed query, nulls). Real calls on the branch: `/api/reels?limit=2` answers total 2,325.
- Web: `npx vitest run src/pages/ReelsPage.actions.test.tsx src/utils/reels.test.ts src/pages/ReelsPage.test.tsx`: 28
  passed. Type check on the changed files and eslint: clean (frontend specialist's report).
- Browser, on the final branch at 390 by 844 against the local warehouse: `/reels` opens on a clip with its picture
  (480 by 360), "On hold 6–0", Atlanta, GA, the body and the AI summary; 40 clips walked with the down arrow, all
  different, so paging past 12, 24 and 36 works; "Follow Pickens County" shows on the first clip with a town; no
  sideways scroll; 0 console errors.
- Not checked: a real phone; the Following tab signed in.

## Verdict
**approve-with-nits.** No blocking finding. The three "should fix" items are fixed on the branch. Merge when the four
required checks are green on the head commit. Follow-ups: #5469, #5470, #5471.
