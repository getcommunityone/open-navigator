---
pr: 3158
branch: feat/3077-home-map-claude-reads
title: "feat(home): Alabama topic maps show the checked Claude reads, with a question list for all 7 topics"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: coordinator (independent second review, after merge; no reviewer subagent in this session)
verdict: approve-with-nits
---

# PR Review: feat(home): Alabama topic maps show the checked Claude reads, with a question list for all 7 topics

## Summary
The PR puts the Pass 2 sub-question list into a generated dbt seed and a served mart (`topic_question`). `topic_place_reading` now files each side under the topic its question is asked under. A new endpoint, `GET /api/topics/{topic}/question-readings`, serves per-county and per-state counts and quotes from the checked Claude reads. The three home topic cards now draw their Comments layer, Question menu, headline and ⓘ from that endpoint instead of from Jev.

I checked the code against the local warehouse (read-only) and the PR's screenshots, and it works: the menu lists 3 to 5 questions plus All questions on every topic, the 422 for a foreign slug works, public speakers show only as "First L.", and the colour rule and headline floors match `map-colour-rule.md`.

Two Done-when lines are only partly met:
- **Meeting link:** the county quote card builds a link to our meeting page at the quoted second, but `QuoteCard` never renders it in the compact map card. Follow-up: #3161.
- **Jev fields:** the caption-facts API still returns Jev fields. The client strips them, and the rest is tracked in #3044.

Neither is blocking: nothing is fabricated or private, and both have issues. The PR was already squash-merged (3e3565016). Verdict: approve-with-nits.

## Scope of Change
- Files changed: 61 (32 excluding the generated `api.types.ts` and 28 screenshot PNGs); +1,910 / -67 excluding generated files
- Areas touched: api / web_app / web_docs / dbt_project / packages
- Commits (the branch's own; the merges of `main` bring in nothing of their own):
  - bb8bc5153 feat(home): Alabama topic maps show the checked Claude reads, with a question list for all 7 topics (#3077)
  - a475f8834 fix(home): the topic card caption reads no Jev readings (#3077)
  - c47fa77ef docs(pr): screenshots of the Alabama home topic maps on the Claude reads (#3077)
  - a183f7cf1 docs(pr): review of PR #3158, and the quote order comment fixed (#3077)
- Range reviewed: `2aad6493c..e4c081f98`, the same diff as the squash commit `3e3565016`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze (actions, js-ts, python) | pass |
| Write pull_requests/pr-N-review.md | pass |
| Docker Build Test | skipped (no Docker changes; not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. I grepped the diff for key, token, password and credentialed-URL patterns and found nothing.
- **Fabricated data:** clean. Every number on the map comes from `topic_place_reading`, `topic_place_meeting` or `meeting_reading_side`. The only constants are the rule's floors (`POSITION_FLOOR`, `QUOTES_PER_AREA`). An empty answer shows "We haven't read any meetings…", and a serving copy without the tables returns `available: false`.
- **Personal data:** clean.
  - Public speakers come from `meeting_reading_side.speaker_display`. In the local warehouse every public row is "First L." or null (checked: 80 null, the rest first name plus initial).
  - Quotes are `quote_served`, which dbt name-filters (#3085).
  - The screenshots show only those served forms.
  - The endpoint stores and logs nothing about the user.
- **Privacy and data ethics:** clean. There is no scraping, no contact with anyone, and no inferred traits.
- **Destructive or bulky data changes:** clean. dbt models and a seed only. The 28 screenshots are about 3.4 MB in `pull_requests/assets/`, the repo's usual place for them.

## Strengths
- The seed is generated from the registry (`python -m llm.claude.question_seed`), and a pytest fails when they drift. Questions can't be hand-edited out of sync.
- The topic each question is asked under is data (`topic_question`), not the slug prefix. That fixes `local-taxation.abatement` (Jobs) and `water-fluoridation.p1-fluoridate` (Health care) in one place.
- The endpoint keeps "All questions" uncoloured (`sides_comparable=false`), so for and against from different questions never get mixed.
- `readsHeadline` claims a lean only above `POSITION_FLOOR` with a majority. It says "split" or "Too few to say" otherwise, so the claims have proof behind them (AGENTS.md, "Prove every claim").
- `readsDrawnKey` drops key rows for colours that aren't drawn (ChartFrame rule).
- The ⓘ says honestly that `meetings_read` counts every read at those governments. That count can be larger than the meetings found, and #3157 tracks the fix.
- OpenTelemetry span, loguru, a 503 on failure, and an empty answer when the relation isn't published.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **The county quote card has no link to our meeting page.** Code: `web_app/src/components/home/HomeShapeMap.tsx` (the `readPassage` `QuoteCard`, `analysisUrl={readPassage.meeting_href}`) and `web_app/src/components/stance/QuoteCard.tsx:445`.
   - `QuoteCard` renders `analysisUrl` only when `!compact`. The map card always passes `compact`, and the `media-meta-quote` layout (the desktop left-column slot, `QuoteCard.tsx:288-330`) has no `analysisUrl` branch at all. So `meeting_href` (`/meetings/video/<id>?t=<sec>`) is built but never shown. The reader can only play the clip inline or open YouTube.
   - #3077's Done-when asks that "the meeting list for a county opens our meeting page at the quoted second (#3069)", and the PR body says each quote links there.
   - Verified by reading both render branches, and in `pull_requests/assets/pr-3158/data-centers-desktop-county.png`: the Jefferson County card shows Previous/Next and sound, but no meeting link.
   - Fix: show the link in the compact and `media-meta-quote` layouts, or pass it as a child of the card. Logged as #3161 (bug, action-item).
2. **The caption-facts API still returns Jev fields to the home page.** Code: `web_app/src/components/home/HomeDataStories.tsx` and `HomeTopicStoryCard.tsx`, `select: withoutJevReadings`.
   - Done-when: "No Jev public readings … anywhere on the home page or in the APIs it calls." The page no longer shows any. But `/api/topics/{slug}/caption-facts` still sends `lean_meetings`, `public_for_meetings` and the rest, and the client strips them in a react-query `select`.
   - The states-quotes and data-center mention APIs also still return `public_stance` and `ai_public_lean`. The home cards no longer read them (I grepped the home components: only the non-reads story path still uses `quoteStanceNote`).
   - The PR names this in "Not in this PR", and #3044 holds the API side (comment there, 2026-12-11). Fix in #3044: drop the fields server-side.

### 🔵 Nits / suggestions (Minor)
1. **Quotes and counts follow different topic mappings.** Code: `api/routes/topic_question_readings.py`, `_QUOTES_SQL` against `_AREAS_SQL`.
   - The counts come from `topic_place_reading`, which maps a question to its topic in dbt. The quotes are picked by slug straight from `meeting_reading_side`. When `topic_place_reading` was last built from older code, the two disagree.
   - Verified locally just now: `gold.topic_place_reading` (loaded 2026-12-11 00:39, before the merge) still files `local-taxation.abatement` under topic 100132. So for jobs-and-workforce in AL the endpoint returns 0 sided meetings and `question=all`, yet 6 abatement quotes. County 01073's line says "the public took no side" beside a quote taking one.
   - This goes away on the next `topic_place_reading` build from current `main`.
   - A dbt test would catch the stale build: no side row in `topic_place_reading` whose `(topic_id, proposition_slug)` is missing from `topic_question`.
2. **The ramp's key row says "no side taken", but a split county is drawn in it too.** Code: `HomeShapeMap.tsx` and `StoryStatesMap.tsx` (`meetingsNoSideKey`).
   - In reads mode a split county is shaded on the meetings ramp, whose key row reads "Meetings on data centers, no side taken". Jefferson County in the screenshot took sides both ways and is drawn in that ramp.
   - Suggest "no side, or split" when any split county is drawn.
3. **Votes stay under the item's own topic.** Code: `dbt_project/models/marts/topic_place_reading.sql`, the `vote` CTE.
   - `meeting_reading_vote` has no slug, so its 12 local-taxation votes stay under topic 100132 and make `all` rows for a topic with no questions. The header comment says the `all` row "covers every question the Question menu lists", which holds for sides but not votes.
   - The map doesn't show votes, so this only affects the API's `votes_*` fields. A one-line comment would do.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `feat/3077-…`; `Closes #3077`; the issue has all four parts; follow-ups #3157 and #3161, plus a comment on #3044 |
| Conventional Commits | Pass | All four branch commits; co-author trailer on each |
| No fabricated data | Pass | Scan clean |
| New Python in `packages/` | Pass | `python -m llm.claude.question_seed` (argparse `main`), loguru; nothing in `scripts/` |
| dbt for transformations | Pass | Topic mapping and counts in dbt; the API only aggregates served rows by area |
| Naming | Pass | `state_code` and `state` in the response; no `dim_`/`fact_` |
| Keys | Pass | `topic_question` PK `(topic_id, proposition_slug)` and FK to `civicsearch_topic` as enforced constraints; ODCS contract regenerated |
| Calendar years | N/A | No years |
| Scope label matches filter | Pass | The question is in the URL (`proposition`, the existing name); the menu, map, key, headline and API query all read it; a foreign slug is dropped with `replace` |
| Match evidence on filtered tiles | N/A | No search tiles; quotes are served text, rendered through `highlightSnippet`, no `dangerouslySetInnerHTML` |
| Docs | Pass | `map-colour-rule.md` and `meeting-reading-tables.md` updated; the "each opening our meeting page" line will be true once #3161 lands |
| Telemetry and logging | Pass | OTel span plus `record_exception`; loguru |
| Tests | Pass | API tests (pick_question, shaping, 422, empty), seed tests, vitest for the colour rule, headline, key and Jev strip, and QuestionMenu `withAll` |
| Shared libraries | Pass | `packages/llm` and `packages/hosting` changes are additive; the implementer ran llm, hosting and datamodels (921 passed) |

## Done-when, line by line (#3077)
| Line | Met? | Evidence |
|---|---|---|
| Question menu on all 7 topics, sub-questions plus All questions | Yes | `topic_question` has 26 rows over 7 topics locally; `QuestionMenu withAll`; screenshots show the menu on each topic |
| Comments colours from the reads, never Jev; no side means meeting shading; no colour without data | Yes | `readsCountyReadings`/`readsStance` read only the endpoint; `noSideCountyFill` ramp; All questions never coloured |
| Hover shows counts from the reads; claims traceable to quotes; county meeting list opens our meeting page at the quoted second | Partly | Counts and up to 5 quotes per county: yes. Meeting-page link not rendered (🟡 1, #3161) |
| No Jev public readings on the home page or in the APIs it calls | Partly | None shown on the page; caption-facts API still sends them, stripped client-side (🟡 2, #3044) |
| ⓘ: read vs found, source, what isn't read yet | Yes | `readsBasis` |
| Tests for the API and colour rule; desktop and phone screenshots for data centers and jobs | Yes | Tests listed above; 28 screenshots (7 topics × desktop/phone × county/ⓘ) |

## Test Coverage
Run locally for this review:
- `pytest tests/test_api_topic_question_readings.py packages/llm/tests/test_question_seed.py`: 12 passed.
- `ruff check` on the new Python: clean.
- `vitest run` on `questionReads.test.ts` and `QuestionMenu.test.tsx` (Node 20, json reporter): 23 passed, 0 failed.
- `dbt ls --select topic_question+ topic_place_reading+` (parse only, warehouse untouched): no downstream models, only the two marts and their tests.
- Endpoint probe against the local warehouse (read-only, search_path `public`), for data centers, jobs, traffic safety and health care, AL and national:
  - the counts match `topic_place_reading`;
  - the default question is picked by most sided meetings;
  - a foreign slug gets a 422.
- I did not re-run the UI with Playwright. The existing screenshots and the code were enough to confirm 🟡 1.

Not covered:
- No test fails when `topic_place_reading` files a side under a different topic than `topic_question` (Nit 1).
- No component test checks that the read quote's meeting link is rendered (🟡 1).

## Verdict
**approve-with-nits.** Nothing blocking. The two partial Done-when lines are logged: the meeting-page link in the county card (#3161) and the Jev fields still in the caption-facts API (#3044). Rebuild `topic_place_reading` from current `main` so the local jobs map counts the abatement sides its quotes already show.
