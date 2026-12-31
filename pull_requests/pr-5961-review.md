---
pr: 5961
head_sha: 430468f300a72fb536b31c452803471194285adc
branch: fix/5958-plain-reason-copy
title: "fix(ui): remove the word \"frame\" from reader-facing reason copy (#5958)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: independent read-only review subagent
verdict: approve-with-nits
---

# PR Review: fix(ui): remove the word "frame" from reader-facing reason copy (#5958)

## Summary
Applies the owner's 2026-12-31 wording rule from #5958 across the four reader-facing UI files introduced in #5942: removes the visible word `"frame"` / `"frames"`, drops the academic parenthetical label and raw SQL identifiers from `QuestionFrameProfile.tsx`, adds a unit cue on `LeaderFrameProfileSection.tsx` pill counts, introduces `everydayReasonLabels.ts` mirroring all 15 `policy_frame.csv` everyday labels for `PolicyQuestionPage.tsx`, adds visible-text tests in `LeaderFrameAnalysis.test.tsx`, and documents the rule in both design docs. All 15 labels match `api/policy_frames.py`, `dbt_project/seeds/policy_frame.csv`, and the `frame-analysis.md` table verbatim in key, value, and order. No reader-facing `"frame"` / `"frames"` words or academic labels remain when an everyday label exists, and neutrality, privacy, content safety, secrets, and fabricated-data scans are all clean. Verdict is **approve-with-nits**: one non-blocking Should fix (automated drift guard for the new TS copy of the 15 labels) and five minor nits.

## Scope of Change
- Files changed: 8 (+80 / -15, excluding generated files)
- Areas touched: `web_app`, `web_docs`
- Commits:
  - `430468f300a72fb536b31c452803471194285adc` `fix(ui): remove the word "frame" from reader-facing reason copy (#5958)`
  - Note: GitHub PR head is `3daae058cdb5d03b0e09178b6b34d46198f72d94`, a bot commit by `github-actions[bot]` (`docs(pr-5961): auto-write rubric review [skip review]`) that only adds `pull_requests/pr-5961-review.md` (+59 / -0). This review covers `430468f300a72fb536b31c452803471194285adc` only.
- Range reviewed: `e8fe871adb3a73e0860bf024e62079fe71fca7f2...430468f300a72fb536b31c452803471194285adc` (`git merge-base origin/main 430468f30`; note `main` advanced to `10f31fa0830062d29459be6ecd14fb691846e758` via #5953, PR is `MERGEABLE`)

## CI Status
Verified via `gh pr checks 5961 --repo getcommunityone/open-navigator` (0 cancelled, 0 failing, 11 successful, 2 skipped, 0 pending):

| Check | Status |
|---|---|
| `CI - Build & Test/Frontend Build (TypeScript + Vite)` | ✅ pass (4m44s) |
| `CI - Build & Test/Documentation Build (Docusaurus)` | ✅ pass (1m15s) |
| `CI - Build & Test/API Types (OpenAPI -> TypeScript)` | ✅ pass (4m2s) |
| `CI - Build & Test/Backend Tests (Python)` | ⏭ skipped (no backend files changed) |
| `CI - Build & Test/Detect Docker-relevant changes` | ✅ pass (8s) |
| `CI - Build & Test/Docker Build Test` | ⏭ skipped |
| `PR conventions/PR conventions (linked issue)` | ✅ pass (12s) |
| `PR conventions/Write pull_requests/pr-N-review.md` | ✅ pass (3s) |
| `Trusted author/Trusted author` | ✅ pass (5s) |
| `CodeQL` (+ `Analyze (actions)`, `Analyze (javascript-typescript)`, `Analyze (python)`) | ✅ pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. Regex scan across the full diff returned no API keys, passwords, tokens, credentialed URLs, `.env` content, or cookies.
- **Fabricated data in a served path:** clean. Only static UI copy and the 15 everyday category labels were added/updated; no counts, dollars, budgets, statistics, or placeholder defaults.
- **Personal data:** clean. No new storage, logging, API payload fields, or user data handling.
- **Privacy and data ethics (#1080):** clean. Sitting-official attribution rules and `redact_response` behavior are untouched; no private person enrichment, sensitive trait tagging, minor naming, scraping, or messaging changes.
- **Nonprofit and neutral (#4310, #4493):** clean. `NEUTRAL_LINE` remains visibly rendered via `NeutralLineNote` in `QuestionFrameProfile.tsx` and `LeaderFrameProfileSection.tsx` and directly at `PolicyQuestionPage.tsx:200`. No endorsements, ratings, partisan words, giving links, or emotional/loaded wording (`"Why people spoke for and against"`, `"Similar reasons on other questions"`, `"Reasons on the record"` are plain and measured).
- **Content safety (#4997):** clean. No safety filters removed or bypassed; `is_unsafe_speech` / `_safe_excerpt` paths in `api/routes/policy_questions.py` are untouched.
- **All-caps:** clean. Scan of added UI lines found only the internal TypeScript constant name `EVERYDAY_REASON_LABELS` (and caller/PR body reports `noAllCaps.test.ts` passed).
- **Destructive or bulky data changes:** clean. Only 8 small TS/TSX/MD files (+80 / -15).

## Strengths
- Minimal, focused diff matching issue #5958's contract exactly (no API, schema, route, URL param, or unrelated changes).
- Clean 4-way label parity verified directly by script: `dbt_project/seeds/policy_frame.csv`, `api/policy_frames.py`, `web_app/src/components/frames/everydayReasonLabels.ts`, and the table in `web_docs/docs/development/frame-analysis.md` all have the exact same 15 `frame_id -> everyday_label` entries in the same order, with zero `"frame"` / `"frames"` words.
- Full-file read and `git grep` confirm zero reader-facing `"frame"` / `"frames"` words or SQL table/column identifiers in `QuestionFrameProfile.tsx`, `ArgumentLeadersPanel.tsx`, `LeaderFrameProfileSection.tsx`, and `PolicyQuestionPage.tsx`. Remaining occurrences are strictly code comments, identifiers, `aria-labelledby`, `id`, `data-testid`, `queryKey`, and `ChartFrame` component import.
- Removes raw academic parenthetical `(f.frame_label)` from `QuestionFrameProfile.tsx` and replaces SQL identifiers in `titleSupport` with plain English.
- Both docs (`frame-analysis.md:75-78` and `leader-frame-analysis-design.md:92`) state the 2026-12-31 owner rule clearly and grammatically.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
1. **`web_app/src/components/frames/everydayReasonLabels.ts:5-21` & `web_app/src/components/frames/LeaderFrameAnalysis.test.tsx:205-219` — No automated parity check guards the new third copy of the 15 labels.**
   - *What's wrong:* `tests/test_api_leader_frame_analysis_5938.py:70-75` asserts `api/policy_frames.py` matches `dbt_project/seeds/policy_frame.csv`, while `LeaderFrameAnalysis.test.tsx` only checks `Object.keys(EVERYDAY_REASON_LABELS)).toHaveLength(15)` plus 2 spot-checks (`economic`, `policy_prescription_and_evaluation`). If a label changes in `policy_frame.csv`, the TypeScript map can drift silently.
   - *How verified:* `git grep` for `EVERYDAY_REASON_LABELS\|policy_frames\|everyday_frame` across `api/`, `tests/`, and `web_app/src/`; read `LeaderFrameAnalysis.test.tsx:205-219` and `tests/test_api_leader_frame_analysis_5938.py:70-77`.
   - *Fix:* Add a small drift-guard test (in Vitest reading `../dbt_project/seeds/policy_frame.csv`, or in `tests/test_api_leader_frame_analysis_5938.py` parsing `everydayReasonLabels.ts`) asserting all 15 entries match verbatim.

### 🔵 Nits / suggestions (Minor)
1. **`web_app/src/components/frames/everydayReasonLabels.ts:27` — `in` checks the prototype chain.**
   - *What's wrong:* `frameId in EVERYDAY_REASON_LABELS` evaluates `true` for inherited keys such as `"toString"` or `"constructor"`, which would return a function rather than falling back.
   - *How verified:* Direct inspection of line 27. Low risk because `frameId` is server-sourced from `public.canonical_argument`, not free user input.
   - *Fix:* Use `Object.hasOwn(EVERYDAY_REASON_LABELS, frameId)` (or `Object.prototype.hasOwnProperty.call(EVERYDAY_REASON_LABELS, frameId)`).
2. **`web_app/src/components/frames/QuestionFrameProfile.tsx:35` — Minor unit wording mismatch inside `ChartFrame`.**
   - *What's wrong:* `legend` (lines 31–32), row labels (lines 51, 55), and `aria-label` (line 69) say `"snippets"`, the heading says `"recurring points"`, and `titleSupport` says `"recorded points from meetings"`.
   - *How verified:* Checked `api/routes/policy_questions.py:1095-1096` (`pro_members` / `con_members` sum `canonical_argument.member_count`, i.e., clustered snippets) and read `QuestionFrameProfile.tsx:20-70`.
   - *Fix:* Align `titleSupport` with the legend/bars (`"Counts add up recorded snippets from meetings, not unique places or officials."`).
3. **`web_app/src/components/frames/LeaderFrameProfileSection.tsx:32` — Slightly ambiguous pill count wording.**
   - *What's wrong:* `For: {f.pro_count} · Against: {f.con_count} recorded` leaves slightly unclear whether `"recorded"` qualifies both counts and what unit is counted.
   - *How verified:* Checked `api/routes/policy_questions.py:1473-1487`, where each increment represents one deduplicated `(argument_id, source_id)` pair on record.
   - *Fix:* Optional wording polish such as `For: {f.pro_count} · Against: {f.con_count} (on record)`.
4. **`web_docs/docs/development/leader-frame-analysis-design.md:46-47` (and `frame-analysis.md:29,68`) — Pre-existing doc lines slightly lag the #5958 rule.**
   - *What's wrong:* `leader-frame-analysis-design.md:46-47` still reads `"everyday_frame shown first, research frame_id / frame_label available behind labels"`, which no longer matches `QuestionFrameProfile.tsx` omitting `({f.frame_label})`. In `frame-analysis.md`, line 29 still says `"never show them as the headline"` (now stricter: never shown to readers when an everyday label exists) and line 68 gives `"Privacy and our rights"` instead of the CSV label `"Privacy, rights and the law"` (line 88).
   - *How verified:* Full read of both markdown files.
   - *Fix:* Clarify line 46–47 refers to the API payload (hidden in reader-facing UI per #5958), and optionally tighten lines 29 and 68 in `frame-analysis.md` in a future doc touch.
5. **`web_app/src/components/frames/LeaderFrameAnalysis.test.tsx:11-12` & `PolicyQuestionPage.tsx:93-100` — Test scope notes; commit trailer.**
   - *What's wrong:* `PolicyQuestionPage.tsx`'s `ArgumentCard` is not directly rendered by a test (only `everydayReasonLabel` is unit-tested), and `visibleTextOf` strips HTML tags so `aria-label` attributes are not scanned by the `\bframes?\b` regex (`QuestionFrameProfile.tsx:69` is currently clean). Also commit `430468f30` has no `Co-Authored-By` trailer if an agent authored it.
   - *How verified:* Read `LeaderFrameAnalysis.test.tsx` in full, `PolicyQuestionPage.tsx:81-115`, and `git log --format='%H%n%s%n%b'`.
   - *Fix:* Optional follow-up test rendering `ArgumentCard` with an academic `frame_label` and verifying `everyday_label` renders instead; remember `Co-Authored-By` trailers on agent-authored commits.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `fix/5958-plain-reason-copy`; PR says `Closes #5958`; issue #5958 has `Story: READ-3.1`, Jira sync (`SCRUM-3464`), claim comment, `copy/content` label, no `cloud-agent` label, and all four headings (`Problem`, `Done when`, `Contract`, `Read first`). |
| Conventional Commits | ✅ | `fix(ui): remove the word "frame" from reader-facing reason copy (#5958)`. (Minor nit: no `Co-Authored-By` trailer if agent-authored.) |
| No fabricated data | ✅ | Clean scan. |
| New Python in `packages/` | n/a | No Python files changed. |
| dbt for transformations | n/a | No dbt/SQL changes. |
| Naming | n/a | No new schema/table/API fields. |
| Keys | n/a | No `public` models changed. |
| Calendar years | n/a | No year columns or wire fields touched. |
| Scope label matches filter | n/a | No filter/browse changes. |
| Match evidence on filtered tiles | n/a | No filtered tile or `dangerouslySetInnerHTML` changes. |
| Docs | ✅ | Updated `web_docs/docs/development/frame-analysis.md` and `leader-frame-analysis-design.md` (existing kebab-case paths with YAML frontmatter; no new root `.md`). |
| Telemetry and logging | n/a | No FastAPI or script changes. |
| Tests | ✅ | `LeaderFrameAnalysis.test.tsx` asserts updated copy, absence of `\bframes?\b`, `(Economic)`, `canonical_argument`, and `competing_views`, and tests `everydayReasonLabel`. (See Should fix #1 for cross-file parity guard.) |
| Shared libraries | n/a | No `packages/` changes. |
| Nonprofit & neutral / privacy / content safety | ✅ | `NEUTRAL_LINE` retained; plain measured copy; privacy and safety paths untouched. |

## Test Coverage
- **Verified directly during this review (read-only):**
  - `cd /home/developer/projects/on-5958/web_app && npx tsc --noEmit` → exit 0 (no errors, no warnings).
  - 4-way Python parity check (`dbt_project/seeds/policy_frame.csv` vs `api/policy_frames.py` vs `web_app/src/components/frames/everydayReasonLabels.ts` vs table in `web_docs/docs/development/frame-analysis.md`) → 15/15 exact matches, same key order, no `"frame"` / `"frames"` in any label.
  - `git grep` word-boundary and non-identifier scans for `frame` / `frames` across all 4 UI components + `everydayReasonLabels.ts` → zero reader-facing leaks.
  - Diff scans for secrets, loaded neutrality words, `dangerouslySetInnerHTML`, and added all-caps strings → clean.
  - `gh pr checks 5961 --repo getcommunityone/open-navigator` → 11 passed, 2 skipped, 0 failed.
- **Reported as already passed (not re-run in this read-only review):**
  - `vitest run src/components/frames/LeaderFrameAnalysis.test.tsx src/styles/noAllCaps.test.ts src/paleText.guard.test.ts` → 3/3 files passed (6/6 tests).
  - `eslint --max-warnings 0` on all 6 touched `.ts`/`.tsx` files → 0 errors, 0 warnings.
  - `pytest -q tests/test_brand_name.py` → 9 passed.
  - Parity check against `api/policy_frames.py` → 15/15 exact matches.
- **Gap:** No automated test verifies `everydayReasonLabels.ts` stays in sync with `policy_frame.csv` / `api/policy_frames.py` across all 15 entries (Should fix #1), and `PolicyQuestionPage.tsx` `ArgumentCard` is not directly rendered in a test (Nit #5).

## Verdict
`approve-with-nits` — Ready to merge once the review file is updated on top of `3daae058cdb5d03b0e09178b6b34d46198f72d94`. All required GitHub CI checks pass, all scans are clean, all 15 labels match verbatim across CSV, API, UI, and docs, and no reader-facing `"frame"` / `"frames"` copy or academic codebook labels remain when an everyday label exists. Follow-up polish (automated 15-label TS/CSV parity test, `Object.hasOwn`, `titleSupport` `"snippets"` wording, and clarifying `leader-frame-analysis-design.md:46-47`) is non-blocking.
