---
title: Meeting headlines open our meeting page
description: Where a meeting headline or title links (#3069) - always one of our own meeting pages, video on top and summary below, never an external site - the one helper that decides, the summary the meeting page shows under the video, and the speaker-turn transcript under it (#3090).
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
| 1 | `claude_pass2` | Claude's checked Pass 2 reading of the whole meeting (`public.meeting_reading.summary_text`, newest read for the recording; #3076, #3080) | `model`, `read_at` |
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

Each lookup for a summary source is best effort: a missing table never fails the page, it only drops that source.

## The speaker-turn transcript (#3090 part 2)

The response also carries `transcript_kind`. It is `"speaker_turns"` when Claude Pass 2 read the meeting and at least
one turn of `public.meeting_reading_turn` has served text for the recording, else `"captions"` (YouTube's caption cues,
as before).

With `"speaker_turns"`, the page reads `GET /api/meeting/{event_meeting_id}/turns`, which returns, in time order,
`[{turn_id, start_seconds, end_seconds, speaker_label, speaker_role, speaker_display, text}]` (`[]` when the meeting
wasn't read; 404 for an unknown meeting). `MeetingPlayer` then draws `SpeakerTurnTranscript`
(`web_app/src/components/SpeakerTurnTranscript.tsx`) under the summary, in place of the caption cues:

- Consecutive turns by the same speaker (`speaker_label`) read as one block, with its start time and who spoke:
  "Official · Sam Smith", "Public speaker · Jane D.", or the role alone ("Staff", "Speaker"). Click a block to jump the
  video there; the block under the playhead is highlighted. `?t=` still starts the video at the cited second.
- A turn whose text was held back (`text: null`) shows as "[held back for privacy]"; a run of them folds into one marker.
- The heading's ⓘ says it is an AI transcript split by speaker, how names are shown, and what is held back or left out.
- If the turns come back empty, the caption cues show instead.

What a turn may show is decided in dbt (`meeting_reading_turn`, see
[Meeting reading tables](./meeting-reading-tables.md#the-speaker-turn-transcript-3090)). The API adds its usual
privacy redaction over `text` for the meeting's place. At a school board meeting, a speaker who isn't an official or
staff is shown by role only and their words are held back (a resident there may be a student).

## The video page

`/meetings/video/:videoId` (`web_app/src/pages/MeetingByVideo.tsx`) first asks
`GET /api/meeting/by-video/{video_id}` (`{video_id, event_meeting_id}`, or 404). When an `event_meeting` holds the
recording, it redirects to `/meetings/:id`, keeping the query (`?t=` still jumps the video), so a headline lands on the
one page with the video, the summary and the transcript. A few recordings sit on two `event_meeting` rows; the one with
a summary wins, then the lower id.

Otherwise the page stays: the embedded recording at the top, starting at `?t=`, with its timed transcript. Below it sits
the Open Publica summary when Open Publica holds the recording (`GET /openpublica/meetings/by-video/:videoId`);
otherwise the recording's light AI headline (#1846) when `public.meeting_headline` holds one; otherwise "No summary
yet". Nothing is invented.

**The light AI summary on the video page (#2602).** With no meeting page, `GET /api/meeting/by-video/{video_id}` answers
200 with `event_meeting_id: null` and the recording's `headline_title`, `headline_summary`, `headline_decisions` and
`headline_source` when `meeting_headline` holds a headline (still 404 when it holds none). The text goes through the same
privacy redaction as every served headline, with the place `recent_transcribed_meeting` gives the recording (so a school board gets its stricter rules). The page titles itself with the headline and shows the summary in a Summary
section, labelled "AI summary" with its tooltip, and up to three decision chips; it is the same text the What's New and
Recent meetings cards show for that meeting, so a click never loses the summary the reader just saw.

## Other surfaces (#3075)

The data center page (`DataCenters.tsx`: "Watch at", "Watch the meeting", the article's recording and possible
recordings) and the Jev readings ("Hear it", `JevQuestionReading.tsx`) also open our meeting page, through
`web_app/src/components/MeetingLink.tsx` and `internalMeetingUrl` / `meetingPageHref`. A URL that is not a meeting
keeps its own off-site link.

## Secondary links

A separate "Watch on YouTube ↗" or "Source ↗" link may leave the site. A headline may not.
