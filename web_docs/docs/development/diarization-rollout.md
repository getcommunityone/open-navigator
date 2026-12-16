---
title: Diarization rollout for YouTube and Open Publica meetings
description: How every meeting gets a speaker-labelled transcript in one shape, whether its video is on YouTube, on archive.org, or missing; what each route costs; how much a month the budget covers; and the order we go in (#3118).
---

# Diarization rollout for YouTube and Open Publica meetings

Issue: [#3118](https://github.com/getcommunityone/open-navigator/issues/3118). Owner, 2026-12-10: "We need diarization
of the videos." YouTube meetings use the standard process; for the others, use the most cost-effective route, noting
the larger Claude credit, but ideally stay consistent. Parent plan:
[accurate topic maps](./topic-sentiment-diarization-plan.md) (§4c Pass 1 and Pass 2, §6 rollout, D10 budget, D12 order).

## The decision

**One transcript shape, three ways in.** Diarization means the speaker-labelled transcript of Pass 1: who spoke
(a label joined across slices), their role (official, staff, public, unknown), their name if it was heard, the time,
and the words. Everything after it (Claude's Pass 2 read, sides, votes, the review page, the maps) reads that one
shape, so the route a meeting came by never changes what is built on it. Each transcript records its
`diarization_route`.

| Route | For | How | Consistent with YouTube? |
| --- | --- | --- | --- |
| `youtube_url` (standard) | Our YouTube meetings, and Open Publica meetings that mirror a YouTube video | Gemini 3.1 Flash-Lite reads the public YouTube URL at `fps` 0.05 in 30-minute slices (#3042) | It is the standard |
| `archive_audio` | Open Publica meetings whose video is only on archive.org | Download archive.org's MP3 copy, upload it to the Gemini Files API, same prompt and slices, delete both after (#3119) | Yes: same model, same prompt, audio only (the YouTube route's frames are 1 every 20 s and add little) |
| `openpublica_text` | Open Publica meetings with no video | Build the transcript from Open Publica's own timed segments and speaker labels, no model (#3120) | No: speakers come from the source's text, so its gate scores are reported apart and the map caption says so |

**Why not Claude for diarization, given the larger Claude credit?** Claude reads text, not audio, so it can't hear who
is speaking. The Claude credit goes where Claude is strongest and already planned: Pass 2 on every meeting (sides with
checked quotes, votes, summary), with Sonnet for meetings that fail the checks. **Why not Open Publica's text for
everything?** It would cost nothing, but only part of its transcripts carry speaker labels (`bronze_openpublica_transcript.speaker_names`
is filled for 7,637 of 64,608; the earlier count of labelled raw segments was 17,013), and their labels come from a
different system, so the same meeting could read differently by route. Gemini audio keeps one method wherever there
is a recording; the text route is the fallback only where there is none.

**Why not WhisperX on Colab?** The owner hopes never to need it (D4: Colab has been unstable). It stays the last resort.

## What there is to do

Local warehouse, 2026-12-10, meetings dated in the last 12 months:

| Group | Meetings | Hours | Route |
| --- | --- | --- | --- |
| YouTube meetings with a jurisdiction | 31,719 | 12,683 known; 19,118 videos have no length, so about 31,700 in all at the known mean | `youtube_url` |
| Open Publica, archive.org mirrors of YouTube videos | 4,521 (77 already in our archive) | 7,479 | `youtube_url` |
| Open Publica, archive.org only (CivicClerk, Cablecast, Swagit, Legistar, towns' own hosts) | about 29,000 | about 48,700 | `archive_audio` |
| Open Publica, no video | 9,101 | 17,840 | `openpublica_text` |
| **Alabama**, YouTube | 3,516 | 1,389 known; 1,278 have no length, so about 2,200 | `youtube_url` |
| **Alabama**, Open Publica mirrors / archive.org only | 222 / 196 | 159 / 297 | `youtube_url` / `archive_audio` |

The archive.org MP3 copy is small: 73 MB for a 1 h 41 min Madison AL meeting, against 1.49 GB for the MP4.

## Cost per hour of meeting

Prices from `packages/llm/src/llm/usage/prices.yaml` (read 2026-12-10); runs measured on 60 meetings (plan §4c).

| Part | Interactive | Batch |
| --- | --- | --- |
| Pass 1, `youtube_url` (measured: about 102k input tokens an hour, priced at the audio rate, plus about 16k output) | about $0.076 | about $0.038 (batch with a YouTube URL is unverified, #3121) |
| Pass 1, `archive_audio` (documented 32 audio tokens a second = 115k an hour, plus about 16k output; first run measures it) | about $0.082 | about $0.041 |
| Pass 1, `openpublica_text` | $0 | $0 |
| Pass 2, Claude Haiku 5.5 with Sonnet re-runs (measured) | about $0.024 | about half |

## How much a month

Under the D10 limits, Gemini ($100) is the bottleneck: about **1,250 hours a month interactive, or about 2,500 in
batch**. Claude ($45 Haiku + $25 Sonnet) covers Pass 2 for more than that. Everything from the last 12 months (about
88,000 hours with a recording) would take years at this budget, so the order below matters, and the maps' default
window is the last three months (D11).

**Claude credit:** the plan records this cycle's Claude grant as used up ($40.11 of $40, resetting about Dec 29;
reported, not re-checked here). Until it resets, Pass 1 (Gemini) can run and its transcripts are stored; Pass 2 waits
and is paid once when the credit returns.

## Order

Each step waits for the one before it to pass its gates (plan §5: G4 turns and drift, G5 role, G7 sides with quotes,
G13 summaries), scored on labels the owner confirms on the review page
([#3106](https://github.com/getcommunityone/open-navigator/issues/3106)).

1. **Alabama, last 12 months, every route** (about 2,650 hours): YouTube, the Open Publica mirrors, and the 196
   archive.org-only meetings. About one month in batch, two interactive. The owner's review of the first Alabama reads
   gates step 2.
2. **Town meetings everywhere** (D12 top priority), as #3100 finds their recordings.
3. **Councils and county commissions**, state by state, last three months first, meetings the free topic pre-filter
   ties to a Tier 1 topic first.
4. **Planning commissions and zoning boards**, the same way.
5. **Committees, other boards and special districts.** School boards later (D12).

Within a step, the batch runner (#3121) fills each month up to the remaining Gemini limit and stops.

### Building the month's queue (#3121)

`python -m llm.gemini.audio_queue --candidates candidates.json --out queue.jsonl --submit-file meetings.json` builds
the queue. Building it costs nothing and sends nothing.

- **Order:** Alabama, then town meetings, councils and county commissions, planning and zoning, other boards, and
  school boards last.
  - Within a step, the newest meeting goes first.
  - A candidate's `body_kind` sets its step. If it has none, the step is read from the body's name.
- **Limit:** each meeting is priced at its worst case at the batch rate, the same rule `submit`'s cap uses. The queue
  holds what is left of this month's Gemini budget: the smaller of the `gemini-3.1-flash-lite` monthly limit left and
  the monthly total left, both read from the usage logs (`llm.usage.budget`, #3031). `--remaining-usd` can only lower
  it.
- **Stop:** the queue stops at the first meeting that doesn't fit. It never skips ahead to a cheaper, lower-priority
  meeting.
- **Output:**
  - `queue.jsonl` has one `{source, video_id, meeting_id, diarization_route, priority, worst_usd, …}` per meeting.
  - `meetings.json` holds the `youtube_url` meetings for `python -m llm.gemini.audio_extract submit --meetings
    meetings.json --cap-usd <x>`.
  - The archive.org and Open Publica routes wait for #3119 and #3120.
- **Still to come:**
  - the candidate list from the warehouse (`body_kind` from the jurisdiction and body tables);
  - the first batch, after the 2-meeting check on whether batch accepts YouTube URLs (#3098, owner's yes).

## Safeguards

- Every run has a cap, and the monthly per-model guard (#3031) holds the total. Probe a Gemini key before a run; some
  were out of credit on 12-04.
- archive.org: one download at a time, identifying as `open-navigator`, backing off on 429 or 503. Never more than one
  MP3 on disk, and check free space on C: before a batch (the WSL disk lives there).
- Bronze keeps full names and words; served layers show residents as "First L." (D8).
- Minors, students and individual cases are flagged and never served (plan §4c).

## Follow-up issues

- [#3119](https://github.com/getcommunityone/open-navigator/issues/3119): `archive_audio` route. The download, slicing,
  upload and clean-up came with #3217 and #3552 (`--media-url`). One item is read with
  `python -m llm.gemini.audio_extract transcribe --archive-item <identifier> ...` (the item's file list comes from
  `archive.org/metadata/<identifier>`), and every Pass 1 result now records its `diarization_route` (`youtube_url`,
  `archive_audio`, or null for a recording the table above doesn't name). Still open: the first paid run, which
  measures audio tokens per second, and the Pass 0 comparison against the Open Publica transcript.
- [#3120](https://github.com/getcommunityone/open-navigator/issues/3120): Open Publica YouTube mirrors through the
  standard route, and the `openpublica_text` route for meetings with no video.
  - *2026-12-16, first slice:* the dbt model `openpublica_youtube_mirror` (one row per Open Publica `meeting_id`
    whose archive.org video copies a YouTube video; PK `meeting_id`, FK to `meeting_openpublica`) gives each mirror
    its YouTube `video_id`. The id is the loader's parse of `source_url` when there is one (`match_basis =
    'source_url'`), else the archive.org file name when it is an 11-character id holding an upper-case letter, `-` or
    `_` (`'archive_file_name'`), so a plain name such as `council2024.mp4` never matches. `in_our_archive` marks the
    77 already read as our own meetings. Still open: the batch reading this table to send mirrors down the
    `youtube_url` route, with the archive.org audio fallback for a private or deleted video, and the
    `openpublica_text` route's separate gate scores and map caption. The speaker-labelled turn files themselves
    already come from `llm.openpublica.turns` (#3410).
- [#3121](https://github.com/getcommunityone/open-navigator/issues/3121): Gemini batch submit and collect, filling each
  month under the limit.
- [#3100](https://github.com/getcommunityone/open-navigator/issues/3100): find town meeting recordings.
