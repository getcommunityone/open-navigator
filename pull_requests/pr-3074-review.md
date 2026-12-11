---
pr: 3074
branch: fix/3069-meeting-headline-internal
title: "fix(web): a meeting headline opens our meeting page, video on top and summary below"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: coordinator (independent agent review, no subagent; findings traced in code, live local API and a headless run)
verdict: approve-with-nits
---

# PR Review: fix(web): a meeting headline opens our meeting page, video on top and summary below

## Summary
The PR adds one helper (`web_app/src/lib/meetingHref.ts`) and a new route, `/meetings/video/:videoId`
(`MeetingByVideo.tsx`). It moves twelve surfaces from off-site recording links to in-app links and embeds a YouTube
recording at the top of the Open Publica meeting page. tsc is clean, 1,730 vitest tests pass and CI is green. YouTube
rows work as intended, but two Done-when lines are not met for the data the API actually serves:
- Open Publica rows reach the client as `openpublica.com/meetings/<id>` or `archive.org/...mp4` URLs, which the helper
  can't map. Those rows lose their meeting link, or keep an off-site headline (OutcomesChain).
- An analyzed YouTube meeting reached by its video URL opens a page that says "No summary yet", even though
  `/meetings/:id` holds its summary and decisions.

Verdict: request-changes.

## Scope of Change
- Files changed: 18 code/doc files (+240 / -57), plus 4 LFS screenshots and the bot's review file
- Areas touched: web_app, web_docs
- Commits:
  - bf6f0a944 fix(web): a meeting headline opens our meeting page, video on top and summary below (#3069)
  - e9511ac32 docs(pr-3074): auto-write rubric review [skip review] (CI bot; replaced by this file)
- Range reviewed: `4998551d0..e9511ac32`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python) | pass |
| API Types (OpenAPI -> TypeScript) | pass |
| PR conventions (linked issue) | pass |
| CodeQL / Analyze | pass |
| Docker Build Test | skipped (no Docker changes) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data in a served path:** no invented numbers. One false statement, though: `MeetingByVideo` shows "No
  summary yet" for meetings whose analysis we hold (🔴 2 below).
- **Personal data:** clean. No new data is served; speaker names stay as the API gives them ("First L.").
- **Privacy and data ethics:** clean.
- **Destructive or bulky data changes:** clean. The four PNGs are small and in LFS.

## Strengths
- One shared helper with focused unit tests, which is what the issue's Contract asks for.
- `?t=` is carried end to end. `/meetings/video/MCFrozzS4e0?t=1337` and `/meetings/openpublica/<id>?t=30` both start
  the player at the quoted second.
- Explicit secondary links ("Open the recording ↗", "Watch the meeting ↗", "Open the bill ↗") stay external, as the
  issue allows.
- The `/meetings/openpublica/:id` page embeds a YouTube recording at the top. Checked on Syracuse `6a6bded1…`:
  iframe at y=236 on desktop and y=234 on phone.
- The home numbers card keeps all six KPI rows on desktop and phone (AGENTS.md #2630). Checked headless.

## Findings
### 🔴 Blocking (Critical)
1. **Open Publica meetings lose their link, or keep an off-site headline. Done-when 1 and 4 are not met.**
   `web_app/src/lib/meetingHref.ts:441-450` maps an Open Publica meeting only from a `videoId` of the form
   `openpublica:<id>`. The changed surfaces pass a served URL, and for Open Publica rows the API serves either
   `https://www.openpublica.com/meetings/<id>` or an `archive.org/download/openpublica-…mp4`.
   `internalMeetingUrl()` returns `undefined` for both (checked with tsx on real rows).
   - What the reader sees, from the local API on 2026-12-10:
     - **KpiDrill VoteRow:** `/api/data-centers/vote-decisions` returns 192 of 194 rows on archive.org or
       openpublica.com. All of them lose their only meeting link, where before they had "Watch the meeting".
     - **DisagreementRow:** 2 of 24 rows lose their link.
     - **TimelineChart:** 8 national milestones on archive.org lose their link (`TimelineChart.tsx:316`).
     - **OutcomesChain:** meeting titles still open the archive.org MP4 off-site through the `<a target=_blank>`
       fallback (`OutcomesChain.tsx:255-260`). An example is "Loudoun County Zoning Ordinance Committee Meeting –
       December 4, 2026".
     - LocalActionsTracker and BodyDetail use the same pattern.
   - The doc page's line "A URL that is none of these (a bill, a ballot page) is not a meeting" is wrong for these
     rows.
   - **Fix:**
     - In `meetingPageHref`, map `openpublica.com/meetings/<id>` to `/meetings/openpublica/<id>`, with a test.
       `/api/openpublica/meetings/6b0d948c3cc017ace2379359` returns 200.
     - For archive.org rows, have the API return the in-app path or `openpublica_meeting_id` (related to #2943),
       or name that as a follow-up issue.
     - Until then, keep an explicit external secondary link rather than silently dropping it.
     - Add a test that pins an Open Publica row on OutcomesChain or KpiDrill.
2. **An analyzed meeting reached by its video URL says "No summary yet".** For any YouTube URL,
   `meetingPageHref` / `internalMeetingUrl` route to `/meetings/video/:id`, even when an `event_meeting` exists for that
   video. `MeetingByVideo` looks up only Open Publica, then shows "No summary yet".
   - Verified: the KpiDrill speaker row for Brandon, SD (`MCFrozzS4e0`) opens a page titled "Meeting recording" that
     says "No summary yet". The same recording is `event_meeting` 79880, and `/meetings/79880` shows its headline and
     2 decisions. Across the data-center comments, timeline and companies feeds, 39 of 342 distinct YouTube videos
     have an analyzed meeting (read-only query on `public.event_meeting`).
   - The page states something untrue and hides the summary, votes and sides, which is what #3069 sets out to keep in
     front of the reader.
   - **Fix:** `MeetingByVideo` resolves video id → `event_meeting_id` and redirects (`replace`) to `/meetings/:id?t=`.
     That needs a small API such as `GET /api/meeting/by-video/{video_id}` → `{event_meeting_id}`, whose path and
     fields the issue's Contract asks the PR to name. The alternative is for the feeds to send `meeting_url` or
     `event_meeting_id`. Add a test for the redirect and for the "No summary yet" state.

### 🟡 Should fix (Important, non-blocking)
3. **The meeting page still puts the summary above the video (Done-when 2).** `MeetingDetail.tsx:245-257` was not
   changed. For an analyzed meeting with an AI headline and no decisions, the summary card renders before "Watch the
   meeting". On Georgetown `/meetings/77502`, the summary is at y=366 and the player at y=717 on desktop (364 and 797 on
   phone). **Fix:** move the recording block above the headline card.
4. **Most Open Publica meetings get no video on top.** `OpenPublicaMeeting.tsx:73-77` embeds only YouTube ids.
   55,343 of 65,231 `public.meeting_openpublica` rows have an archive.org MP4 `video_url` and no YouTube id, so San Jose
   `69a787b7…` shows no player (headless: no iframe). **Fix:** play the MP4 inline (react-player or `<video>`) or name a
   follow-up issue.
5. **The screenshots aren't on GitHub.** The four PNGs are LFS pointers whose objects were never uploaded.
   `media.githubusercontent.com/…/pr-3069/meeting-desktop.png` returns 404 while a main asset returns 200, and
   `git lfs push --dry-run` lists all four. The PR body links don't show images. **Fix:**
   `git lfs push origin fix/3069-meeting-headline-internal`. Add a screenshot of `/meetings/:id` and of an Open Publica
   meeting page too: the PR shows only `/meetings/video`.

### 🔵 Nits / suggestions (Minor)
6. `meetingHref.ts:457-458`: `parseInt` reads `t=22m17s` as 22 (checked). Use `parseTimestamp()` from `lib/timestamp`.
   The API emits `1337s` today, so this isn't hit yet.
7. `CountyMeetingPager.tsx:111`: `analysisUrl` now points non-internal rows at `/meetings/video/…`, but QuoteCard labels
   it "Open the meeting analysis →" (`QuoteCard.tsx:385`) on a page with no analysis. QuoteCard also uses a plain
   `<a href>` for an in-app path, which reloads the whole page (pre-existing).
8. `meetingHref.ts:444-447`: the Open Publica route drops `startSeconds`, though `OpenPublicaMeeting` now reads `?t=`.
9. `OpenPublicaMeeting.tsx:79`: the `data.video_id && !isYt` branch sends a non-YouTube id to `youtubeAt()`. That's a
   dead or broken link, so drop it.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/3069-…`; `Closes #3069`; the issue has all four parts; follow-up #3075 filed |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Partly | No invented numbers, but "No summary yet" is false for analyzed meetings (🔴 2) |
| New Python in `packages/` | n/a | |
| dbt for transformations | n/a | |
| Naming | n/a | |
| Keys | n/a | |
| Calendar years | n/a | |
| Scope label matches filter | Yes | Drill and scope labels unchanged |
| Match evidence on filtered tiles | Yes | Unchanged; no `dangerouslySetInnerHTML` added |
| Jev / AI wording | Yes | No new Jev claims about whether the public spoke; TimelineChart's AI (Jev) caveat kept |
| Home numbers card (#2630) | Yes | All six KPI rows present, desktop and phone |
| Docs | Partly | `web_docs/docs/development/meeting-headline-links.md` added with frontmatter; its "not a meeting" line is wrong for Open Publica URLs (🔴 1) |
| Telemetry and logging | n/a | No new API |
| Tests | Partly | Helper unit tests only. Nothing covers Open Publica URLs, the MeetingByVideo empty state or redirect, or OutcomesChain / TimelineChart links |
| Shared libraries | n/a | |

## Test Coverage
- Run locally in `/home/developer/projects/on-3069`:
  - `npx tsc --noEmit`: clean.
  - `npx vitest run src/lib/meetingHref.test.ts src/components/stance src/utils src/components/TopicMeetingList`:
    1,730 passed, 0 failed.
- Headless check: my own Vite on port 5193 against the local API, at 1280x800 and 390x844, on:
  - `/meetings/video/MCFrozzS4e0?t=1337`
  - `/meetings/79880`
  - `/meetings/77502`
  - `/meetings/openpublica/{6b0d948c…, 6a6bded1…?t=30, 69a787b7…}`
  - `/`

  I stopped the server afterwards.
- The helper was also run against real API URLs (YouTube, openpublica.com, archive.org) to confirm 🔴 1 and 🔵 6.
- What isn't tested: any served Open Publica URL shape, `MeetingByVideo` (the empty state and the analyzed-video
  case), and the link targets on OutcomesChain, TimelineChart and LocalActionsTracker.

## Verdict
**request-changes.** Before merge:
1. Open Publica meeting rows must open `/meetings/openpublica/:id`, or at least keep a link, instead of losing it or
   leaving the site from the headline (🔴 1).
2. `/meetings/video/:id` must send an analyzed recording to `/meetings/:id` rather than saying "No summary yet" (🔴 2).

Fix 🟡 3 to 🟡 5 in this PR if they're small (the video above the summary on `/meetings/:id`, and pushing the LFS
screenshots); otherwise give each its own `action-item` issue.

## Re-review (2026-12-10)

PR #3074 was squash-merged before this fix landed, so the fix ships as a follow-up branch
`fix/3069-meeting-link-followup` (Refs #3069), cherry-picked on current `main`. Each blocking finding, re-checked:

1. **Open Publica rows lose their link or keep an off-site headline: fixed.**
   - `meetingHref.ts` now maps `openpublica.com/meetings/<id>` to `/meetings/openpublica/<id>`, and an
     `archive.org/download/openpublica-...` recording to `/meetings/recording?u=<url>` (new `MeetingRecording.tsx`).
     That page calls `GET /api/meeting/by-video/recording?url=<url>`, which matches `meeting_openpublica.video_url`, and
     redirects (replace) to `/meetings/openpublica/:id`. When nothing matches it says so and keeps the archive.org file as a
     labelled outside link.
   - Checked on the live local API: the first 25 `vote-decisions?side=for` rows are 2 openpublica.com and 23 archive.org
     URLs, and all 25 now map in-app. The Fresno archive.org file resolved to Open Publica meeting
     `6b121a1d1eec69c035613063`, and headless Chromium (desktop 1280x800 and phone 390x844) landed on
     `/meetings/openpublica/6b121a1d...` titled "Fresno Planning Commission Meeting - December 3, 2026".
   - OutcomesChain, KpiDrill, TimelineChart, LocalActionsTracker and BodyDetail all go through `internalMeetingUrl`, so
     they follow. Tests: `meetingHref.test.ts` pins the openpublica.com page, the archive.org resolver path, a
     non-Open-Publica archive.org file left alone, and `resolvedMeetingPath`.
2. **An analyzed meeting reached by its video URL says "No summary yet": fixed.**
   - New `GET /api/meeting/by-video/{video_id}` returns `{event_meeting_id, openpublica_meeting_id}` (both null when we
     hold neither). `MeetingByVideo` redirects to `/meetings/:id?t=` when an analyzed meeting exists, and shows "No summary
     yet" only when nothing resolves.
   - Brandon SD `MCFrozzS4e0?t=30` now lands on `/meetings/79880?t=30` titled "Brandon Planning & Zoning Commission",
     with no "No summary yet", on desktop and phone (screenshots under `pull_requests/assets/pr-3069/`).
   - Tests: `tests/test_api_meeting_by_video.py` (4, DB mocked) and `MeetingByVideo.test.tsx` (3: "No summary yet" only
     when unresolved, none while redirecting, outside link kept for an unresolved recording).
   - Checks: `tsc --noEmit` clean; vitest `src/lib`, `src/components/stance`, `src/pages` 639 passed, 0 failed.

Nits that remain (non-blocking, items 3 and 4 above): the analyzed meeting page still shows the summary card above
"Watch the meeting", and Open Publica archive.org MP4 meetings have no inline player. Item 5 is addressed: the LFS objects
for the `pr-3069` screenshots were uploaded with `git lfs push`. The `/api/meeting/*` routes are not in the exported OpenAPI
schema (`api.app` does not mount the router, `api.main` does), so `api.types.ts` is unchanged.

Verdict: approve-with-nits.
