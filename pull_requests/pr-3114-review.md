---
pr: 3114
branch: feat/3090-meeting-page-summary
title: "feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090, part 1)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (agent /pr-review re-review after the fix; code read, local pytest/vitest/tsc/ruff, own API on 8096 + vite on 5196 + headless Playwright against the local warehouse)
head_sha: 3f70af668e49350b46396dabc0bc202f52eae383
verdict: approve-with-nits
---

# PR Review: feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090, part 1)

## Summary

This PR is part 1 of #3090, and its body says `Refs #3090`.
- `GET /api/meeting/{id}` gains `summary {text, source, model, made_at}` and `transcript_kind: "captions"`.
- The new `GET /api/meeting/by-video/{video_id}` returns the meeting page for a recording.
- `/meetings/:id` shows one "Summary" section directly under the video and above the transcript, with an ⓘ.
- `/meetings/video/:videoId` redirects to `/meetings/:id` and keeps `?t=`.

The earlier review blocked on one problem: 116 pages drew two AI summaries, one of them above the video. Commit 3f70af668 fixes it, and I checked the fix in the code, in vitest and live on `/meetings/4292`.

I checked all five points in the running UI: exactly one summary, an ⓘ that names the real source, nothing invented, the redirect keeping `?t=`, and the screenshots. All five hold. CI is green on the head commit. **The verdict is approve-with-nits.** One should-fix (the issue's Contract still names the wrong path) and three nits don't block the merge.

## Scope of Change

- Files changed: 11 code, test and doc files (+767 / -22). Not counted: this review file and six Git LFS screenshot
  pointers in `pull_requests/assets/pr-3114/`.
- Areas touched: api, web_app, web_docs, tests (plus `pull_requests/` assets)
- Commits (no merges):
  - 4cd39e857 feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090)
  - b128ca2bd docs(pr): screenshots for #3114 meeting summary and recording redirect (#3090)
  - 049031c57 docs(pr-3114): auto-write rubric review [skip review] (CI bot)
  - b51d82b99 docs(pr-3114): rubric review, request changes for the duplicate AI summary (#3090)
  - 3f70af668 fix(web): meeting page shows one summary under the video, the AI headline only when there is none (#3090)
- Range reviewed: `b6ca5ce82..3f70af668`

## CI Status

On head 3f70af668:

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | ✅ pass |
| Documentation Build (Docusaurus) | ✅ pass |
| Backend Tests (Python) | ✅ pass |
| API Types (OpenAPI -> TypeScript) | ✅ pass |
| PR conventions (linked issue) | ✅ pass |
| CodeQL / Analyze (actions, javascript-typescript, python) | ✅ pass |
| Write pull_requests/pr-N-review.md | ✅ pass |
| Docker Build Test | skipped (no Docker files changed; not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. I grepped the diff for key, token and credentialed-URL patterns and found nothing. The screenshots show only public meeting pages.
- **Fabricated data in a served path:** clean.
  - The summary text, model and date come only from warehouse columns: `event_meeting.meeting_summary`, `source_ai_model`, `extracted_at`, and `meeting_openpublica.summary`.
  - Local warehouse check: all 7,627 `public.event_meeting` rows with a summary have both `source_ai_model` and `extracted_at`, so the ⓘ never claims a model or date the row lacks.
  - The ⓘ leaves out any fact the source didn't record. Live, Open Publica's ⓘ has no "by" and no "Made".
  - With no summary the API returns `null` and the page says "No summary yet".
  - The test fixtures stay in the test files.
- **Personal data:** clean.
  - `summary.text` goes through the response's existing `redact_response`.
  - The by-video lookup returns only ids.
  - Nothing new is logged beyond the video id.
- **Destructive or bulky data changes:** clean. Nothing is deleted and no warehouse tables change. The screenshots are in Git LFS.

## Strengths

- **One place picks the summary.** `pick_summary` in the API sets the order: `event_meeting`, then `openpublica`, with `claude_pass2` reserved. The Open Publica query runs only when needed and can't fail the page.
- **The fix is a good one.** The #1846 AI headline doesn't draw above the video any more. It fills the same Summary section only when there is no summary and no analysed decisions, with its own ⓘ, so the page can't show two summaries.
- **The tests would have caught the bug.** `MeetingDetail.test.tsx` renders a response shaped like 4292's, and two of its three cases fail on the old page code.
- **The by-video lookup is safe and stable.**
  - It checks the id against `^[A-Za-z0-9_-]{6,64}$` before it queries.
  - When a recording sits on two rows, it picks the same row every time.
  - It runs in its own OpenTelemetry span.
  - The page draws only a skeleton while the lookup loads, so the video page doesn't flash before the redirect.
- **The follow-up is logged as an issue.** `api/app.py` doesn't mount the meetings router; that is #3113, labelled bug and action-item.

## Findings

### 🔴 Blocking (Critical)

None. The earlier blocker (two AI summaries on 116 pages) is fixed. How I verified it:
- `GET /api/meeting/4292` on 8096 returns `summary.source = "event_meeting"`, a `headline_title` and 0 decisions.
- In Playwright at 1280x800 and 390x844, `/meetings/4292` has one `[data-testid="meeting-summary"]`, no `ai_headline` block, and the video above the summary (desktop: video top 502px, summary top 986px).
- The only "AI summary" text left on the page is Open Publica's attribution line (see Nit 1).

### 🟡 Should fix (Important, non-blocking)

1. **The issue's Contract still names the wrong path and leaves out the new route.**
   - **What's wrong:**
     - #3090's Contract says `GET /api/meetings/{event_meeting_id}` and, for part 2, `GET /api/meetings/{event_meeting_id}/turns`.
     - The real router prefix is `/meeting` (singular), and this PR extends `/api/meeting/{id}`.
     - The PR also adds `GET /api/meeting/by-video/{video_id}`, which the Contract doesn't mention.
     - `AGENTS.md` asks for a dated line on the issue when a name changes.
   - **How I verified it:**
     - `gh issue view 3090`: the issue body has no dated note about the path, and the issue has no comments.
     - `api/routes/meetings.py` uses `APIRouter(prefix="/meeting")`.
   - **Fix:** add a dated line to #3090, without rewriting the original text. It should say:
     - the path is `/api/meeting/{id}`;
     - part 2's turns route will be `/api/meeting/{id}/turns`;
     - `GET /api/meeting/by-video/{video_id}` returns `{video_id, event_meeting_id}` or 404.

     That keeps part 2 from building on the wrong path.

### 🔵 Nits / suggestions (Minor)

1. **The Open Publica attribution credits a summary that isn't on the page.**
   - **What's wrong:** on pages where our own summary wins (for example `/meetings/4292`), the "Also from Open Publica" panel hides its summary (`showSummary={false}`). Its footer, which comes from the API's `data.attribution`, still reads "AI summary and transcript by Open Publica (openpublica.com)".
   - **How I verified it:** in Playwright on 4292, that line is the only "AI summary" text on the page.
   - **Fix:** this is a copy mismatch, not invented data. When `showSummary` is false and the page's summary isn't Open Publica's, the panel could say "Transcript by Open Publica".
2. **The redirect test never shows the meeting page rendering.**
   - **What's wrong:** `MeetingByVideo.test.tsx`, "draws no recording page while it is redirecting", uses `renderToStaticMarkup`. It asserts only that the player is absent, never that the `/meetings/3765?t=12` route renders.
   - **How I verified it:** I read the test. The path helper is unit-tested, and the redirect worked live: `/meetings/video/lyDaKVSvZD8?t=60` → `/meetings/3765?t=60`, and the player shows "Starting at".
   - **Fix:** a client-side render (`@testing-library/react` + `MemoryRouter`) that asserts the target route would close the gap.
3. **The provenance footer may read as describing Open Publica's summary.**
   - **What's wrong:** where the Summary section shows Open Publica's text (4312), the `AnalysisProvenance` footer ("AI-assisted summary · details") describes our own Gemini run, not that summary.
   - **How I verified it:** the footer was there before this PR, and the earlier review noted it.
   - **Fix:** relabel the footer when the decisions page work comes up, or leave it to part 2.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ⚠️ | Branch `feat/3090-meeting-page-summary`. `Refs #3090` is right for part 1. The issue has Problem, Done when, Contract and Read first. The Contract path needs a dated correction (Should fix 1). Follow-up #3113 is logged |
| Conventional Commits | ✅ | Every authored commit is `<type>(<scope>): …` and carries the `Co-Authored-By: Claude Opus 5.5` trailer |
| No fabricated data | ✅ | See scans. The empty state is "No summary yet" |
| New Python in `packages/` | n/a | No `scripts/` changes |
| dbt for transformations | ✅ | Plain selects only, with no SQL logic or JSONB extraction in Python |
| Naming | ✅ | No new tables |
| Keys | n/a | No models changed |
| Calendar years | n/a | `made_at` is a full timestamp, sent as an ISO string |
| Scope label matches filter | n/a | Not a filtered surface |
| Match evidence on filtered tiles | n/a | Open Publica's markdown goes through the existing `OpenPublicaSummary` renderer. No `dangerouslySetInnerHTML` added |
| Docs | ✅ | `web_docs/docs/development/meeting-headline-links.md` is updated in the same PR and matches the behaviour: one summary, the headline only without one, and the redirect |
| Telemetry and logging | ✅ | `meeting-by-video` OpenTelemetry span; loguru on failures |
| Tests | ✅ | The API fields, the lookup, the three sources plus the empty state, the headline fallback and the duplicate regression are all covered |
| Shared libraries | n/a | No `packages/` change |
| UX: simple first / prove every claim (`AGENTS.md`) | ✅ | One summary under the video. The ⓘ gives the source, model and date as plain bullets |

## Test Coverage

Everything below ran locally in the PR worktree on head 3f70af668.

- **pytest:** I ran `tests/test_api_meeting_summary.py`, `test_api_meeting_provenance.py`, `test_privacy_redaction_api.py` and `test_api_meeting_bill_links.py`, with `TEST_PG_DSN` unset (fake pool): 94 passed, 2 skipped.
- **ruff:** `ruff check api/routes/meetings.py tests/test_api_meeting_summary.py` gives 33 findings. Base `meetings.py` alone also gives 33, so the PR adds none.
- **TypeScript:** `npx tsc --noEmit` exits 0.
- **vitest** (`--reporter=json`) on `MeetingDetail`, `MeetingSummarySection`, `MeetingByVideo` and `HeadlineSummary`: 21 passed, 0 failed.
- **Live check:** API from this worktree on 8096, against the local warehouse; vite on 5196 with `VITE_API_PROXY`; my own headless Playwright at 1280x800 and 390x844. I stopped all three afterwards, by pid.

  | Page | What I saw |
  |---|---|
  | `/meetings/3765` | 1 Summary section, `event_meeting`, under the video and above the transcript. The ⓘ bullets: "AI summary of the meeting recording by gemini-2.5-flash-lite." / "Made May 27, 2026." / "A computer wrote it, so it may contain errors." / "The recording above is the record." |
  | `/meetings/4312` | 1 Summary section, `openpublica`. The ⓘ: "Open Publica's AI summary of the same recording, from openpublica.com.", with no model or date. The panel shows no second summary |
  | `/meetings/4292` | 1 Summary section, no headline card, video first |
  | `/meetings/video/lyDaKVSvZD8?t=60` | Lands on `/meetings/3765?t=60`, and the player shows "Starting at" |
  | `/meetings/video/noSuchVideo1` | Stays on the recording page with "No summary yet" |

  The API answers:
  - `GET /api/meeting/by-video/lyDaKVSvZD8` returns `{"video_id":"lyDaKVSvZD8","event_meeting_id":3765}`.
  - An unknown id returns 404, and so does `bad id`.
  - `transcript_kind` is `"captions"` on all three meeting pages.
- **Screenshots:** six files in `pull_requests/assets/pr-3114/` (Git LFS):
  - `/meetings/3765`, plain and with the ⓘ open, each at 1280x800 and 390x844;
  - the redirect, at both sizes.

  They are linked in the PR body. The fix commit adds no screenshot of 4292; my run above covers it.
- **Not covered by a test:** a meeting with a headline and no summary exists only in vitest. No local meeting has that shape.
- **dbt:** not run, because no models changed and dbt was off limits for this task.

## Verdict

**approve-with-nits.** Nothing blocks the merge. CI is green on 3f70af668, there is no conflict, and the scans are clean. The live page shows exactly one summary under the video, with a truthful ⓘ, and the redirect keeps `?t=`. Before part 2 starts, add a dated line to #3090 correcting the API path to `/api/meeting/…` and naming `/api/meeting/by-video/{video_id}` (Should fix 1). The nits can wait.
