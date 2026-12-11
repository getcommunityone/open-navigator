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
| Any other recording with a YouTube id | `/meetings/video/:videoId` (new) |

A quoted second rides along as `?t=`. A URL that is none of these (a bill, a ballot page) is not a meeting and keeps its own link.

## The video page

`/meetings/video/:videoId` (`web_app/src/pages/MeetingByVideo.tsx`) shows the embedded recording at the top, starting at `?t=`, with its timed transcript. Below it sits the Open Publica summary when Open Publica holds the recording (`GET /openpublica/meetings/by-video/:videoId`), otherwise "No summary yet". Nothing is invented.

## Secondary links

A separate "Watch on YouTube ↗" or "Source ↗" link may leave the site. A headline may not.
