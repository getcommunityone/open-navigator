---
title: Meeting headlines open our meeting page
description: Where a meeting headline or title links (#3069) - always one of our own meeting pages, video on top and summary below, never an external site - and the one helper that decides.
---

# Meeting headlines open our meeting page (#3069)

A meeting's headline or title never sends the reader off our site (owner, 2026-12-10): video on top, summary below.

## Where a headline goes

One helper, `web_app/src/lib/meetingHref.ts` (`meetingPageHref`, `internalMeetingUrl`), decides:

| The meeting is | Route |
| --- | --- |
| Analyzed (has an `event_meeting` id) | `/meetings/:id` |
| An Open Publica meeting (`openpublica:<id>`) | `/meetings/openpublica/:meetingId` |
| An Open Publica page URL (`openpublica.com/meetings/<id>`) | `/meetings/openpublica/:meetingId` |
| An Open Publica recording served only as its `archive.org/download/openpublica-…` file | `/meetings/recording?u=<url>`, which resolves to `/meetings/openpublica/:meetingId` |
| Any other recording with a YouTube id | `/meetings/video/:videoId` |

A quoted second rides along as `?t=`. A URL that is none of these (a bill, a ballot page) is not a meeting and keeps its own link.

## The video page

`/meetings/video/:videoId` (`web_app/src/pages/MeetingByVideo.tsx`) shows the embedded recording at the top, starting at `?t=`, with its timed transcript. When we analyzed that recording, the page first redirects (replace) to `/meetings/:id?t=`, so the headline, votes and sides show. The lookup is `GET /api/meeting/by-video/{video_id}` -> `{event_meeting_id, openpublica_meeting_id}` (both null when we hold neither); with `?url=` it matches an Open Publica recording on its `video_url`. Only when nothing resolves does the page show the Open Publica summary (`GET /openpublica/meetings/by-video/:videoId`) or "No summary yet". Nothing is invented.

`/meetings/recording?u=` (`MeetingRecording.tsx`) uses the same lookup. When no meeting is found it says so and keeps the archive.org file as a plainly labelled outside link.

## Secondary links

A separate "Watch on YouTube ↗" or "Source ↗" link may leave the site. A headline may not.
