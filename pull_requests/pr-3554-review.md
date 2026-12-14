---
pr: 3554
branch: fix/3552-openpublica-audio-5xx-download
title: "fix(llm): retry archive.org 5xx, download video files before extracting audio, keep the batch going"
author: jcbowyer
reviewed_at: 2026-12-14
reviewer: coordinator (Claude Code agent that wrote the PR; no separate subagent, to keep token use low)
verdict: approve-with-nits
---

# PR Review: fix(llm): retry archive.org 5xx, download video files before extracting audio, keep the batch going

## Summary

The PR fixes the crash that ended the 2026-12-14 OpenPublica audio batch with 311 meetings unread: a 5xx from
archive.org or a government host is now retried after 30, 90 and 180 s. The error body is read before it is raised,
and `_exc_class` can no longer raise `ResponseNotRead`. Video-only archive.org items and direct media file links are
downloaded with Range resume and extracted locally, instead of being streamed through ffmpeg for 25 to 50 minutes. A
20 GB free-disk guard stops downloads that would fill the disk, and a meeting's download or disk failure fails only
that meeting. The 403 / second-429 stop rule and the batch's quota and missing-key exit codes are unchanged. Tests use
mocked httpx transports and cover each behaviour. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5, plus this review file
- Areas touched: packages (llm), web_docs
- Commits: 8b16c0045 fix(llm): retry archive.org 5xx, download video files before extracting audio, and keep the batch going; 9b832ef72 docs(pr-3554): auto-write rubric review (CI bot); this review commit
- Range reviewed: `8b688c2de..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (no keys, tokens or URLs with credentials; the test key value is the literal `test-key`).
- Fabricated data in a served path: clean (no `api/` or `web_app/` change).
- Personal data: clean.
- Privacy and data ethics (scraping): the change keeps `open-navigator` as the user agent and one request at a time. A
  403 or a second 429 still raises `DownloadRefused` and stops the batch. A 5xx is retried only 3 times, with growing
  waits that also honour Retry-After. That is backing off, not retrying harder.
- Destructive data changes: the only files deleted are the meeting's own downloaded video in its work dir under
  `data/cache/gemini_audio/<id>/_audio`, which the run created and which `MeetingAudio.close` already removed. No
  warehouse change.

## Strengths
- The root cause is fixed in two places: the body is read before raising (`_raise_for_status`), and
  `_response_text` is defensive.
- One shared helper, `_wait_before_retry`, keeps the 403/429/5xx rule the same in `_get`, `_stream_to` and
  `check_media_url`.
- Disk guard runs before the request when archive.org lists a size, and again once the host announces Content-Length.
- The batch test runs the real download code with an always-502 transport, the path that crashed in production.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `packages/llm/src/llm/gemini/openpublica_audio.py` `_stream_to`: a partial video download is not kept across
  separate runs (the work dir is removed when a meeting ends), so a rerun after a failed 1.2 GB download starts from
  byte 0. Resume works within one run. This is acceptable for now, and the PR notes it under "Not in this PR".
- The disk guard now also applies to the small MP3 derivatives. With less than 20 GB free, even a 70 MB MP3 is
  refused. That is the intended margin, but an operator reading `DiskSpaceLow` on an MP3 may be surprised. The message
  names the free space and the margin.
- Fixed after the first CI run: Backend Tests failed on `llm/gemini/tests/test_openpublica_audio.py::test_ffmpeg_reconnects_and_its_short_output_is_refused`, an in-source test written for the old stream-the-original behaviour. It is now split in two: a listed original is downloaded and extracted (short output still refused), and ffmpeg reconnects when it reads an `.m3u8` stream. That file's persistent-503 test now patches `time.sleep` (it had waited the real 300 s), and its fixture patches `free_bytes` so a small CI disk can't fail the downloads.
- Follow-up #3571 (`action-item`): five tests in that file also fail locally on `main` because they read the machine's real Gemini key state. CI passes them, and the cause is unrelated to this PR.
- Fixed during review: CodeQL flagged `host.endswith("googleapis.com")` in `_exc_class` as incomplete URL substring sanitization (a host such as `evilgoogleapis.com` would match). The check now compares the exact host of `INTERACTIONS_URL`. It only chooses a failure class, so it was never a security hole, but the exact match is correct.
- Fixed during review: a module docstring line over 120 characters was reflowed, and a redundant `OSError` check in
  `run_batch` was removed (`_exc_class` already classes `OSError` as `media`).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | #3552 has Problem, Done when, Contract, Read first, a Story line, and a Jira subtask (SCRUM-2334 under the triage story); branch `fix/3552-...`; PR says `Closes #3552` |
| Conventional Commits | Yes | `fix(llm): ...` with the co-author trailer |
| No fabricated data | Yes | Nothing served |
| New Python in `packages/` | Yes | All in `packages/llm`; nothing in `scripts/` |
| dbt for transformations | N/A | |
| Naming / Keys / Calendar years | N/A | |
| Docs | Yes | `web_docs/docs/development/topic-sentiment-diarization-plan.md` ("OpenPublica recordings") updated in the same PR |
| Telemetry and logging | Yes | loguru warnings on each retry and download |
| Tests | Yes | `packages/llm/tests/test_openpublica_download_3552.py`; the batch test fails on main (ResponseNotRead) |
| Shared libraries | Yes | Full `packages/llm/tests` run: 868 passed. No dependents of these modules in `api/` or `tests/` (grep) |

## Test Coverage
New tests, with mocked `httpx.MockTransport` and no network:
- a 502 followed by a 200 downloads after one wait;
- `_get` retries a 503 and a 504;
- a persistent 502 raises a readable error classed `media`;
- `_exc_class` does not raise on an unread streamed response;
- a 403 is not retried;
- an archive.org original with no derivative is downloaded and then extracted, the video is deleted, and ffmpeg
  streaming is never called;
- a direct `.mp4` is downloaded, while an `.m3u8` is streamed;
- the disk guard refuses before any request, and again on an announced length;
- a three-meeting batch (persistent 502, `OSError`, `DiskSpaceLow`) records all three as failed with class `media`
  and exits 0.

Run locally: `pytest packages/llm/tests` passed 868 tests; in `packages/llm/src/llm/gemini/tests/test_openpublica_audio.py`, 28 passed and 5 failed, the same 5 that fail on `main` here (#3571); `ruff check` and `ruff format --check` on the changed files
are clean.

## Verdict
approve-with-nits. Merge once the required CI checks are green.
