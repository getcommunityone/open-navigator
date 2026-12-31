---
pr: 5910
branch: feat/5801-openpublica-reel-captions
title: "feat(reels): enable live captions and Said in this clip on Open Publica Reels (#5801)"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: Independent PR Reviewer (gemini-pro, read-only) + coordinator
verdict: approve-with-nits
---

# PR Review: feat(reels): enable live captions and Said in this clip on Open Publica Reels (#5801)

## Summary
PR #5910 enables live synced captions (`ClipCaptions`) and "Said in this clip" on Open Publica MP4 Reels by adding an `_openpublica_transcript_fallback()` in `GET /api/meeting/{video_id}/transcript`, adding an optional `clockRef` prop on `FileReelPlayer.tsx`, and rendering `ClipCaptions` for file clips in `ReelStage.tsx` (with `showOwnCaptions={NOOP}`). Follow-up commits `1a58fab0e` and `c5328fc13` resolved the previous `CodeQL` path-injection blocker (using `^[a-z0-9]{24}\Z` with `.fullmatch()`, `os.path.normpath` + `startswith(base + os.sep)` in `_cache_path()`, single `target` computation in `_write_cache()`, and DB-stored `canonical_id = str(row["meeting_id"])`), moved `fileClock.current = null` into `useEffect`, synced the clock on pause/end, guarded `math.isfinite`, logged `503`, recorded the `get_openpublica_transcript` decision on `#5801`, expanded tests (`8/8` pytest passed), and logged follow-up `#5911` (`SCRUM-3435`, Story `CORE-4.2`) for single-pass threaded redaction with `m.jurisdiction_type`. All **12/12 CI checks are green** (including `CodeQL`), all local targeted checks pass, and no blocking or should-fix issues remain. **Verdict: `approve-with-nits`.**

## Scope of Change
- Files changed (against PR base `ce9415bec`, from `gh pr view 5910 --json files`): **8 non-generated files (+396 / -18)**, excluding generated `web_app/src/lib/api.types.ts` (+1 / -1) and bot-added `pull_requests/pr-5910-review.md` (+61 / -0):
  - `api/routes/meetings.py` (+64 / -1)
  - `api/routes/openpublica_meetings.py` (+17 / -8)
  - `tests/test_api_openpublica_meeting_transcript_5801.py` (+241 / -0)
  - `web_app/src/components/reels/FileReelPlayer.tsx` (+27 / -3)
  - `web_app/src/components/reels/FileReelPlayer.test.tsx` (+7 / -2)
  - `web_app/src/components/reels/ReelStage.tsx` (+16 / -3)
  - `web_app/src/components/reels/ReelStage.fileClip.test.tsx` (+23 / -0)
  - `web_docs/docs/development/reels-design.md` (+1 / -1)
- Areas touched: api / web_app / web_docs / tests
- Commits:
  - `bec579bfc` `feat(reels): enable live captions and Said in this clip on Open Publica Reels (#5801)`
  - `c932f2865` `docs(pr-5910): auto-write rubric review [skip review]` (bot)
  - `1a58fab0e` `fix(api): sanitize Open Publica cache path and tighten clockRef reset (#5801)`
  - `30da1a5bd` `docs(pr-5910): auto-write rubric review [skip review]` (bot)
  - `c5328fc13` `fix(api): use stored meeting_id and normpath barrier for Open Publica cache (#5801)`
  - `666cb4161` `docs(pr-5910): auto-write rubric review [skip review]` (bot, GitHub PR head)
- Range reviewed: `ce9415bec..c5328fc13` (code changes; re-verified diff `bec579bfc..c5328fc13`)

## CI Status
Verified on PR #5910 head `666cb41617266731c441b689ca83344a63ec1c2a` — **12 successful, 0 failing, 1 skipped (Docker), 0 pending**:

| Check | Status |
|---|---|
| `CodeQL` (PR gate) | ✅ SUCCESS (2s) |
| `CodeQL/Analyze (actions)` | ✅ SUCCESS (35s) |
| `CodeQL/Analyze (javascript-typescript)` | ✅ SUCCESS (1m8s) |
| `CodeQL/Analyze (python)` | ✅ SUCCESS (1m36s) |
| `CI - Build & Test/API Types` | ✅ SUCCESS (4m47s) |
| `CI - Build & Test/Backend Tests` | ✅ SUCCESS (11m40s) |
| `CI - Build & Test/Detect Changes` | ✅ SUCCESS (10s) |
| `CI - Build & Test/Documentation Build` | ✅ SUCCESS (1m37s) |
| `CI - Build & Test/Frontend Build` | ✅ SUCCESS (3m25s) |
| `PR conventions/PR conventions (linked issue)` | ✅ SUCCESS (8s) |
| `PR conventions/Write pull_requests/pr-N-review.md` | ✅ SUCCESS (4s) |
| `Trusted author/Trusted author` | ✅ SUCCESS (5s) |
| `CI - Build & Test/Docker Build Test` | ⏭️ SKIPPED (non-required) |

## Scans (secrets, fabricated data, personal data, privacy/ethics, content safety, nonprofit/neutrality, destructive data changes)
- **Secrets:** clean — no API keys, passwords, tokens, credentialed URLs, `.env` values, or cookies in the diff.
- **Fabricated data in a served path:** clean — no made-up/hardcoded civic or financial numbers outside tests; missing/failed/invalid transcripts return explicit `has_transcript=False` with `segments=[]`.
- **Personal data:** clean — no user address/location/identity stored or logged; private names/addresses in tests are synthetic (`Pendelton`, `4827 Elmwood Street`, `Jane Example`, `Testville`, `0123456789abcdef01234567`) plus public official `Kip Tyner`.
- **Privacy and data ethics (`AGENTS.md`, #1080):** clean for this change — fallback runs `redact_response` inside `openpublica_meetings` plus cross-segment `default_redactor().redact_segments(...)`; the pre-existing `m.jurisdiction_type` / `redact_school_given_names()` single-pass improvement is tracked in `#5911` (`SCRUM-3435`).
- **Content safety (`AGENTS.md`, #4997):** clean — `_openpublica_transcript_fallback` excludes cues matching `api.content_safety.is_unsafe_speech(t)`, covered by `test_openpublica_fallback_excludes_unsafe_speech_cues`.
- **Nonprofit and neutral (`AGENTS.md`, #4310):** clean — no endorsements, legislative positions, candidate content, places of worship, giving links, or loaded wording introduced.
- **Destructive or bulky data changes:** clean — no `data/cache/` deletions, no raw dumps committed, no DDL outside dbt; 8 non-generated files (+396 / -18).
- **Static security scan (`CodeQL`):** clean — previous 2 High path-injection alerts are resolved and `CodeQL` passes.

## Strengths
- Solid path-injection hardening in `api/routes/openpublica_meetings.py`: `^[a-z0-9]{24}\Z` with `.fullmatch()`, pure-string `os.path.normpath` + `startswith(base + os.sep)` containment check in `_cache_path()`, single `target = _cache_path(meeting_id)` in `_write_cache()`, and DB-stored `canonical_id = str(row["meeting_id"])` passed to cache helpers (never the request string).
- `api/routes/meetings.py` validates `openpublica_meetings._MEETING_ID_RE.fullmatch(op_id)` without `.strip()`, guards `math.isfinite(start_f)`, records `meeting.openpublica_fallback_status` on the span, logs `503` warnings, and uses `row.get(...)` uniformly.
- `FileReelPlayer.tsx` now calls `syncClock(video)` on `loadedmetadata`, `timeupdate`, `seeked`, `play`, `pause`, and `markEnded` (with `syncClock` in `markEnded`'s `useCallback` deps), and `ReelStage.tsx` resets `fileClock.current = null` inside `useEffect` rather than during render.
- Properly tracks follow-up `#5911` (`SCRUM-3435`, Story `CORE-4.2`) and records the 2026-12-31 `get_openpublica_transcript` vs `stg_openpublica__transcript` implementation note on `#5801`.
- Reuses `transcriptQuery` (`['meeting-transcript', videoId]`) between `ClipCaptions` and `SaidInClip`, and updates `web_docs/docs/development/reels-design.md` accurately in the same PR.

## Findings

### 🔴 Blocking (Critical)
None. (Previous Blocking #1 — 2 High `CodeQL` path-injection alerts at `api/routes/openpublica_meetings.py:260, 276` — is verified fixed in `1a58fab0e` and `c5328fc13`, and `CodeQL` is green.)

### 🟡 Should fix (Important, non-blocking)
None remaining open in this PR. (All previous items resolved or tracked: #1 single-pass threaded redaction with `m.jurisdiction_type` and `redact_school_given_names()` → logged as `#5911` / `SCRUM-3435`; #2 render-phase ref reset → fixed in `ReelStage.tsx:75-77`; #3 fallback-source note → posted on `#5801` on 2026-12-31; #4 backend edge-case tests → added in `tests/test_api_openpublica_meeting_transcript_5801.py`, JS DOM test noted below as Nit #2.)

### 🔵 Nits / suggestions (Minor)
1. **PR body accuracy (`_cache_path` description):** The PR body still states `CACHE_DIR.resolve() / is_relative_to(base)` (from `1a58fab0e`), whereas `c5328fc13` replaced it with `os.path.normpath` + `startswith(base + os.sep)` and DB-stored `canonical_id = str(row["meeting_id"])`.
2. **Frontend DOM event-level tests:** `FileReelPlayer.test.tsx` and `ReelStage.fileClip.test.tsx` remain `@vitest-environment node` SSR tests, so they do not assert runtime `clockRef.current` updates across `loadedmetadata`/`timeupdate`/`seeked`/`play`/`pause`/`markEnded`/reset, phrase exclusion of `"my name is Jane Example"` when `now` advances, or `SaidInClip` rendering on an `openpublica:` clip. Consider adding in Part 2 of `#5801`.
3. **`web_app/src/components/reels/FileReelPlayer.tsx:238`:** `handleError()` does not clear `clockRef.current` (harmless because `report('stopped')` halts extrapolation and `Try again` increments `take`, resetting it via `useEffect`).
4. **`api/routes/meetings.py:218-236`:** `is_unsafe_speech(t)` runs on `_openpublica_transcript_fallback`, not on the primary `event_documents` path (including Open Publica rows that already have `event_documents.segments`). Consider aligning in a follow-up.
5. **`web_app/src/components/reels/ReelStage.tsx:72`:** Safe today because `ReelsPage.tsx:512` passes `key={reel.id}`, though reusing `<ReelStage>` without a `key` across a paused file-clip swap would briefly leave `fileState` as `'stopped'` until `onPlay` fires.
6. **`web_app/src/components/reels/ClipCaptions.tsx:1-3`:** Header comment still mentions only YouTube ("YouTube's own captions stay on").
7. **Commit trailers:** `bec579bfc`, `1a58fab0e`, and `c5328fc13` have no `Co-Authored-By` trailer (relevant only if an agent authored them).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ Pass | Branch `feat/5801-openpublica-reel-captions`, PR says `Refs #5801`, issue has Attributes + all 4 sections + Jira `SCRUM-3366`, 2026-12-31 implementation note posted on `#5801`, follow-up `#5911` (`SCRUM-3435`) opened under `CORE-4.2`. |
| Conventional Commits | ✅ Pass | All three author commits follow `<type>(<scope>): <description>`; no `Co-Authored-By` trailer (Nit #7). |
| No fabricated data | ✅ Pass | Verified clean across diff. |
| New Python in `packages/` | ✅ Pass | No new files in `scripts/`. |
| dbt for transformations | ✅ Pass | No SQL or JSONB transformation added in Python. |
| Naming | ✅ Pass | `state_code`, `jurisdiction_name`, `jurisdiction_type` unchanged; no `dim_`/`fact_`. |
| Keys | N/A | No dbt/public schema changes. |
| Calendar years | N/A | No year fields added. |
| Scope label matches filter | N/A | No filter/browse/search scope change. |
| Match evidence on filtered tiles | N/A | No `dangerouslySetInnerHTML` or search highlighting added. |
| Docs | ✅ Pass | `web_docs/docs/development/reels-design.md` updated in same PR; no root `.md` added. |
| Telemetry and logging | ✅ Pass | `meeting.openpublica_fallback`, `meeting.openpublica_fallback_status`, and `meeting.segment_count` span attributes recorded; `503` logged with `logger.warning`. |
| Tests | ✅ Pass | 8 backend tests covering null/empty/missing rows, `404`/`502`/`503`, strict ID & `_cache_path` traversal/newline rejection, `NaN` start filtering, unsafe speech, PII redaction, and non-`openpublica:` guard; frontend SSR tests pass (event-level test noted as Nit #2). |
| Shared libraries | N/A | No changes under `packages/`. |
| Nonprofit / neutrality / content safety / privacy | ✅ Pass | `is_unsafe_speech` tested and enforced; no neutrality issues; `#5911` tracks single-pass `m.jurisdiction_type` + `redact_school_given_names()`. |

## Test Coverage
- **Run locally (read-only verification on `c5328fc13`, all passed):**
  - `flock /tmp/open-navigator-tests.lock nice -n 10 /home/developer/projects/open-navigator/.venv/bin/pytest tests/test_api_openpublica_meeting_transcript_5801.py -q --maxfail=3` → **`8 passed, 3 warnings in 2.64s`**
  - `/home/developer/projects/open-navigator/.venv/bin/ruff check tests/test_api_openpublica_meeting_transcript_5801.py` → **`All checks passed!`**
  - `/home/developer/projects/open-navigator/.venv/bin/ruff check api/routes/openpublica_meetings.py` → 41 pre-existing findings; **0 findings on any added/changed line** (only pre-existing `UP045` on `_read_cache` signature line 264).
  - `cd web_app && ./node_modules/.bin/eslint --max-warnings 0 src/components/reels/FileReelPlayer.tsx src/components/reels/ReelStage.tsx` → **exit 0** (TS 5.9.3 vs `@typescript-eslint/typescript-estree` `<5.4.0` version warning only).
  - `cd web_app && flock /tmp/open-navigator-tests.lock nice -n 10 ./node_modules/.bin/vitest run src/components/reels/FileReelPlayer.test.tsx src/components/reels/ReelStage.fileClip.test.tsx src/components/reels/ClipCaptions.test.tsx --maxWorkers=2` → **`Test Files 3 passed (3), Tests 20 passed (20)`**
- **Full CI on GitHub (`666cb4161`):** **12/12 passing** (including `Frontend Build`, `API Types`, `Backend Tests`, `Documentation Build`, `CodeQL`, `PR conventions`, and `Trusted author`).
- **Not tested:** DOM event-level `clockRef` updates in `FileReelPlayer` and `SaidInClip` rendering for an `openpublica:` clip (Nit #2).

## Verdict
**`approve-with-nits`**

All blocking issues are resolved, all 12/12 CI checks (including `CodeQL`) are green, follow-up `#5911` (`SCRUM-3435`) is logged under `CORE-4.2`, and the remaining items are minor nits. Ready to merge (optionally update the one `_cache_path` sentence in the PR body first).
