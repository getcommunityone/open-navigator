---
pr: 3220
branch: feat/3217-openpublica-pass1
title: "feat(llm): Pass 1 transcribes OpenPublica meetings from their archive.org recording (#3217)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: read-only reviewer subagent (general-purpose, Sonnet) and coordinator
verdict: approve
---

# PR Review: feat(llm): Pass 1 transcribes OpenPublica meetings from their archive.org recording (#3217)

## Summary

Pass 1 can now read an OpenPublica meeting (`openpublica:<id>`) from its archive.org recording. It downloads the audio
politely, cuts it into the same 30-minute slices, uploads them through the Gemini Files API, and sends them with the
same prompt, cap and accounting. The worst case is priced at the audio rate. Every upload and the local audio are cleaned
up afterwards.

A simple duplicate guard (±3 days plus spoken-text overlap) skips meetings already read from YouTube, and never skips on
a date alone. `meeting_reading` places these reads on their government, and the map links open the OpenPublica meeting
page.

The reviewer found two Important issues and three Minor ones. All five were verified and fixed in `d4558b774`, with
tests. Nothing blocking remains: approve.

## Scope of Change

- Files changed: 14, +1,753 / -16, excluding the generated ODCS contract and this file.
- Areas touched: packages (llm), dbt_project, web_app, web_docs.
- Commits:
  - a83cdd6c5 feat(llm): Pass 1 transcribes OpenPublica meetings from their archive.org recording (#3217)
  - d4558b774 fix(llm): a refused download stops the OpenPublica batch; check remote files before ffmpeg (#3217)
  - b90924189 docs(pr-3220): auto-write rubric review (CI bot; overwritten by this file)
- Range reviewed: `36851e47d..a62f76068`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at writing (read again before merge) |
| Documentation Build | pending at writing |
| Backend Tests | pending at writing |
| API Types | pending at writing |
| PR conventions | pending at writing |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. Keys are read by environment variable name only.
- **Fabricated data:** clean. Nothing new is served except `meeting_reading.video_url` and `jurisdiction_id`, both from
  `meeting_openpublica`.
- **Personal data:** clean.
  - Transcripts are read only to compute an overlap figure. They are not written to the meetings file.
  - No speaker names enter any served path.
- **Privacy / scraping:** clean.
  - Requests identify as `open-navigator` and go one at a time. archive.org is a public archive, and Granicus and
    CivicClerk are covered by the public meeting platform rule.
  - A 403, or a second 429, now stops the batch.
- **Destructive data changes:** clean.
  - The only deletion is `out_dir/_audio`, the run's own audio.
  - The test fixture is a 6 KB synthetic tone.

## Strengths

- The YouTube path is pinned by a test that compares its exact request body.
- The cap holds at the real audio rate (32 tokens a second), and a test proves a cap enough for video stops an audio
  slice.
- On real data the duplicate guard separates copies (overlap 0.68 to 0.75) from other meetings (under 0.01). It caught two
  cases the exact-date rule got wrong.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important): both fixed in d4558b774

1. **A refused download did not stop the batch.** (`audio_extract.py`, `run_batch`)
   - `DownloadRefused` was caught as a generic `RuntimeError`, so the batch moved on to the next archive.org file.
   - Fix: the batch now records `download_refused` and returns 1.
   - Test: `test_a_refused_download_stops_the_batch`.
   - Also: an archive.org 5xx now raises instead of being read as "no copy" (`test_an_archive_org_error_is_not_read_as_no_copy`).
2. **ffmpeg reads bypassed the 403/429 rule.** (`openpublica_audio.py`, `audio_from_url`)
   - Fix: every remote file ffmpeg reads is first checked by `check_media_url`. That is one headers-only GET under the
     same rule, and it refuses anything that is not audio or video, such as a meeting's HTML page.
   - Test: `test_ffmpeg_reads_only_a_recording_and_obeys_a_403`.

### 🔵 Nits / suggestions (Minor): all fixed in d4558b774

3. **An upload was deleted while its background request might still run.** The upload is now kept while the request is
   unresolved, and it expires after 48 hours. Test: `test_an_unresolved_slice_keeps_its_upload_and_a_finished_one_deletes_it`.
4. **The audio was downloaded before the reuse and cap checks.** It is now fetched only when a slice will be sent. Test:
   `test_a_rerun_with_every_slice_saved_downloads_nothing`.
5. **The streaming 429 ignored `Retry-After`.** Both paths now share `_refusal`.
6. **CodeQL (high): incomplete URL substring sanitization** in `archive_identifier` (`endswith("archive.org")` accepted `evilarchive.org`). Fixed in `3d6ef6067` with an exact host match, and tested.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `feat/3217-…`; `Closes #3217`; the issue has all four parts |
| Conventional Commits | yes | Co-author trailer on both commits |
| No fabricated data | yes | |
| New Python in `packages/` | yes | `python -m llm.gemini.openpublica_audio meetings`; nothing in `scripts/` |
| dbt for transformations | yes | Placement and `video_url` are in `meeting_reading.sql` |
| Naming | yes | |
| Keys | yes | The PK (video_id, prompt_version) is unchanged and the grain checked; the FK to jurisdictions holds (inner join to jurisdictions) |
| Calendar years | n/a | |
| Scope label / match evidence | n/a | |
| Docs | yes | `topic-sentiment-diarization-plan.md` (Pass 1, Code) |
| Telemetry and logging | yes | loguru |
| Tests | yes | Each behaviour change is tested; Gemini and the Files API are faked |
| Shared libraries | yes | `pytest packages/llm`: 1,230 passed |

## Test Coverage

Run locally:

- `pytest packages/llm`: 1,230 passed.
- `ruff check` on the changed Python files: clean.
- vitest for `meetingHref`, `questionReads` and `compareLayers`: 54 passed. `npx tsc --noEmit`: clean.
- `dbt ls --select meeting_reading+`: meeting_reading_side, meeting_reading_turn, meeting_reading_vote,
  topic_place_reading.
- The rendered `meeting_reading` SQL on the local warehouse: 271 rows with a unique PK, the same as the live mart.
- The ffmpeg slicing test uses a 3-second local tone and is skipped where ffmpeg is missing.
- No paid call is made.

## Verdict

**Approve.** Merge once the required CI checks are green on the head commit.
