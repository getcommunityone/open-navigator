---
pr: 5942
branch: feat/5938-leader-frame-analysis
title: "feat(frames): leader pros/cons by Boydstun frame and cross-jurisdiction arguments (#5938)"
author: jcbowyer
reviewed_at: 2026-12-31
head_sha: 3fd28f29eb1d7866252448ab03f30ac4aeaf7582
reviewer: Independent PR Reviewer (gemini-pro, read-only) + coordinator
verdict: approve-with-nits
---

# PR Review: feat(frames): leader pros/cons by Boydstun frame and cross-jurisdiction arguments (#5938)

## Summary
Re-review at `3fd28f29e` confirms that **both prior 🔴 Blocking findings and all 6 prior 🟡 Should-fix findings are resolved**, and all active GitHub CI checks pass (`Frontend Build`, `Backend Tests`, `API Types`, `Documentation Build`, `CodeQL`, `PR conventions`, `Trusted author`).

Independent read-only verification against the local `open_navigator` `public` schema confirms that `_views_for_source(...)` completely eliminates cross-side and `decision_speakers`-only misattribution across all 675 `instance_argument` links (**`total=364, confirmed=275, match_ok=364, match_bad=0`**, down from 515 pre-fix with 85 opposite-view + 60 `ds_only`), and `AND ca.question_id <> $4` eliminates all same-question siblings in `similar_arguments` (**`total_args=132, same_q_leaks=0`**, down from 59). All remaining observations are minor non-blocking 🔵 Nits. Verdict: **`approve-with-nits`**.

## Scope of Change
- Files changed (cumulative `14848b8d2..3fd28f29e`, excluding generated `web_app/src/lib/api.types.ts` and `pull_requests/*`): 11 (+2107 / -15)
- Fix commit re-reviewed (`3fd28f29e`): 7 files (+447 / -183)
  - `api/routes/policy_questions.py`
  - `tests/test_api_leader_frame_analysis_5938.py`
  - `web_app/src/components/frames/ArgumentLeadersPanel.tsx`
  - `web_app/src/components/frames/LeaderFrameAnalysis.test.tsx`
  - `web_app/src/components/frames/LeaderFrameProfileSection.tsx`
  - `web_app/src/components/frames/QuestionFrameProfile.tsx`
  - `web_docs/docs/development/leader-frame-analysis-design.md`
- Areas touched: `api`, `web_app`, `web_docs`, `tests`
- Commits:
  - `6e9929bdf` `feat(frames): leader pros/cons by Boydstun frame and cross-jurisdiction arguments (#5938)`
  - `e6d5f0df8` `docs(pr-5942): auto-write rubric review [skip review]`
  - `3fd28f29e` `fix(frames): isolate source_view attribution and fix review findings (#5938)`
  - (Subsequent workflow commit `79853cb3e` `docs(pr-5942): auto-write rubric review [skip review]` touches only `pull_requests/pr-5942-review.md`.)
- Range reviewed: `14848b8d2..3fd28f29e`

## CI Status
Checked on PR #5942 (head `79853cb3e`):

| Check | Status |
|---|---|
| `CI - Build & Test / Frontend Build (TypeScript + Vite)` | ✅ SUCCESS |
| `CI - Build & Test / Backend Tests (Python)` | ✅ SUCCESS |
| `CI - Build & Test / API Types (OpenAPI -> TypeScript)` | ✅ SUCCESS |
| `CI - Build & Test / Documentation Build (Docusaurus)` | ✅ SUCCESS |
| `CI - Build & Test / Detect Docker-relevant changes` | ✅ SUCCESS |
| `CI - Build & Test / Docker Build Test (Full Stack)` | ⏭️ SKIPPED |
| `CodeQL` (`actions`, `javascript-typescript`, `python`) | ✅ SUCCESS |
| `PR conventions (linked issue)` | ✅ SUCCESS |
| `PR conventions / Write pull_requests/pr-N-review.md` | ✅ SUCCESS (duplicate run skipped) |
| `Trusted author` | ✅ SUCCESS |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys, passwords, tokens, or credentialed URLs added.
- **Fabricated data in a served path:** clean. No hard-coded/placeholder figures; `source_view` isolation now ensures 364/364 emitted official attributions match the `held_by` list of the argument's own `source_view` (`match_bad=0`). `QuestionFrameProfile` labels `member_count` sums explicitly as `"snippets"` and wraps the bars in `ChartFrame`.
- **Personal data:** clean. Private residents, candidates, and minors are excluded by `officials_in_meeting`; `decision_speakers` joins are removed; `person_id` links require a unique roster match (`not heard`) with office-family disambiguation; `_FRAME_REDACT_FIELDS` now includes `question_text`, `canonical_text`, and `argument_label`, and real `redact_response` execution is tested.
- **Privacy and data ethics (#1080):** clean. Sitting-official filter (`office IN ('government', 'county', 'school_board') AND coalesce(is_current, true)`) is enforced with no fallback append; verified former official returns empty.
- **Content safety (#4997):** clean. `is_unsafe_speech` filters verbatim excerpts and headlines before serving.
- **Nonprofit and neutral (#4310, #4493):** clean. `_NEUTRAL_NOTE` matches `NEUTRAL_LINE` character-for-character; `<NeutralLineNote />` renders visibly on `QuestionFrameProfile.tsx`, `LeaderFrameProfileSection.tsx`, `PolicyQuestionPage.tsx`, and `PersonDetail.tsx`; no endorsements, ratings, scorecards, partisan labels, or giving links; Pro and Con shown together; excerpts are prefixed with `"Recorded point: "` instead of curly quotation marks.
- **Destructive or bulky data changes:** clean. No deletions, no `data/cache/` edits, no DDL outside dbt.

## Resolution of Prior Findings
| Prior Finding | Status | Verification |
|---|---|---|
| 🔴 Blocking #1: Cross-side / `decision_speakers` misattribution + curly quotes | ✅ Resolved | `_views_for_source()` restricts `competing_views` to the matching `source_view`; `decision_speakers` removed; DB check across all 675 `instance_argument` links gives `total=364, confirmed=275, match_ok=364, match_bad=0`; curly quotes replaced with `"Recorded point: "` in both UI panels. |
| 🔴 Blocking #2: `noAllCaps.test.ts` CI failure (`ArgumentLeadersPanel.tsx:13,74`) | ✅ Resolved | `uppercase tracking-wide` removed; local `noAllCaps.test.ts` and CI `Frontend Build` both pass. |
| 🟡 Should fix #1: `similar_arguments` missing `question_id <> $4` | ✅ Resolved | Added `AND ca.question_id <> $4` (`api/routes/policy_questions.py:1244`); DB check across all 132 canonical arguments gives `same_q_leaks=0`; asserted in unit test. |
| 🟡 Should fix #2: Cross-meeting batching into `officials_in_meeting` | ✅ Resolved | Decisions grouped by `(place, c1_event_id or source_id)` in all three loops (`665/675` have real `c1_event_id`, 10 fall back safely to `source_id`). |
| 🟡 Should fix #3: `get_leader_frame_profile` sitting-official filter bypass | ✅ Resolved | Checks `office IN ('government', 'county', 'school_board')` and `is_current is not False` (verified `asyncpg.Record.get` exists); removed fallback append; verified former official returns empty. |
| 🟡 Should fix #4: Name-only matching across offices | ✅ Resolved | Added `_norm_name()`, `_unique_person_ids_with_role()`, and `_match_person_id()` using `api.reel_map_rules.find_office`; fails safe (`None`) on duplicate office titles. |
| 🟡 Should fix #5: `ChartFrame` + unlabelled `member_count` | ✅ Resolved | Wrapped `QuestionFrameProfile` in `<ChartFrame>` with `BAR_COLORS` legend (`Snippets for` / `Snippets against`), explicit `"snippets"` unit labels, `places_count`, and `<NeutralLineNote />`. |
| 🟡 Should fix #6: Stubbed `redact_response` test + missing fields | ✅ Resolved | Added `question_text`, `canonical_text`, `argument_label` to `_FRAME_REDACT_FIELDS` and added `test_argument_leaders_real_redaction_strips_home_address` running real `redact_response`. |
| 🔵 Nits #2–#9 (self-`city`, full `pkey`, doc drift, `NeutralLineNote`, `coalesce(state_code, '')`, `(frame_id, frame_label)` join, `I001`, peer heading) | ✅ Resolved | All verified in `git show 3fd28f29e`; `ruff check` from repo root reports `All checks passed!`. |

## Strengths
- Clean, minimal fix commit (`3fd28f29e`) addressing every verified defect without expanding scope.
- `match_bad=0` across all 364 official-to-argument attributions and `same_q_leaks=0` across all 132 canonical arguments on the local warehouse.
- Real `redact_response` coverage added alongside `source_view` isolation, missing `source_view`, `ca.question_id <> $4`, and `is_current=False` tests.
- All required and optional CI jobs green.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. **Internal SQL identifiers in reader-facing `titleSupport`** (`web_app/src/components/frames/QuestionFrameProfile.tsx:35`): `titleSupport` says `"Counts sum canonical_argument.member_count (clustered argument snippets from competing_views)..."`. In a follow-up, replace with plain words (e.g., `"Counts add up recorded argument points extracted from meetings, not unique places or officials."`) per `AGENTS.md` ("Plain words up front").
2. **Silent `LIMIT 100` / `LIMIT 200` caps** (`api/routes/policy_questions.py:1224`, `1435`, `1546`): Rows used for `leaders`, `frame_totals`, and `similar_leaders` are capped without a `truncated` flag or total count. (Tuscaloosa currently has 186 `ia` rows vs `LIMIT 200`.)
3. **Known Tier 0 schema limit for multiple `counter_views[]` entries** (`api/routes/policy_questions.py:966-986`): Because `public.instance_argument.source_view` stores `'counter'` rather than an array index into `counter_views[]`, decisions with multiple counter views keep all counter-view `held_by` lists together (zero `dominant` ↔ `counter` cross-contamination).
4. **Unit label on `LeaderFrameProfileSection` frame pills** (`web_app/src/components/frames/LeaderFrameProfileSection.tsx:32`): `For: {f.pro_count} · Against: {f.con_count}` could say `points` or `records` for extra clarity.
5. **Minor test gaps for follow-up** (`tests/test_api_leader_frame_analysis_5938.py`): Consider adding direct tests for (a) `_match_person_id` disambiguating same-name officials across different offices, and (b) private full-name shortening (`"First L."`) alongside home-address redaction in `test_argument_leaders_real_redaction_strips_home_address`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `feat/5938-leader-frame-analysis`, PR has `Closes #5938`, issue #5938 has all 4 parts + Jira `SCRUM-3453` / `READ-3.1` |
| Conventional Commits | Pass | `feat(frames): ...` and `fix(frames): ...` |
| No fabricated data | Pass | `match_bad=0` across all 364 real warehouse attributions; snippets explicitly labelled |
| New Python in `packages/` | Pass | Nothing added to `scripts/`; `api/policy_frames.py` belongs in `api/` |
| dbt for transformations | Pass | Reads existing `public` marts; thin Python mirror of `policy_frame.csv` |
| Naming | Pass | No `dim_`/`fact_`; `state_code` used on wire and expanded in UI |
| Keys | N/A | No new dbt models |
| Calendar years | N/A | No bare calendar-year fields (`occurred_at` is date/ISO) |
| Scope label matches filter | N/A | `PolicyQuestionPage.tsx` is unscoped/national; counts match |
| Match evidence on filtered tiles | Pass | Plain text `"Recorded point: ..."` with no `dangerouslySetInnerHTML` |
| Docs | Pass | `web_docs/docs/development/leader-frame-analysis-design.md` updated for `source_view`, `(place, meeting)`, `_FRAME_REDACT_FIELDS`, and `is_unsafe_speech` |
| Telemetry and logging | Pass | All 3 endpoints wrapped in OpenTelemetry spans |
| Tests | Pass | `pytest` (6/6), `vitest` (5/5 incl. `noAllCaps.test.ts` and `paleText.guard.test.ts`), and all CI suites green; minor test nits noted above |
| Shared libraries | N/A | No changes under `packages/` |

## Test Coverage
- **Run locally (read-only):**
  - `pytest tests/test_api_leader_frame_analysis_5938.py -q --maxfail=3` → **6 passed** (7.97s)
  - `cd /home/developer/projects/on-5938 && ruff check api/policy_frames.py tests/test_api_leader_frame_analysis_5938.py && ruff check --select I001,F api/routes/policy_questions.py` → **All checks passed!** (exit 0)
  - `npx vitest run src/components/frames/LeaderFrameAnalysis.test.tsx src/styles/noAllCaps.test.ts src/paleText.guard.test.ts` → **3 files passed, 5 tests passed**
  - Read-only Postgres verification on local `open_navigator` `public` schema:
    - `asyncpg.Record.get`: `True`
    - Global post-fix `source_view` check across all 675 `instance_argument` links: **`total=364, confirmed=275, match_ok=364, match_bad=0`**
    - Global post-fix `similar_arguments` check: **`total_args=132, same_q_leaks=0`**
    - `c1_event_id` null rate: `10 / 675` (safe fallback to `source_id`)
    - Endpoint smoke tests: Cassius Lanier (`args=43, frames=5, similar_leaders=0`), argument `dca2f69c64e56f7b30e8202177dc1cfc` (`leaders=5, confirmed=4, unique_pids=3, similar=6, same_q=0`), former `is_current=false` official (`args=0, frames=0, similar=0`)
- **CI:** All active required checks green on PR #5942.

## Verdict
**`approve-with-nits`** — Ready to merge. Both prior Blocking issues and all 6 Should-fix items are fixed and independently verified on CI and the local warehouse. The 5 remaining nits are minor polish items that do not block merge.
