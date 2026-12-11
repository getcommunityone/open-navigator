---
pr: 3158
branch: feat/3077-home-map-claude-reads
title: "feat(home): Alabama topic maps show the checked Claude reads, with a question list for all 7 topics"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (no reviewer subagent available in this session)
verdict: approve-with-nits
---

# PR Review: feat(home): Alabama topic maps show the checked Claude reads, with a question list for all 7 topics

## Summary
This PR serves the Pass 2 sub-question list as a dbt seed and mart (`topic_question`). `topic_place_reading` now files each side under the topic its question is asked under. A new endpoint, `GET /api/topics/{topic}/question-readings`, returns per-county or per-state counts from the checked Claude reads. The three home topic cards now take their Comments layer from it:
- a Question menu on all 7 Tier 1 topics;
- colour only where the public took a side;
- the meetings shading everywhere else;
- a key that names only the colours drawn;
- a plain-words headline;
- an ⓘ that gives coverage and source.

Jev readings are gone from those cards, including the caption facts (`withoutJevReadings`). Tests, docs and screenshots for all 7 topics are included. The only finding was a stale code comment, fixed on the branch, so the verdict is approve-with-nits. Two limits are tracked: `meetings_read` counts every read at a government, not only reads on the topic (#3157), and Jev on the rest of the site (#3044).

## Scope of Change
- Files changed: 29 (+1714 / -67), not counting `api.types.ts`, ODCS contracts or screenshots. 32 files in all, plus 28 screenshots (LFS).
- Areas touched: api / web_app / web_docs / dbt_project / packages (llm, hosting)
- Commits:
  - bb8bc5153 feat(home): Alabama topic maps show the checked Claude reads, with a question list for all 7 topics (#3077)
  - a475f8834 fix(home): the topic card caption reads no Jev readings (#3077)
  - c47fa77ef docs(pr): screenshots of the Alabama home topic maps on the Claude reads (#3077)
  - plus two merges of `origin/main`. The second resolved an `api.types.ts` conflict by regenerating the file.
- Range reviewed: `2600c4586..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | Not reported yet. The PR was conflicting until the merge pushed with this review. |
| Documentation Build | Not reported yet (same reason) |
| Backend Tests | Not reported yet (same reason) |
| API Types | Not reported yet. Types were regenerated after the merge, and `tsc` passes locally. |
| PR conventions | Not reported yet |
| CodeQL (actions) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, tokens or credentialed URLs in the diff. The pre-commit secret hooks passed on every commit.
- **Fabricated data:** clean.
  - Every number on the page comes from `topic_place_reading`, `topic_place_meeting` or `meeting_reading_side`.
  - Missing reads show "We haven't read any meetings … yet". A serving copy without the tables returns `available: false`.
  - Test stand-ins stay in the test files.
- **Personal data:** clean.
  - The endpoint serves only `speaker_group = 'public'` quotes, from `quote_served`, the allowlist name filter of #3085 and #3115.
  - `speaker_display` for public speakers is "First L." or null. Checked live on the local warehouse: 113 public sides, 33 shown as First L., 80 null, none as a full name.
  - Flagged minor and illness turns are dropped upstream.
  - Screenshots show only "First L." names.
- **Destructive data changes:** clean.
  - No deletions and no `data/cache/` paths.
  - The warehouse was changed only through dbt (named models). The two public views were recreated with `create or replace view`, which is idempotent and matches `publish_public_serving`.

## Strengths
- One source of truth for the questions. `tier1_subquestions()` writes the seed, and a test fails when they differ. A dbt test checks that the mart covers the seed.
- The cross-topic slugs (`local-taxation.abatement` under Jobs, `water-fluoridation.p1-fluoridate` under Health care) are handled in dbt, not in Python or the UI.
- The colour rule reuses `readingKey` (`shownFill` / `readingThin`), so the reads colour exactly as the rest of the site's maps. Under All questions nothing is coloured.
- The headline makes no claim below 5 sided meetings, and the key lists only the colours drawn.
- Routers are registered in both `api/main.py` and `api/app.py`, with OpenTelemetry spans. `UndefinedTable` gives `available: false`, and other errors give a 503 rather than a crash.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `api/routes/topic_question_readings.py:216`: the `_QUOTES_SQL` comment said "newest load first", but the query orders by `video_id, start_seconds`. Verified by reading the window clause. **Fixed on the branch:** the comment now says "ordered by meeting and second".
- Known limit, not a defect of this PR: `meetings_read` is every meeting read at the area's governments, so it can exceed `meetings_found` (Alabama data centers: 146 vs 93). The UI accounts for it:
  - the plain words give only the sides;
  - the ⓘ says what each count is.
  - A per-topic read count needs `topic_transcript_link`, which was being rebuilt (#3050). Tracked in #3157.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/3077-…`; `Closes #3077`; the issue has all four parts. Follow-up #3157 opened. |
| Conventional Commits | Yes | All three commits, with the co-author trailer |
| No fabricated data | Yes | Scan above |
| New Python in `packages/` | Yes | `python -m llm.claude.question_seed`; nothing added to `scripts/` |
| dbt for transformations | Yes | Topic mapping and counts in dbt. The API only sums rows per area. |
| Naming | Yes | `state_code` and `state` in the response; no `dim_`/`fact_` |
| Keys | Yes | `topic_question`: PK `(topic_id, proposition_slug)`, FK to `civicsearch_topic`. ODCS regenerated and `--check` passes. |
| Calendar years | N/A | No year columns |
| Scope label matches filter | Yes | The headline names the drilled state, or the states read nationally. The question is in the URL (`proposition`) and the API query. |
| Match evidence on filtered tiles | N/A | Quotes are verbatim served text; no `dangerouslySetInnerHTML` |
| Docs | Yes | `map-colour-rule.md` (new section) and `meeting-reading-tables.md` updated in the same PR |
| Telemetry and logging | Yes | Span `topic-question-readings`; loguru in the seed CLI |
| Tests | Yes | API (9), seed (3), `questionReads` (13), `QuestionMenu withAll` (1) |
| Shared libraries | Yes | `packages/llm`, `packages/hosting` and `packages/datamodels` tests run (921 passed) |

## Test Coverage
- **pytest:**
  - `tests/test_api_topic_question_readings.py`: pick_question, county and state shaping, 422, 404, unavailable, 503, both apps register the router;
  - `packages/llm/tests/test_question_seed.py`;
  - plus `packages/llm`, `packages/hosting` and `packages/datamodels`: 921 passed, 1 skipped;
  - after the second merge, the API tests again: 13 passed.
- **vitest (Node 20):** 2369 passed, 0 failed.
- **Builds:** `npx tsc --noEmit` OK (again after the merge); `npm run build` (web_app and web_docs) OK.
- **dbt:** `dbt build --select pass2_question topic_question topic_place_reading assert_topic_question_covers_seed` gave PASS=27.
- **ODCS:** `python -m models.odcs --check` passes.
- **Playwright:** all 7 topics × 1280x800 and 390x844 on `/?state=AL`, hovering a county and opening the ⓘ.
- **Not run:** `dbt ls --select topic_place_reading+`. Its only consumer is the new endpoint, and it was skipped to keep clear of the #3050 `topic_transcript_link` run.

## Verdict
**approve-with-nits.** The one nit is fixed on the branch. Merge when the required checks are green on the new head.
