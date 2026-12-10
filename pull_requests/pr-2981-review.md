---
pr: 2981
branch: feat/2980-openpublica-dc-comment-count
title: "feat(data-centers): count Open Publica public comments with the YouTube ones on the story and map"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: subagent (general-purpose, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(data-centers): count Open Publica public comments with the YouTube ones on the story and map

## Summary
The PR adds a dbt model of Open Publica's public comments on data center items (`data_center_openpublica_comment`).
The story's `caption_comments` and the map's comment counts per place now include them next to the YouTube ones. On
the local warehouse that takes the national count from 2,993 to 6,005, at 576 governments instead of 286. The review
found three Important items. All three were fixed on the branch in 433cad6:
- the story and the map used different count-once rules;
- some "from our captions" wording was left over;
- the issue asked for three states' before/after figures.

What remains is minor test depth, so the verdict is approve-with-nits.

## Scope of Change
- Files changed: 14 (+ about 270 / - about 25, excluding generated files)
- Areas touched: dbt_project, api, web_app, web_docs, tests
- Commits:
  - 555202c feat(data-centers): count Open Publica public comments with the YouTube ones on the story and map
  - 987329b Merge remote-tracking branch 'origin/main' into feat/2980-openpublica-dc-comment-count
  - 1bd3232 docs(pr-2981): auto-write rubric review [skip review]
  - 433cad6 fix(data-centers): count a meeting once on the story and map alike, and name both comment sources
- Range reviewed: `origin/main..433cad6`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | pass on 1bd3232; pending on 433cad6 |
| Frontend Build | pending on 433cad6 (passed locally: `npm run build`, `tsc --noEmit`) |
| Documentation Build | pending on 433cad6 (passed locally: `npm run build`) |
| Backend Tests | pending on 433cad6 (touched tests pass locally) |
| API Types | pending on 433cad6 (regenerated types show no consumer change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** clean. Every count comes from a query. The figures 6,016 and 3,023 appear only
  in test fixtures.
- **Personal data:** clean. The new model has no speaker and no text column and no `serving` tag. `comment_text` is used
  only to filter rows. YouTube rows keep the `possible_minor IS FALSE` filter on the map.
- **Destructive or bulky data changes:** clean. The PR adds a new table built by dbt and deletes nothing.

## Strengths
- The Open Publica selection reuses #2904's rule from `data_center_meeting_position`: not an official, and the comment
  or its linked vote says a data center word.
- Both call sites fall back to YouTube alone where the local-only table is absent. The fallback was checked against
  the `public` schema.
- The response reports `youtube` and `openpublica` separately, so the source mix is visible.
- The for/against cue counts stay YouTube-only, and the docs say why.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
All fixed on the branch (433cad6):
1. **The story and the map used different count-once rules.**
   - Where: `dbt_project/models/marts/data_center_openpublica_comment.sql`.
   - What: the model dropped an Open Publica meeting only when it had YouTube comment rows. The map's meeting set
     (`int_data_center_openpublica__passage`) drops it when YouTube has a data center passage.
   - Verified by reading both models.
   - Fix: the model now excludes either case. A singular dbt test,
     `assert_data_center_openpublica_comment_counted_once`, passes. 11 rows dropped (3,023 → 3,012).
2. **"From our captions" wording was left over.**
   - Where: `stanceEvidence.ts:32`, `dataStory.ts:352/362`, `dataCenters.ts:412`, `topic_caption_facts.py:216`,
     `topics.ts:551`.
   - Verified by grep.
   - Fix: they now say "meeting records", or "YouTube captions" where only YouTube is meant. The `caption_comments`
     type gains `youtube` and `openpublica`.
3. **"Done when" asked for three states' before/after figures.**
   - Where: the PR and docs gave national, CA and GA only.
   - Fix: Texas added (287 → 402). The docs also note the 117 Open Publica comments with no matched government:
     counted in `comments`, not in `governments` or the map.

### 🔵 Nits / suggestions (Minor)
- `tests/test_api_data_center_meeting_mentions.py`: the map query test checks SQL substrings only. The
  `UndefinedTableError` retry at the `data_centers.py` call site has no route-level test.
- The PR's GA map figures (18 → 27 places) were measured before the count-once alignment. The national and state
  totals in the docs are current.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/2980-…`, `Closes #2980`, the issue has the four parts, follow-up #2982 filed |
| Conventional Commits | Yes | Co-author trailer on agent commits |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | n/a | No new Python module |
| dbt for transformations | Yes | Selection and dedup in dbt; the API only counts |
| Naming | Yes | `state_code` and `state` both present; no dim/fact names |
| Keys | Yes | PK and FK in the enforced contract plus tests (not exposed in `public`) |
| Calendar years | n/a | |
| Scope label matches filter | Yes | Same state/city parameters as before |
| Match evidence on filtered tiles | n/a | |
| Docs | Yes | `data-center-who-spoke-up.md` section |
| Telemetry and logging | Yes | Existing spans; fallback logged via loguru |
| Tests | Yes | Both-source and fallback API tests, map query test, dbt overlap test |
| Shared libraries | n/a | No `packages/` change |

## Test Coverage
Run locally on 433cad6:
- `pytest` on `tests/test_api_topic_caption_facts.py`, `tests/test_api_data_center_meeting_mentions.py`,
  `tests/test_privacy_redaction_api.py` and `api/tests/test_positions_caption_shape.py`: 151 passed.
- `vitest` on `src/utils` and `src/components/stance`: 1,717 passed.
- `tsc --noEmit`: clean. `web_app` and `web_docs` builds: pass.
- dbt: the model's 7 tests pass. `python -m models.odcs --check`: current.
- `dbt ls --select data_center_openpublica_comment+`: only its own tests.

Not run: the full repo pytest suite.

## Verdict
**approve-with-nits.** Nothing blocking. Merge once the required checks are green on 433cad6, or on this review's
commit.
