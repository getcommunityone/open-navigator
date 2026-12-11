---
title: Meeting headlines open our meeting page
description: Where a meeting headline or title links (#3069) - always one of our own meeting pages, video on top and summary below, never an external site - the one helper that decides, and the summary the meeting page shows under the video (#3090).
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

## The meeting page: video, summary, transcript (#3090)

`/meetings/:id` (`web_app/src/pages/MeetingDetail.tsx`) reads `GET /api/meeting/{event_meeting_id}`. Under the video,
above the transcript, it shows one **Summary** section (`web_app/src/components/MeetingSummarySection.tsx`).

The API picks the summary and returns it as `summary {text, source, model, made_at}`, or `null` when no source has one:

| Order | `source` | Where it comes from | `model`, `made_at` |
| --- | --- | --- | --- |
| 1 | `claude_pass2` | Claude's checked reading of the whole meeting (#3076, #3080). Reserved: filled in #3090 part 2. | the run's model and time |
| 2 | `event_meeting` | `public.event_meeting.meeting_summary`, the AI summary of the recording | `source_ai_model`, `extracted_at` |
| 3 | `openpublica` | Open Publica's AI summary of the same recording (`public.meeting_openpublica.summary`) | `null`: Open Publica doesn't say |

The summary text goes through the same privacy redaction as the rest of the response ("First L." for private
residents). The section's ⓘ (`HowCalculated`) says in plain bullets where the summary came from, by which model and
when, leaving out any fact the source didn't record. With no summary the section says "No summary yet". Nothing is
invented.

Exactly one summary shows: the "Also from Open Publica" panel below keeps its links, transcript and attribution, but
not its summary (`OpenPublicaPanel showSummary={false}`); Open Publica's summary appears in the Summary section only
when we hold none of our own. The older AI headline card (#1846, `headline_title`, `headline_summary`,
`headline_decisions`) no longer draws above the video. When a meeting has no summary and no analysed decisions, its
headline fills the Summary section instead (title, summary and up to three decision chips), with an ⓘ saying an AI wrote
it from part of the transcript. When a summary exists the headline is not shown (on the local warehouse on 2026-12-10,
116 meetings have both, for example `/meetings/4292`; #3114 review).

The response also carries `transcript_kind`: `"captions"` today (YouTube's caption cues under the summary).
`"speaker_turns"` comes with the speaker-turn transcript in #3090 part 2.

## The video page

`/meetings/video/:videoId` (`web_app/src/pages/MeetingByVideo.tsx`) first asks
`GET /api/meeting/by-video/{video_id}` (`{video_id, event_meeting_id}`, or 404). When an `event_meeting` holds the
recording, it redirects to `/meetings/:id`, keeping the query (`?t=` still jumps the video), so a headline lands on the
one page with the video, the summary and the transcript. A few recordings sit on two `event_meeting` rows; the one with
a summary wins, then the lower id.

Otherwise the page stays: the embedded recording at the top, starting at `?t=`, with its timed transcript. Below it sits
the Open Publica summary when Open Publica holds the recording (`GET /openpublica/meetings/by-video/:videoId`),
otherwise "No summary yet". Nothing is invented.

## Other surfaces (#3075)

The data center page (`DataCenters.tsx`: "Watch at", "Watch the meeting", the article's recording and possible
recordings) and the Jev readings ("Hear it", `JevQuestionReading.tsx`) also open our meeting page, through
`web_app/src/components/MeetingLink.tsx` and `internalMeetingUrl` / `meetingPageHref`. A URL that is not a meeting
keeps its own off-site link.

## Secondary links

A separate "Watch on YouTube ↗" or "Source ↗" link may leave the site. A headline may not.
