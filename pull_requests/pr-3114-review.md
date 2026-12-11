---
pr: 3114
branch: feat/3090-meeting-page-summary
title: "feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090, part 1)"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (agent /pr-review; code read, local API + vite + headless Playwright against the local warehouse)
head_sha: 092dee48f71bbd68749131c2c6469b96ce1d15d8
verdict: request-changes
---

# PR Review: feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090, part 1)

## Summary

Part 1 of #3090 (`Refs #3090`). `GET /api/meeting/{id}` gains `summary {text, source, model, made_at}` and
`transcript_kind: "captions"`. A new `GET /api/meeting/by-video/{video_id}` returns the meeting page for a recording.
`/meetings/:id` shows a "Summary" section with an ⓘ directly under the video. `/meetings/video/:videoId` redirects
to `/meetings/:id` and keeps `?t=`. Against the local warehouse it works as described: 3765 shows our 572-character
summary with an ⓘ naming gemini-2.5-flash-lite and May 27, 2026. 4312 shows Open Publica's summary once. The redirect
lands on `/meetings/3765?t=60`, and an unknown recording stays on the video page with "No summary yet".

One acceptance check fails: **exactly one summary shows**. On 116 meeting pages the older "AI summary" headline card
(#1846) still renders **above** the video, and the new Summary section renders below it. So the page has two AI
summaries and the video isn't on top. The fix is small, but the PR and its doc page both say "exactly one summary
shows", so this is request-changes.

## Scope of Change

- Files changed: 10 code, test and doc files (+609 / -14). Not counted: the bot's review file and six Git LFS
  screenshot pointers.
- Areas touched: api, web_app, web_docs, tests (plus `pull_requests/` assets)
- Commits (no merges):
  - 4cd39e857 feat(web): meeting page shows the summary under the video, and a recording link opens it (#3090)
  - b128ca2bd docs(pr): screenshots for #3114 meeting summary and recording redirect (#3090)
  - 049031c57 docs(pr-3114): auto-write rubric review [skip review] (CI bot)
- Range reviewed: `b6ca5ce82..092dee48f`

## CI Status

| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | ✅ success |
| Documentation Build (Docusaurus) | ✅ success |
| Backend Tests (Python) | ✅ success |
| API Types (OpenAPI -> TypeScript) | ✅ success |
| PR conventions (linked issue) | ✅ success |
| CodeQL | ✅ success |
| Docker Build Test | skipped (no Docker files changed; not required) |

GitHub reports the PR as MERGEABLE (no conflict).

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No keys, tokens or credentialed URLs in the diff. The screenshots show only public meeting pages.
- **Fabricated data in a served path:** clean.
  - The summary text, model and date all come from columns: `event_meeting.meeting_summary`, `source_ai_model`,
    `extracted_at`, and `meeting_openpublica.summary`.
  - With no summary the API returns `null` and the page says "No summary yet".
  - The ⓘ leaves out any model or date the source didn't record. Verified live: the Open Publica ⓘ has no "by" and
    no "Made".
  - The `CLAUDE` fixture in `MeetingSummarySection.test.tsx` stays in the test.
- **Personal data:** clean. `summary.text` passes through `redact_response`: `text` is in `TEXT_FIELDS`, and the
  walker recurses into the nested `MeetingSummary` model with the parent's place context. The lookup returns only
  ids. Nothing new is logged beyond the video id.
- **Destructive or bulky data changes:** clean. Nothing is deleted and no warehouse tables change. The six
  screenshots are in Git LFS.

## Strengths

- The source order lives in one API function (`pick_summary`). The extra Open Publica query runs only when our own
  summary is empty, and it can't fail the page. A test covers each case.
- `/by-video` checks the id against a regex before it queries. When two `event_meeting` rows share a recording, it
  picks the same one every time (the row with a summary, then the lower id), and a SQL test pins that order.
- The redirect degrades safely. On a 404 or a failed lookup the video page stays. While the lookup is loading, only a
  skeleton draws, so the video page doesn't flash before the redirect.
- `OpenPublicaPanel showSummary={false}` keeps Open Publica's links, transcript and attribution but drops its
  duplicate summary. Verified live on 4312: one Open Publica summary.
- The follow-up #3113 (`api/app.py` doesn't mount the meetings router) is logged as `bug` + `action-item` rather than
  left in PR text. Verified: `api/app.py` has no `meetings` router import.

## Findings

### 🔴 Blocking (Critical)

1. **Two AI summaries on 116 meeting pages, one of them above the video.** `web_app/src/pages/MeetingDetail.tsx:250-256`
   - **What's wrong:**
     - The pre-existing headline card (`pickHeadline(data.decisions.length > 0, data)` → `HeadlineSummary`, labelled
       "AI summary") still renders whenever a meeting has a `meeting_headline` and no decisions.
     - The new Summary section now also renders under the video.
     - That breaks the issue's "video on top, then the summary", and the PR's and the doc's claim that "exactly one
       summary shows" (`web_docs/docs/development/meeting-headline-links.md`, new section).
   - **How it was verified:**
     - Local warehouse: 389 `event_meeting` rows have both a summary (ours or Open Publica's) and a headline with a
       title and summary. 116 of them have no `event_decision` rows, for example 4292, 4297, 4299, 4304 and 4306.
     - `GET /api/meeting/4292` on this branch returns `summary.source = "event_meeting"` and `headline_title`
       "Tuscaloosa City Council Meeting on Demolitions and Contracts", with 0 decisions.
     - Playwright at 1280x800 and 390x844: `/meetings/4292` draws the "AI summary" card above "Watch the meeting" and
       the new Summary section below the video.
   - **Fix:**
     - When `data.summary` is present, don't render the headline card (`pickHeadline(...) && !data.summary`).
     - Or, if the headline's decision chips are wanted, keep them in their own card without the headline title and
       summary text.
     - Add a vitest that a meeting with both a `summary` and `headline_*` fields renders one summary.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **The redirect test never shows the meeting page rendering.**
   - `web_app/src/pages/MeetingByVideo.test.tsx`, "draws no recording page while it is redirecting", checks only
     that the player is absent. It never asserts that `data-testid="meeting-page"` renders.
   - `meetingRedirectPath` (with `?t=`) is unit-tested, and the redirect worked live, so this is coverage depth, not a
     bug.
   - A test with a client-side render (`@testing-library/react` + `MemoryRouter`) that asserts the `/meetings/3765?t=12`
     location would close the gap.
2. **The provenance footer may read as describing the Open Publica summary.**
   - On meetings where the Summary section shows Open Publica's text (for example 4312), the footer at the bottom
     still says "AI-assisted summary · details". That footer is `AnalysisProvenance`, our own Gemini run.
   - A reader could take it as describing the summary above.
   - This was there before the PR. A one-line label change on the meeting page ("How the decisions were found") or an
     ⓘ note would clear it up. It could also wait for part 2.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | Branch `feat/3090-meeting-page-summary`. `Refs #3090` is right for part 1. #3090 has Problem, Done when, Contract and Read first. Follow-up #3113 logged |
| Conventional Commits | ✅ | Both authored commits follow `<type>(<scope>): …` and carry the co-author trailer |
| No fabricated data | ✅ | See scans. Empty state is "No summary yet" |
| New Python in `packages/` | n/a | No `scripts/` changes |
| dbt for transformations | ✅ | Plain selects only. No SQL logic or JSONB extraction moved into Python |
| Naming | ✅ | No new tables. The response keeps `state` and `state_code` |
| Keys | n/a | No models changed |
| Calendar years | n/a | `made_at` is a full timestamp serialized as an ISO string |
| Scope label matches filter | n/a | Not a filtered surface |
| Match evidence on filtered tiles | n/a | The Open Publica markdown goes through the existing `OpenPublicaSummary` renderer. No `dangerouslySetInnerHTML` added |
| Docs | ✅ | `meeting-headline-links.md` updated in the same PR, but its "Exactly one summary shows" line is not yet true (Blocking 1) |
| Telemetry and logging | ✅ | `/by-video` runs in a `meeting-by-video` OpenTelemetry span. Failures log through loguru |
| Tests | ⚠️ | API fields, the lookup and the three sources plus the empty state are covered. Nothing covers the headline card duplicate (Blocking 1) |
| Shared libraries | n/a | No `packages/` change |
| UX: simple first / prove every claim (`AGENTS.md`) | ⚠️ | The ⓘ names the real source, model and date, in plain bullets. The duplicate summary goes against "one thing at a time" |

## Test Coverage

Run locally in the PR worktree:

- **pytest:** `tests/test_api_meeting_summary.py` plus the existing `tests/test_api_meeting*.py`: 51 passed,
  2 skipped. They use the fake pool, not the live DB as `TEST_PG_DSN`.
- **ruff:** `ruff check api/routes/meetings.py` gives 33 findings on both base and head (all pre-existing).
  The new test file is clean.
- **TypeScript:** `npx tsc --noEmit` exits 0.
- **vitest:** `MeetingSummarySection.test.tsx` and `MeetingByVideo.test.tsx` give 10 passed, 0 failed.
- **Live check:** API on 8096 from this worktree, against the local warehouse; vite on 5196 with `VITE_API_PROXY`;
  headless Playwright at 1280x800 and 390x844. Both servers were stopped afterwards.
  - `/meetings/3765` shows 1 Summary section, source `event_meeting`, under the video and above "Transcript 1,431
    cues". The ⓘ reads "AI summary of the meeting recording by gemini-2.5-flash-lite. / Made May 27, 2026. / A
    computer wrote it, so it may contain errors. / The recording above is the record."
  - `/meetings/4312` shows 1 Summary section, source `openpublica`. The ⓘ names Open Publica, with no model or date.
    There is no second Open Publica summary in the panel.
  - `/meetings/4292` shows the Summary section plus the "AI summary" headline card above the video (Blocking 1).
  - `/meetings/video/lyDaKVSvZD8?t=60` lands on `/meetings/3765?t=60`, and the player shows "Starting at the cited
    moment 1:00".
  - `/meetings/video/noSuchVideo1` stays, with "No summary yet".
  - `GET /api/meeting/by-video/lyDaKVSvZD8` returns `{"video_id":"lyDaKVSvZD8","event_meeting_id":3765}`. An unknown
    id and `bad id` both return 404.
- **Screenshots:** the six committed screenshots are present (Git LFS, 1280x800 and 390x844) and linked in the PR body.
- **dbt:** not run (no dbt changes; dbt was off limits for this task).

## Verdict

**request-changes.** Before merge, hide the headline card when `data.summary` is present, or reduce it to its
decision chips, so each meeting page shows exactly one summary under the video. Add a vitest for that case. The rest
is ready: CI is green, there's no conflict, the scans are clean and the live behaviour matches the issue.

## Fixes (2026-12-10)

**Blocking 1, two AI summaries on 116 meeting pages: fixed.**

- Verified first: `GET /api/meeting/4292` returns `summary.source = "event_meeting"`, a `headline_title` and 0
  decisions, and the head before this fix drew the "AI summary" headline card above "Watch the meeting".
- `web_app/src/pages/MeetingDetail.tsx`: the headline card (#1846) no longer draws above the video. The page passes
  `pickHeadline(...)` to the Summary section instead.
- `web_app/src/components/MeetingSummarySection.tsx`: the section takes an optional `headline`. A summary always wins
  and the headline is then not shown. With no summary and no analysed decisions, the headline (title, summary, up to
  three decision chips) fills the Summary section under the video, with its own ⓘ ("AI headline written from part of
  the meeting transcript, so it may miss items."). With neither: "No summary yet".
- Tests:
  - New `web_app/src/pages/MeetingDetail.test.tsx` renders the page from a 4292-shaped response. Summary + headline
    shows one Summary section, no headline text, video first. Headline only shows the headline inside the one section,
    under the video. With decisions the headline stays off. Two of the three tests fail on the old page code.
  - `MeetingSummarySection.test.tsx` adds the summary + headline and headline-only cases.
  - vitest (`MeetingDetail`, `MeetingSummarySection`, `HeadlineSummary`, `MeetingByVideo`): 21 passed, 0 failed.
    `npx tsc --noEmit` exits 0. eslint: 0 errors (the file's react-refresh warnings, one more for the new constant).
- Live check: API on 8095 from this worktree against the local warehouse, vite on 5195, Playwright at 1280x800 and
  390x844. `/meetings/4292` shows 1 Summary section (`event_meeting`), 0 headline cards, the headline title nowhere,
  and the video above the summary (phone: video top 500px, summary top 691px). The only "AI summary" text left is
  the Open Publica attribution line. No local meeting has a headline without a summary, so that case is covered by
  the vitest only. Both servers were stopped afterwards.
- Doc: `web_docs/docs/development/meeting-headline-links.md` now says where the headline goes and that a summary
  hides it.
