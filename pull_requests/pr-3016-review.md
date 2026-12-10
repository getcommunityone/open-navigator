---
pr: 3016
branch: feat/3006-al-data-center-unit-readings
title: "feat(data-centers): Alabama data center map from passage units read by Jev (role, side, question)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: reviewer subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(data-centers): Alabama data center map from passage units read by Jev (role, side, question)

## Summary

The PR cuts Alabama's data center recordings into units of one kind each, reads each unit with Jev, and draws the
Alabama story map from two separate counts: meetings where data centers came up, and public comments about them. The
rules that keep a guess off the map (public needs evidence, 0.8, the gate, presence-only windows, summary bullets on
their own line, unplaced meetings in no county) are in the dbt marts and are tested. A read-only reviewer found no
blocking problem and six findings; five were fixed on the branch (commit `08c1240f0`) and one is a follow-up. The PR
is **on hold for the owner** (no merge to `main` under the 9 December overnight plan), and it carries the two #2967
commits, so the owner has a merge order to decide. Verdict: approve with nits.

## Scope of Change

- Files changed: 39 (+4,143 / -30, excluding generated files and this review)
- Areas touched: api / web_app / web_docs / dbt_project / packages
- Commits:
  - `4d232d6ff` feat(speakers): catch more spoken names in YouTube captions (chair calls, hi I'm, next up) (from #2967)
  - `491f50281` fix(speakers): an agenda item, a trait word or one loose word is never a speaker's name (#2967)
  - `7e1bc4a7c` feat(ingestion): cut Alabama data center meetings into units and read each with Jev (#3006)
  - `7808d7cbe` feat(dbt): data center unit readings and per-place counts, gated by label agreement (#3006)
  - `f2fb1a037` feat(api): GET /api/data-centers/unit-readings returns a state's unit reading counts (#3006)
  - `e575bec4d` feat(map): the data center story map counts public comments from the unit readings (#3006)
  - `9b0a3c935` docs(web_docs): data center unit readings: rules, gate, Alabama numbers and how to run (#3006)
  - `08c1240f0` fix(data-centers): review fixes for the unit readings (gate version, minors, cap, undated copies) (#3006)
  - `a09b0f966` and `487800d1a`: a revert of the #2967 merge and its undo. They cancel out (see finding 1).
- Range reviewed: `834852546..487800d1a`

## CI Status

Read on `9b0a3c935`, before the review fixes. The fixes need a new run.

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL (actions, javascript-typescript, python) | pass |
| Docker Build Test | skipped (no Docker files changed) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No key, password, token or credentialed URL in the diff.
- **Fabricated data in a served path:** clean. The API returns only what `data_center_place_reading` holds and answers
  `available: false` with no rows or no table. The web app draws nothing from a constant. The Alabama numbers in the
  docs page were read from the local warehouse on 10 December 2026 and are dated.
- **Personal data and privacy:** clean in served paths. The staging views and both marts carry no words, no names and
  no evidence text; the API returns counts and government ids. Bronze holds the unit text and a spoken name
  (`intro_name`), which is allowed there. School board and student meetings are held back, and a unit that may be a
  minor's words is never sent and never counted. One thing to know: seven units that the widened minor check now holds
  back were sent to Jev in the first run, before the fix. Jev returns probabilities only, none of the seven was
  counted as a public comment, and they are out of the marts.
- **Destructive or bulky data changes:** clean. The loaders create their bronze tables if missing, add one column,
  upsert, and mark an older unit `is_current = false`. Nothing is deleted. No large file is committed.

## Strengths

- A reading is keyed by video, start, hash of the exact text sent, question version and model, so a rename or a
  rebuild cannot orphan it. That is the lesson of the speaker readings (#3015) applied.
- `assert_data_center_place_reading_adds_up` holds the rules in SQL: groups add up to totals, a window is presence
  only, a summary bullet is never a public comment, no "public" without evidence, unplaced has no county.
- The gate numbers live in a seed with `labels_reviewed = false`, so the map says plainly that the labels behind it
  are AI-labelled and waiting for a person.
- Held-back recordings keep a status and a reason, which made the five follow-up bugs (#3008 to #3012) easy to prove.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The PR carries the two #2967 commits (7 files outside #3006).** `git log origin/main..HEAD` lists `4d232d6ff` and
   `491f50281`; they came in through merge `0f31db530`. Verified by building the units without them: 489 units become
   488, because one Birmingham public comment is no longer separated from the chair's call before it, and the joined
   unit has no reading. So the dependency is real and the commits stay, but it is two issues in one PR, and #2967's
   dbt change to `int_meeting_comment__turns` renames speakers, which orphans paid speaker readings on the next
   rebuild (#3015). Fix: merge #3017 first (after #3015), or accept that merging this PR lands both. The owner decides.
2. **The rest of the Data Center Story disagrees with the map.** Seen in a browser on the branch: the map says 46
   meetings and 101 public comments, while the page's headline says "A data center came up in 107 meetings" and
   "Alabama is divided on data centers" from the older tables. Follow-up #3013. Not fixed here.
3. **Fixed in `08c1240f0`: the gate ignored the question version and model.**
   `dbt_project/models/marts/data_center_unit_reading.sql`, the `gate` join. A reworded question would have been
   published on the old questions' agreement. Now joined on `question_version` and `model`, and the seed has a
   uniqueness test on all four key columns.
4. **Fixed in `08c1240f0`: the possible-minor check read only the first 500 characters of a unit.**
   `packages/ingestion/src/ingestion/meetings/reading_units.py`, `_possible_minor`. Verified with a late "I am a
   junior at …". It now reads everything that would be sent. Alabama: 12 units held back, up from 5; no public comment
   count changed.

### 🔵 Nits / suggestions (Minor)

5. **Fixed: cap accounting.** `packages/llm/src/llm/typesafe/unit_reading.py`. A request answered on its second
   attempt was held against the cap once. The cap now holds every possible attempt (`held_tokens`), so a run with no
   retries stops at about half the cap. The run loop itself still has no test; only the arithmetic does.
6. **Fixed: `--model` now limits what counts as already read** to that model (prefix match).
7. **Fixed: undated recordings and recordings with no place are compared for a second copy**; the overlap check
   covers a window that starts inside a unit. A recording with no place is still not compared with placed ones.
8. **Fixed: wording.** Neutral reads "raised concerns or took no position"; the map's share uses placed comments only.
9. **A county is coloured by a single public comment** (Madison on 1, Baldwin on 2). Existing rule (#2449); listed in
   #3013 for the owner's decision.
10. `ruff format --check` would reformat the new Python files. CI does not run it, and neighbouring files are the same.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Partly | Branch and `Closes #3006` are right; the issue has the four parts and dated contract lines. The PR also carries #2967's commits (finding 1). Follow-ups #3008 to #3015 are filed. |
| Conventional Commits | Yes | Every commit, with the co-author trailer. |
| No fabricated data | Yes | Scan clean. |
| New Python in `packages/` | Yes | Two package CLI modules; nothing in `scripts/`. |
| dbt for transformations | Yes | The rules are in dbt. Python cuts and reads units; it applies no threshold. |
| Naming | Yes | `state_code` and `state` both present; no `dim_`/`fact_` names. |
| Keys | Yes | `data_center_place_reading` declares its primary key and the foreign key to `jurisdictions`. |
| Calendar years | n/a | No bare year is emitted. |
| Scope label matches filter | Yes | The map's state comes from the same `state` parameter the endpoint takes. |
| Match evidence on filtered tiles | n/a | No filtered tiles added. |
| Docs | Yes | `web_docs/docs/development/data-center-unit-readings.md`, with frontmatter. |
| Telemetry and logging | Yes | The route opens a span; the packages log with `loguru`. |
| Tests | Yes | Each rule has a test; each review fix has one except the run loop of the cap. |
| Shared libraries | Yes | `packages/ingestion` and `packages/llm` tests run. |

## Test Coverage

Run locally on the branch after the fixes:

- `packages/ingestion`: 77 passed (`test_reading_units.py` 25, `test_speaker_intros.py`, `test_meeting_comment_segments.py`).
- `packages/llm`: `test_unit_reading.py` 10 passed; 89 passed across the Jev tests.
- Root: `tests/test_api_data_center_unit_readings.py` 7 passed; 62 contract and serving tests passed.
- `ruff check` clean on the new Python.
- dbt on the local warehouse: the three models rebuilt by name; 52 tests pass.
- `web_app`: `npx tsc --noEmit` clean; 458 tests in `src/components/stance` and `chartInsight` pass.
- Browser: the Alabama map shows the title and the three count lines, with no console errors.

Not tested: the paid run loop end to end (it would need a paid call or a fake client), and the home page (not
connected to the unit readings).

## Verdict

**approve-with-nits.** Nothing blocks on the code. Before merge the owner decides the order with #3017 and #3015
(finding 1), and CI must pass on the latest commit. The PR stays on hold until the owner says "merge".
