---
pr: 5969
head_sha: 93dea1be68b494e269b2a83c2129877b3cf48d77
branch: feat/5967-official-reasons-and-scope
title: "feat(reasons): tag officials alongside residents and distinguish general topic questions from project decisions (#5967)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: research-subagent (read-only rubric re-review)
verdict: approve
---

# PR Review: feat(reasons): tag officials alongside residents and distinguish general topic questions from project decisions (#5967)

## Summary

PR #5969 extends speaker-by-speaker side-reason tagging (`llm.claude.side_reasons`), the dbt rollup (`int_topic_place_reason_speaker.sql`), the `question-readings` API, and the `SideReasons` UI to include sitting officials (`voice = 'official'`) alongside residents and applicants, and adds `topic_question.question_kind` (`'general'` vs `'decision'`) to distinguish general topic questions from specific project, permit, siting, or tax-break decisions.

Re-review at `93dea1be6` verified that all 4 Should-fix items and Nit #4 from the initial review of `ff001c49d` are resolved cleanly: `CLASSIFIER_VERSION` retention is documented in `side_reasons.py` and `side-reasons.md`; `side-reasons.md` and `frame-analysis.md` are now consistent; `test_official_voice_and_question_kind_served` covers mixed-voice `no_reason_given`/`other` isolation, independent `REASONS_PER_SIDE` caps, HTTP `question_kind`, and `_question_rows`'s `UndefinedColumnError` fallback; stale comments/descriptions across dbt models, `_schema_side_reasons.yml`, and `topic_place_reason.odcs.yaml` are updated; and `SideReasons.tsx` renders singular `"Official"` when `line.speakers === 1`. Verdict is **`approve`** (0 Blocking, 0 Should fix, 7 minor optional Nits). Wait for the pending GitHub CI checks on the latest commit to finish green before merging.

## Scope of Change

- Files changed: **20** (`+355 / -68`, excluding generated `web_app/src/lib/api.types.ts` `+11 / -4` and auto-generated `pull_requests/pr-5969-review.md` `+69 / -0`; 22 files total, `+435 / -72`)
- Areas touched: `api` / `web_app` / `web_docs` / `dbt_project` / `packages` / `tests`
- Commits reviewed:
  - `ff001c49d` `feat(reasons): tag officials alongside residents and distinguish general topic questions from project decisions (#5967)`
  - `e6409b4f0` `docs(pr-5969): auto-write rubric review [skip review]`
  - `93dea1be6` `fix(reasons): address PR #5969 review findings (#5967)`
  - *(Note: GitHub PR #5969 head at re-review time is `b3f2579b98570341b1345f1083e63c27bc276987`, adding the automated rubric review commit `[skip review]`.)*
- Range reviewed: `f19b38216aa4929d649cf8f58927e9f26a27ff2a..93dea1be68b494e269b2a83c2129877b3cf48d77` (delta audited line-by-line: `ff001c49d..93dea1be6`)

## CI Status

Snapshot from `gh pr checks 5969` right after push (on PR head `b3f2579b`; 0 cancelled, 0 failing, 1 successful, 6 pending):

| Check | Status |
|---|---|
| `Trusted author / Trusted author` | ✅ Success (7s) |
| `CI - Build & Test / Detect Docker-relevant changes` (+ downstream `Backend Tests`, `Frontend Build`, `API Types`, `Documentation Build`) | ⏳ Pending |
| `PR conventions / Write pull_requests/pr-N-review.md` | ⏳ Pending |
| `LLM Evals (Prompt & Quality Gate)` | ⏳ Pending |
| `CodeQL / Analyze (actions, javascript-typescript, python)` | ⏳ Pending |

## Scans (secrets, fabricated data, personal data, privacy, neutrality, content safety, wording, destructive data changes)

Re-ran regex scans on `ff001c49d..93dea1be6` (excluding `pull_requests/pr-5969-review.md`) and `git diff --check origin/main..93dea1be6`:

- **Secrets:** clean (0 matches).
- **Fabricated data in served paths:** clean (no hard-coded or placeholder figures; missing `question_kind` returns `null`, missing official display returns `"An official"`, missing tags return `null`).
- **Personal data & Privacy (`AGENTS.md`, #1080):** clean (officials' roster names are public records per `meeting_reading_side.sql:255`; `evidence_quote_served` remains word-for-word against served, name-filtered turn text with no `[name]` redactions).
- **Content safety (#4997):** clean (no new unfiltered third-party text or media feed).
- **Nonprofit and neutral (#4310, #4493):** clean (0 loaded/emotional words; neutral labels `"Official"`/`"Officials"`, `"Applicant"`, `"General topic question"`, `"Project / decision"`).
- **Visible `"frame"` / `"frames"` wording (#5958):** clean (0 matches in added diff lines).
- **Unsafe HTML / XSS:** clean (0 matches for `dangerouslySetInnerHTML` / `innerHTML`).
- **Destructive or bulky data changes:** clean (no deletions, no `data/cache/` changes, no `scripts/` additions).
- **Whitespace / patch hygiene:** `git diff --check origin/main..93dea1be6` passed cleanly.

## Strengths

- **All 4 prior Should-fix items + Nit #4 verified closed in `93dea1be6`:**
  - **SF1 (`packages/llm/src/llm/claude/side_reasons.py:51-52`):** Clearly documents why `CLASSIFIER_VERSION = "side-reasons-v2"` is intentionally retained (`build_user()` byte-identical for `speaker_group='public'`, JSON schema unchanged — prevents re-billing already-tagged public sides).
  - **SF2 (`web_docs/docs/development/side-reasons.md:126,128,154-155,166-169`, `web_docs/docs/development/frame-analysis.md:213`):** Removes the stale contradiction on officials, documents `voice = 'official'`, `up to 8 per (side, voice)`, `question_kind`, `"Official"` / `"Officials"` pill, `"General topic question"` / `"Project / decision"` pill, `CLASSIFIER_VERSION` rationale, and updates `frame-analysis.md`'s Status table.
  - **SF3 (`tests/test_api_topic_question_readings.py:69-121,953-1007`):** Thoroughly tests mixed `resident` + `official` rows (official `no_reason_given` = 5 and `other` = 3 excluded from resident totals 2 and 1), independent `REASONS_PER_SIDE` caps per `(side, voice)`, `r-off` (`speakers=20`) retaining `role="official"` and `display="Mayor Smith"`, HTTP route `question_kind` on both top-level response and `questions[]`, and `_question_rows` falling back to `_QUESTIONS_SQL_LEGACY` on `UndefinedColumnError` returning `question_kind is None`.
  - **SF4 (`int_topic_place_reason_speaker.sql:12-21`, `topic_place_reason.sql:9-20`, `topic_place_reason_person.sql:11-13`, `_schema_side_reasons.yml:265`, `topic_place_reason.odcs.yaml:22`):** Updates all stale model comments and contract descriptions to cover `voice = 'official'`.
  - **Nit #4 (`SideReasons.tsx:46`, `sideReasons.test.tsx:93`):** Renders singular `"Official"` when `line.speakers === 1` (`"Officials"` otherwise) with a matching `>Official<` assertion.
- **End-to-end voice isolation & `question_kind` accuracy:** Unchanged from `ff001c49d` and verified: zero cross-contamination across SQL, API, and UI; 26/26 `pass2_question.csv` rows covered (9 `'decision'`, 17 `'general'`, 0 misspellings/missing slugs).

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None remaining (all 4 prior Should-fix items verified resolved in `93dea1be6`).

### 🔵 Nits / suggestions (Minor)

1. **`web_docs/docs/development/side-reasons.md:168` — Slight wording precision on `"the prompt"` vs `"the user prompt"`**
   - *Observation:* Line 168 says `"the prompt sent for public speakers and the JSON schema are unchanged"`, whereas `build_system()` (line 214 of `side_reasons.py`) changed one phrase (`"a member of the public"` → `"a speaker (a member of the public or a local official)"`). Only `build_user()` is byte-identical for `speaker_group = 'public'`. Saying `"the user prompt"` matches `side_reasons.py:51` exactly.
2. **`dbt_project/models/marts/_schema_side_reasons.yml:263` vs `dbt_project/contracts/topic_place_reason.odcs.yaml:22` — Keep description text identical before next ODCS regen**
   - *Observation:* `topic_place_reason.odcs.yaml:22` reads `"Why people were for or against ... (#3566, #5967)"` while `_schema_side_reasons.yml:263` still reads `"Why residents were for or against ... (#3566)"`. Running `python -m models.odcs --write` later will overwrite the ODCS wording unless `_schema_side_reasons.yml:263` matches.
3. **`dbt_project/models/marts/topic_question.sql:26-39` — Clarify `data-centers.q-incentive` classification**
   - *Observation:* `data-centers.q-incentive` (`"give a data center a tax break, abatement or other incentive"`) is `'general'` while `local-taxation.abatement` (`"approve the named local tax abatement or tax incentive"`) is `'decision'`. A short SQL comment confirming indefinite policy vs named project prevents future confusion.
4. **`dbt_project/models/marts/_schema_side_reasons.yml:459-463` — Add `accepted_values` on `topic_place_reason_person.voice`**
   - *Observation:* Pre-existing minor gap: `topic_place_reason.voice` enforces `accepted_values: ['resident', 'applicant', 'official']`, whereas `topic_place_reason_person.voice` has only the description.
5. **`dbt_project/models/intermediate/int_topic_place_reason_speaker.sql:56-57` — One-line comment on `speaker_check = 'unclear'` for officials**
   - *Observation:* Symmetric with `public` + `unclear` → `'resident'`; a short inline comment documents that intent.
6. **Optional edge-case tests (`sideReasons.test.tsx`, `test_side_reasons.py`, `side_reasons.py:787`)**
   - `sideReasons.test.tsx`: `official` with `display: null` → `"An official"`, official-only side suppressing empty-reason sentence, `resident` + `official` + `applicant` coexisting on one side, and `questionKind` rendered without `question` (the `SidesKpiRow` path).
   - `test_side_reasons.py`: assert `build_user()` omits `"Speaker group:"` when `speaker_group == "public"`, plus `--speaker-groups` comma parsing.
   - `side_reasons.py:787`: `--speaker-groups ",,,"` silently falls back to `("public", "official")` rather than erroring.
7. **Pre-existing / operational notes**
   - `HomeShapeMap.tsx` (5 pre-existing ESLint warnings) and `api/routes/topic_question_readings.py` (1 pre-existing `I001` warning, `problem_statement` docstring `"step 1 of a frame"`).
   - Run a small official pilot / agreement check before any paid backfill of the 419 official sides, and rebuild downstream dbt models (`topic_question+`, `int_topic_place_reason_speaker+`) when updating dev/prod serving schemas.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/5967-official-reasons-and-scope`, `Closes #5967`, Attributes table (`READ`, `READ-3.1`, `SCRUM-3472`), Jira sync present |
| Conventional Commits | ✅ | Both `ff001c49d` (`feat(reasons): ...`) and `93dea1be6` (`fix(reasons): ...`) follow Conventional Commits |
| No fabricated data | ✅ | Clean scan |
| Content safety (#4997) | ✅ | Clean; reuses served turn/quote filters |
| Nonprofit and neutral (#4310, #4493) | ✅ | Clean; neutral labels, no loaded words |
| No visible `"frame"` / `"frames"` (#5958) | ✅ | Clean in visible UI text |
| Privacy & data ethics (#1080) | ✅ | Clean; officials' roster names are public records; quotes remain served/name-filtered |
| New Python in `packages/` | ✅ | Updated `packages/llm/src/llm/claude/side_reasons.py`; nothing added to `scripts/` |
| dbt for transformations | ✅ | `question_kind` and voice separation live in dbt SQL |
| Naming | ✅ | No `dim_`/`fact_`; standard naming |
| Keys | ✅ | PK/FKs intact; `topic_question.question_kind` enforces `not_null` + `accepted_values` |
| Calendar years | N/A | No year columns touched |
| Scope label matches filter | ✅ | `question_kind` flows end to end (`topic_question` → API → `HomeShapeMap` / `questionReads` → `SideReasons`) |
| Match evidence on filtered tiles | N/A | Existing checked quotes carried through; no `dangerouslySetInnerHTML` |
| Docs | ✅ | Both `side-reasons.md` and `frame-analysis.md` updated and consistent (minor wording nits #1/#2) |
| Telemetry and logging | ✅ | Uses OpenTelemetry spans and `loguru` warning in `_question_rows` |
| Tests | ✅ | Covers mixed-voice isolation, independent `REASONS_PER_SIDE` caps, HTTP `question_kind`, `_question_rows` fallback, singular `"Official"` pill, and no-`"frame"` check |
| Shared libraries | ✅ | `packages/llm` updated, tested, and `CLASSIFIER_VERSION` retention documented |

## Test Coverage

**Verified directly in this read-only re-review:**
- Full delta inspection `ff001c49d..93dea1be6` across all modified files.
- Regex scans (secrets, neutrality/loaded words, `"frame"`/`"frames"`, unsafe HTML) and `git diff --check` across `origin/main..93dea1be6` — all clean.
- Confirmed `gh pr checks 5969` status snapshot (1 passed, 6 pending, 0 failing).

**Reported local checks passed on `93dea1be6` (not re-run in this read-only session):**
- `pytest -q packages/llm/src/llm/claude/tests/test_side_reasons.py tests/test_api_topic_question_readings.py tests/test_brand_name.py` → 61/61 passed
- `vitest run src/components/home/sideReasons.test.tsx src/styles/noAllCaps.test.ts src/paleText.guard.test.ts` → 18/18 passed
- `eslint --max-warnings 0` on `sideReasons.ts`, `SideReasons.tsx`, `sideReasons.test.tsx`, `questionReads.ts` → 0 errors, 0 warnings
- ODCS YAML validation passed for all 3 contract files

**Not run in this read-only session:**
- `ruff check` (`ruff` is not installed in this shell)
- `dbt ls` / warehouse build (read-only mode)

## Verdict

**`approve`** — 0 Blocking, 0 Should fix, 7 minor optional Nits.

Safe to merge once the pending required CI checks (`Backend Tests`, `Frontend Build`, `API Types`, `Documentation Build`) complete green on the PR head.
