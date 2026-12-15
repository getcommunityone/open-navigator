---
pr: 3599
branch: feat/3595-frame-cards
title: "feat(frames): problem statements, cause and moral evaluation per speaker, and For / Against cards"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (agent; no reviewer subagent available in this run), over the github-actions heuristic pass
head_sha: 5bcb9cc60 (then a merge of origin/main and this update)
verdict: approve-with-nits
---

# PR Review: feat(frames): problem statements, cause and moral evaluation per speaker, and For / Against cards

## Summary

The PR builds the frame-analysis design (#3583) end to end for #3595. It adds a neutral problem statement to the 7
active topics (`curated_topics.problem_statement`, served on `topic_question` and the question-readings API), the 15
everyday frame names (`policy_frame.everyday_label`, carried to `topic_question_reason` and `topic_place_reason`), a
per speaker-side `cause` and `moral_evaluation` in the side-reason classifier (`side-reasons-v2`) and the meeting digest
(prompt version 2), the card grain (`topic_place_reason`) with a fixed-rule representative judgment and a new
`topic_place_reason_person` table, card fields on the API, and red Against / green For cards on the topic card and the
Divided popup. No paid call was made; the free `count_tokens` estimates rose by about 18% for the side reasons and
about 4% for the digest. Tests, typecheck, build, dbt run and test on the named models, ODCS and a rolled-back SQL run
all pass locally. Verdict: approve with nits.

## Scope of Change

- Files changed: 43 (35 excluding generated contracts, `api.types.ts` and this file; +1,525 / -293)
- Areas touched: api / web_app / web_docs / dbt_project / packages / prompts
- Commits:
  - 2416de875 feat(frames): problem statements, cause and moral evaluation per speaker, and For / Against cards
  - 8261c8706 feat(frames): ODCS contracts, docs and formatting for the For / Against cards
  - 39335a50f docs(pr-3599): auto-write rubric review [skip review] (the bot)
  - 93162b224 fix(llm): cause and moral evaluation never mention a speaker's personal details
  - 5bcb9cc60 docs(contracts): list topic_question_reason.policy_frame_id among the left-out keys
  - plus merges of origin/main and of the bot's commit
- Range reviewed: `f6f968beb..9ac62cfea`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pass on 5bcb9cc60 |
| Documentation Build | pass on 5bcb9cc60 |
| Backend Tests | pass on 5bcb9cc60 (failed on b6ee22904: the new left-out key `topic_question_reason.policy_frame_id` was not listed in `data-contracts.md`; fixed in 5bcb9cc60) |
| API Types | pass on 5bcb9cc60 |
| PR conventions | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No keys, tokens or credentialed URLs in the diff.
- **Fabricated data in a served path:** clean. The 7 problem statements are hand-written descriptions of what each topic
  is, with no facts or numbers, as the issue asked. The UI never invents a sentence: a card with no served judgment shows
  the reason list's own words, one with no people served shows the plain count, and empty sides keep their existing
  explicit lines. Test stand-ins stay in test files.
- **Personal data:** clean. People are only public speakers already served by `meeting_reading_side` ("First L." or
  null, shown as "A resident"); the applicant is shown as "The applicant", never by name. `cause` and
  `moral_evaluation` are dropped when they hold a `[name]` mark, kept only beside a main evidence quote that passed the
  word-for-word check and is served, and the prompts forbid naming anyone or mentioning a speaker's own health, family,
  money or home (93162b224). Digest `cause` / `moral_evaluation` stay in gold like its quotes.
- **Destructive data changes:** none. Two `ALTER TABLE seeds.* ADD COLUMN IF NOT EXISTS` locally (the documented seed
  gotcha), then named-model dbt runs; no `+` selectors, nothing deleted.

## Strengths

- The card pick is deterministic SQL (shortest served evidence, then shortest judgment, then side id); no extra model
  call, and the people list puts the card's own speaker first.
- The placing logic moved into one intermediate view, so the counts and the people can't drift apart.
- The API degrades on an older serving copy: missing card columns fall back to the plain reasons, a missing person table
  or problem column gives empty fields. Tests cover all three.
- Versions were bumped (`side-reasons-v2`, digest file version 2 and hash), and nothing had been paid under v1.
- A rolled-back transaction with three synthetic tags on real sides checked the representative pick, the
  served-evidence rule (a failed quote dropped that speaker's judgment) and the people ranking.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- **Officials are not on the cards.** The issue text says "officials by name and role", but side reasons tag only
  public speakers (#3566), so `topic_place_reason_person` holds residents and applicants. The `display`/`role` contract
  leaves room for officials if they are tagged later. Verified in `int_topic_place_reason_speaker.sql`
  (`speaker_group = 'public'`, `speaker_check <> 'official_or_staff'`).
- **The cards stay empty until the paid pilot runs.** `bronze.bronze_meeting_side_reason` has 0 rows locally, so the site
  keeps showing nothing for reasons until the owner approves the tagging run. Expected; the UI has its empty states.
- **`int_topic_place_reason_speaker` is a view read twice** (the card table and the person table). Fine at today's size
  (696 sides); make it a table if the tags grow by orders of magnitude.
- `packages/llm/tests/test_meeting_digest_3556.py` has a ruff I001 that is on main too, and `HomeShapeMap.tsx` has
  four pre-existing react-refresh warnings; neither is from this PR.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #3595 with the four parts and a Story line, attached to Jira (SCRUM-2371); branch `feat/3595-frame-cards`; `Closes #3595` |
| Conventional Commits | Yes | All commits typed, with the co-author trailer |
| No fabricated data | Yes | See the scan |
| New Python in `packages/` | Yes | Only `packages/llm` changed; no `scripts/` |
| dbt for transformations | Yes | JSON extraction in staging; card grouping and pick in marts; Python only checks the model's answer |
| Naming | Yes | `state_code` kept; no dim/fact names |
| Keys | Yes | `topic_place_reason_person` PK and two FKs; new FKs `card_side_id`, `policy_frame_id` (with a PK hook on `policy_frame`) |
| Calendar years | n/a | |
| Scope label matches filter | Yes | No new filters; the cards follow the existing place scope |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | `frame-analysis.md`, `side-reasons.md`, `meeting-digest.md` |
| Telemetry and logging | Yes | Route stays inside its span; loguru warnings on fallbacks |
| Tests | Yes | New pytest (classifier, digest, API) and vitest (cards) that fail on the old code |
| Shared libraries | Yes | `packages/llm` claude and digest tests, API tests |

## Test Coverage

Run locally on the branch: `pytest` packages/llm claude tests, `packages/llm/tests/test_meeting_digest_3556.py`,
`tests/test_api_topic_question_readings.py` and related root tests (253 passed); ruff check and format on touched files;
`npx tsc --noEmit`; vitest (whole suite, 2,777 passed after the all-caps fix); `npm run build`; `npm run gen:api`;
dbt seed, run and test of the named models (91 tests pass) with `publish_public_serving`; `python -m models.odcs
--check`; `dbt ls --select <model>+` for every changed model. Not covered by an automated test: the card SQL on real
tags (none exist yet), checked once with the rolled-back transaction.

## Verdict

approve-with-nits. The four required checks are green; merge once they are green again on the final head (a merge of
origin/main, which touched no file of this PR, and this review update).
