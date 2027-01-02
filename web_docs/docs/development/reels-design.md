---
title: Reels
description: Short clips of public meetings, one decision at a time, with Save, Follow the town, or skip.
---

# Reels

Issues [#5431](https://github.com/getcommunityone/open-navigator/issues/5431) (the page, asked for by the owner on
26 December 2026) and [#5432](https://github.com/getcommunityone/open-navigator/issues/5432) (the clips it plays).

## What a reel is

- One decision a public body made, played from the recording at the moment it was discussed.
- The start and end come from the meeting's AI read, which marks where each decision is discussed
  (`stg_decision_media_anchor`). A clip is cut at 15 to 60 seconds, and the page [plays on](#playing-on) to where the
  discussion ends when the list says where.
- No recorded window, no decision clip. Nothing is estimated.
- YouTube's own player plays it with `start` and `end`, and is asked to open with its own captions on. No video is
  downloaded or re-hosted, and nothing covers the player.

Before #5432 the page built each clip from a topic mention plus a whole transcript, and almost none qualified: 0 of the 96
newest topic meetings on 28 December 2026.

## Topic clips

Issues [#5698](https://github.com/getcommunityone/open-navigator/issues/5698) and
[#5702](https://github.com/getcommunityone/open-navigator/issues/5702). Few meetings have an AI read, so decision clips
come from few places. A topic clip needs only the recording's captions: it is the minute of a meeting in which one of our
topics is said most, covering timed meetings since January 2025 (`topic_minute_since` = `2025-01-01`) from YouTube,
Open Publica MP4 recordings on archive.org, and video files on a city's own meeting portal
([#5988](https://github.com/getcommunityone/open-navigator/issues/5988)).

- **It isn't a decision.** The card shows the topic, the place, the date and how often the topic is said. It has no outcome, no
  vote and no summary, because we have read none.
- **Said five times or more, or four times in at least three different phrases (or Jev-screened, #5743).** The first mention is usually the agenda being
  read out: two blind judges found 59 of 120 clips that started there to be about their topic. So a clip is the busiest
  minute. With 4 or more mentions, whatever the phrases, the stricter judge found 103 of 120 about their topic (85.8%), under
  our mark of 9 in 10 from both judges. The misses were mostly one phrase said four times: a name ("solid waste coalition"), or
  a list being read. With the rule as it is now, checked on 30 December 2026 on 160 clips from meetings nobody had looked at,
  one judge found 158 about their topic (98.8%) and the stricter one 154 (96.2%). For minutes with 2 to 4 mentions below that
  bar, `python -m llm.typesafe.screen_reel_minutes` ([#5743](https://github.com/getcommunityone/open-navigator/issues/5743))
  screens candidates into `bronze.bronze_reel_minute_jev` (`stg_jev__reel_minute`); `reel_minute_jev_cutoff` stays off
  (`1.01`) until a blind 200-minute check confirms >= 90% precision from both judges. Jev never overrides any safety rule.
  - The words of a minute (`minute_text`) are now kept from 2 mentions, not 4. Rows made before that, with 2 or 3 mentions, have
    none, and a minute with no words can't be a clip. So before a cutoff can add a clip said 2 or 3 times, run
    `int_topic_busiest_minute` with `--vars '{backfill_screen_minute_text: true}'`, and repeat until it adds no rows. It reads
    up to 3,000 recordings a run, and 59,503 recordings needed it on 2026-12-31: about 20 runs.
  - What a clip may never show is never sent to Jev: school recordings, student events, home addresses and the rest of the
    rules below. The paid run needs the owner's yes. `--dry-run` is free and sends nothing.
- **Held-back topics:** Parks funding, Animal shelters, Gas stations, Swimming pools, Entertainment, Viral, and Children, youth and
  childcare. Their phrases often mean something else, or the topic is about minors. The list is `reel_held_topic_ids` in
  `dbt_project/macros/reel_topic_rules.sql`.
- **Left out for safety,** on top of the rules under [What is left out](#what-is-left-out): a recording whose body or
  government we don't know, and a minute in which a speaker gives a home address or tells their own or a relative's story of illness, addiction, arrest or lost housing,
  or uses strong language, or in which an age under 18 is said. The rules read the captions with every run of spaces as one,
  because some captions hold two (#5952). The recording can't be redacted, so the whole clip goes. Automated topic and decision clips keep these youth/minor exclusions; audited curated viral clips (`kind = 'viral'`) of young speakers at general public meetings (city or county councils, never school-board meetings) that are already published on an official channel are allowed without naming the speaker in headlines or text (`AGENTS.md`, "Minors and students").
- **One meeting, one clip of a moment.** A second upload of a meeting we have makes no clips (`int_meeting_copy__youtube`), nor does
  a recording from the same place, within three days, whose minute on the topic has the same phrases said as often. When we hold
  a meeting from both YouTube and Open Publica (`meeting_openpublica.in_our_archive`, `meeting_source_map`, or same-place
  deduplication), only the YouTube recording makes clips.
- **Open Publica video files (`player: 'file'`).** Open Publica meetings with a playable archive.org video URL (`.mp4`, `.m4v`,
  `.webm`, `.mov`) play directly in `FileReelPlayer.tsx` (`<video>` seeking to `start_seconds` and pausing at `end_seconds`),
  without downloading or re-hosting video, and their headline links to `/meetings/openpublica/:id`. Audio-only Open Publica
  recordings are left out.
- **Video files on a city's own meeting portal (`player: 'file'`, #5988).** A recording keyed `<platform>:<meeting_uid>` makes clips
  when its `video_url` is a direct video file (`is_direct_video_file`). Today that is CivicClerk. Granicus, Swagit and Vimeo give a
  player page, so they make none. The government, body and file come from `stg_bronze_platform_meeting`, every safety rule is the
  same, the video plays from the city's own address, and the headline opens `/meetings/platform/:id`. YouTube's copy of the
  meeting wins over the portal's, and the portal's wins over Open Publica's. Stockbridge, GA was the first.
- **The date** is the meeting page's, or `meeting_openpublica.meeting_date` for Open Publica. Without a page it is the date in
  the recording's title, or else the day it was put up.
- **Two topics in the same minute** share one clip. Where a decision clip already plays the moment, the topic goes on that clip.

`topic-nightly` reads the new recordings (since `2025-01-01`, `topic_minute_since`, [#5702](https://github.com/getcommunityone/open-navigator/issues/5702), in batches of up to 3,000 newest recordings at a time) and rebuilds the clips each morning.

## Where the clips come from

| Layer | Name | What it holds |
|---|---|---|
| dbt model | `int_recording_last_caption` | One row per recording a clip can come from that has timed captions, with the second its last caption starts |
| dbt mart | `decision_clip` | One row per decision with a playable window. Primary key `event_decision_id`; foreign keys to `event_meeting` and `jurisdictions` |
| dbt mart | `decision_clip_topic` | The topics of a clip, one row per clip and topic. Foreign keys to `decision_clip` and `civicsearch_topic` |
| dbt model | `int_topic_busiest_minute` | One row per recording and topic: the minute the topic is said most, and how often. Reads new recordings only |
| dbt model | `stg_jev__reel_minute` | Jev's `about_topic_p` probability on 2-to-4-mention topic minutes (`bronze.bronze_reel_minute_jev`, #5743) |
| dbt model | `int_reel_topic_clip` | The topic minutes that passed every rule, and the clip each topic goes on |
| dbt mart | `reel` | One row per clip Reels can play, `kind` `decision` or `topic`, with `player` (`youtube` or `file`) and `media_url`. Primary key `reel_id`; foreign keys to `event_meeting` and `jurisdictions` |
| dbt mart | `reel_topic` | The topics of every clip, one row per clip and topic. Foreign keys to `reel` and `civicsearch_topic` |
| API | `GET /api/reels` | The list the page reads |
| API | `GET /api/reels/{reel_id}` | One clip, as the list has it: what an address with `?reel=` names. A clip we don't serve is a 404 |

`decision_clip` keeps the decision's own words (`headline`, `outcome`) and its counted vote (`vote_yes`, `vote_no`, empty when
the record gives no count). A clip's own minute runs from `clip_start_seconds` to `clip_end_seconds`.
`discussion_end_seconds` is how far the page may play on, to hear the discussion out (owner, 31 December 2026, #5949): the end
of the recorded window, but never into a moment held out because it may show a young person (automated decision clips keep this guardrail; audited curated viral clips from non-school general public meetings follow `AGENTS.md`, "Minors and students"), and never past the recording's next
clip. It is empty for a window over two hours, which is a misread, and for topic clips. `meeting_clip_number` counts a
meeting's clips in order, so the feed can show one clip from each meeting before a second from any.

The decision clips are rebuilt by hand, in this order: `int_recording_last_caption`, `decision_clip`, `decision_clip_topic`. Until
`decision_clip` is rebuilt with `clip_start_seconds`, the API starts a clip at `window_start_seconds`, the same second.

### `GET /api/reels`

| Parameter | Meaning |
|---|---|
| `kinds` | Which clips: `decision` (the default), `topic`, `viral` and `side`, or several with commas. Anything else is a 422 |
| `pair` | A `pair_id`: the two sides of one decision ([#6095](#both-sides-of-a-decision)) |
| `limit` | 1 to 60, 12 by default |
| `offset` | Clips to skip |
| `topic` | A topic's slug or id. An unknown topic is a 404 |
| `place` | A government's `jurisdiction_id`, the same id a place follow uses. Repeat it for the clips of any of several places (50 at most). A place with no clips returns an empty list |
| `theme` | A theme as `GET /api/reels/overview` lists it ("Zoning and Land Use"). It is the decision's own theme from the AI read, not a followed topic |
| `state` | Two capital letters, such as `AL` |
| `meeting` | An `event_meeting_id`: that meeting's clips |
| `q` | Words to find, 2 to 80 characters: [the search](#search-reels) |

Each item has `reel_id`, `kind`, `topics` (each a `slug` and `name`), `topic_mentions`, `matched_phrases`, `event_decision_id`, `event_meeting_id`, `video_id`, `player` (`youtube` or `file`), `media_url` (the video file of a `file` clip, on archive.org or the city's own portal; null for YouTube), `platform_meeting_id` (the meeting page of a portal's recording, else null), `start_seconds`, `end_seconds`, `discussion_end_seconds`, `headline`, `outcome`,
`vote_yes`, `vote_no`, `theme`, `summary`, `jurisdiction_id`, `jurisdiction_name`, `state_code`, `state`, `body_name` and
`meeting_date`. A topic clip has no `event_decision_id`, `outcome`, vote, `theme` or `summary`, and its `event_meeting_id` is null
when the recording has no meeting page. `theme` is the decision's own theme, or null. `summary` is the AI's sentence on what was decided, the same
words `/decisions/:id` shows, after the name and address filter; it is null when the sentence has unsafe words, and the clip
stays ([#5590](https://github.com/getcommunityone/open-navigator/issues/5590)). The answer also gives `total` and repeats
every filter, so a label on the page can match it. With `q`, an item also has `matched_text`: the headline or the decision's
sentence with `<mark>` around the words, or null when only the place, the body or the state has them.

`/reels?reel=<id>` opens on that clip, whatever list follows it ([#5998](https://github.com/getcommunityone/open-navigator/issues/5998)).
When the list's first page doesn't have it, the page asks `GET /api/reels/{reel_id}`, and no other clip plays until the answer
is in. A clip we no longer serve, or one that didn't load, is said in one line over the first clip of the list. With a choice
in the address (`?theme=`, `?place=` and so on) the list keeps to that choice.

With no filter, every decision comes before the topic clips (#5761), so Reels opens on something a town decided. Within each, the
order is each meeting's first clip, newest meeting first, then each meeting's second clip. With one, it
is newest meeting first. A meeting's clips come in the order they happened.

## Vertical exports for social posts

Issue [#5954](https://github.com/getcommunityone/open-navigator/issues/5954). `ingestion.meetings.reel_export` turns one meeting recording into a short MP4 (1080x1920, 30 fps, 30 seconds at most) for
Reels and Shorts. The opening card lasts three seconds at most and the closing card four. It is the one exception to "no video is downloaded": the owner approved it on 31 December 2026. The Reels page itself
still plays every clip from its source.

Each meeting has a plan in `packages/ingestion/src/ingestion/meetings/reel_plans/<video_id>.yaml`. A person writes it and
checks every line against the agenda, the minutes and the recording. The tool writes no copy and adds no AI voice.

```bash
python -m ingestion.meetings.reel_export check  <video_id>                    # check the plan and print the cut
python -m ingestion.meetings.reel_export render <video_id> --music bed.mp3    # download once, then write the MP4
```

- **Three cards:** a headline, a clip with the chamber's own audio and a receipt, then the vote and the next meeting. The
  next meeting goes in `closing.next_meeting` with its date, and is left off a video made after that date.
- **The neutral line.** The closing card always shows "For information and research only…" (`NEUTRAL_LINE`), because the
  video stands alone once it is posted. A plan can't turn it off, and a test checks that it matches the site's.
- **Everything under [What is left out](#what-is-left-out) also applies to exports.** A plan is refused when the place or
  meeting is a school's, or when a caption, a speaker label or our own copy matches the page's own rules for a child or
  young person, an age under 18, unsafe words, a home address, or a speaker's own health, housing or arrest story. The
  tool reads only the plan, not the sound or the picture. **The person writing the plan must watch and listen to the whole clip**
  before it is posted, since a posted video can't be called back. A resident who spoke is
  labelled by role or as "First L.", never by full name.
- **A recap or a preview, never both.** A preview that states an outcome or a tally is refused where the tool can tell;
  the person who reads the copy checks the rest.
- **Neutral wording.** Loaded words, asks to support, oppose or vote a way, and guesses about what viewers were doing are
  refused on the cards, in the place and meeting names, and in the speaker labels. The list is a backstop: it can't catch every
  loaded phrase, so a person still reads the copy.
- **Clear of the app's buttons.** No text goes in the bottom 20% or the right 15%. `check` refuses copy that doesn't fit,
  and so does `render`, before anything is downloaded.
- **The download** goes through the YouTube VPN guard and takes its turn with our other YouTube jobs. A 403, a 429 or a bot
  check stops it with no retry, and a refusal on the home line rests that line for 12 hours, as for our other YouTube tools.
- **Sound:** the chamber audio is set to -14 LUFS. Music stays well below it: about -28 LUFS on the text
  cards and -40 under the clip, with a two-second fade at the end. Use music you
  have the rights to, or `--no-music`.
- **Files** go to `data/cache/meeting_reels/<video_id>/`, which git ignores.

## Two-sided reels for our own channel

Issue [#6044](https://github.com/getcommunityone/open-navigator/issues/6044). The owner approved this format on 1 January 2027
and asked for our top 50 reels to use it, showing the people and organizations for and against. It is the same tool: a plan that
says `style: sides`, in `reel_plans/sides/<name>.yaml`, runs `ingestion.meetings.reel_sides`.

```bash
python -m ingestion.meetings.reel_export check  tuscaloosa-short-term-rentals
python -m ingestion.meetings.reel_export render tuscaloosa-short-term-rentals --music guitar.mp3
```

- **What it shows, in order:** a question over the first clip; two or more clips, each marked for, against or the vote, with
  captions and the real meeting sound; a For/Against slide for the place, ending in the decision; a For/Against slide for the
  country; then the closing question, communityone.com and the neutral line. It is 60 seconds at most.
- **When it was decided is on every clip** (owner, 1 January 2027, [#6051](https://github.com/getcommunityone/open-navigator/issues/6051)).
  The date of the sound is beside the speaker, because people often speak on a different day from the vote.
- **So is how it ended** (owner, 1 January 2027, [#6072](https://github.com/getcommunityone/open-navigator/issues/6072)). A large
  line over each clip gives the outcome and its date, such as "REJECTED BY VOTERS · MAY 12, 2026", or "NO VOTE FOUND". The place's
  slide ends in a panel where the outcome is the largest type. The plan's `decision` gives `date` (or `null`), `outcome` (a few
  words, with the count when we have it), `result` (the sentence) and `source`, the public record.
- **The word being said is lit** (owner, 1 January 2027, #6072), as in the site's Reels: up to four large words on a line, the one
  being said in yellow. Each caption has `at`, the second of every word, which `reel_words` writes from the recording, on this
  machine and for free: `python -m ingestion.meetings.reel_words tuscaloosa-short-term-rentals`, after `reel_export fetch`. It
  changes only the times, never the words, and names a caption it heard differently, so a person can listen again.
- **The second voice is from the other side** (owner, 1 January 2027, #6051). The first two clips must be one for and one
  against, and a plan with one side is refused. When a town's recordings hold only one side, look in its other meetings, and give
  that clip its own `day`. Roseville's second voice is from a month before the first.
- **Both sides or neither.** A slide with only one side is refused. When we haven't read both sides of a question, it isn't made
  into one of these.
- **Each side can have a Reel of its own** (owner, 1 January 2027, [#6089](https://github.com/getcommunityone/open-navigator/issues/6089)).
  A plan's `full` section gives one whole statement for and one against, up to 2 minutes each, and the two are refused apart.
  `render <plan> --side against` makes that side's Reel. It ends on a "Now the other side" card with the other person's words and
  the outcome, so the two and the summary are watched one after another. Start after the speaker has given a name and address, and
  leave nothing else out of the middle.
- **Every quote has its proof.** The plan gives the recording and the second for each quote. `check` looks the words up in our
  saved transcript and refuses a quote that isn't there within a minute of its second. When we hold no transcript it says so,
  and a person checks it. Only "um" and "uh" are ignored.
- **Naming people and organizations.** An organization is named only when the recording shows the speaker speaking for it
  ("on behalf of", a job there, its board). A mention isn't enough, and neither is the name our transcript reader guessed: it
  listed people's names and companies that were only being discussed. A resident is "Resident" or a role such as "Neighbor". A
  homeowners association isn't named in a case about one house, because its name can point to people's homes.
- **Numbers** on the country slide come from `GET /api/topics/{topic_id}/question-readings`, the same source as the topic page.
  The plan's `sources` say which question and on what day.
- **Both sides talk about the same item** ([#6048](https://github.com/getcommunityone/open-navigator/issues/6048)). Our reading
  can put a "for" and an "against" from two different cases under one question. A Tuscaloosa planning meeting had a speaker for
  one building site and a commissioner against another, so it wasn't made into a reel.
- **The date comes from the meeting record** (`public.meeting_openpublica`, the agenda or the date on screen), never from a date
  said in the room. Tuscaloosa's camera meeting was November 17, 2026; the first date said in it was a 2025 notice on a house.
- **The result is how it ended, not how one vote went** (#6051). Check the vote in its recording, then look through the body's
  later meetings, and the election office when it went to voters. On 1 January 2027 three of eight plans had stopped too early:
  Windsor's council passed the Broad Street money 5 to 4 and voters rejected it five weeks later; Mandan's hearing was followed by
  a public vote; and Minneapolis went on from a 6 to 6 tie to adopt rules in December.
- **The label says what the person said.** Someone who is "not against data centers" is labelled that way, not "For".
- **Only the seconds used are fetched,** one request at a time, as `open-navigator`. archive.org cuts its own files. YouTube goes
  through the VPN guard and the shared lock. A 401, a 403, a 429 or a bot check stops it.
  A clip that arrives short is refused: one did on 1 January 2027, and its Reel ran on with a still picture and no sound.
- **Every check in the section before this one still applies,** and so do the clear margins for the app's buttons. **The person
  writing the plan must still watch and listen to every clip,** including for name tags and addresses, which the tool can't see.

### Music, and YouTube's AI question

The guitar (`music-guitar.mp3`) was made by the owner with Google Gemini. Google's
[terms](https://policies.google.com/terms) say it "won't claim ownership" of original content its services generate. We found
nothing in its [prohibited use policy](https://policies.google.com/terms/generative-ai/use-policy) against this use, but it says
not to pass generated content off as made only by a person. Read on 1 January 2027; Google changes that policy on 5 January 2027.

YouTube's [disclosure page](https://support.google.com/youtube/answer/14328491) lists "AI generated music" among the things to
disclose, and doesn't say whether quiet background music counts. So when a reel with this music is uploaded, set **AI use** to
**Yes**, and put this in the description: "The meeting video and sound are real. The guitar music was made with Google Gemini."
YouTube may then show an AI label on the player. Uploading waits for the owner's yes.

The fonts in `reel_fonts/` are Playfair Display and Source Sans 3, both under the SIL Open Font License (`reel_fonts/OFL.txt`).

## What is left out

- **School meetings.** A school board, a school district, a body or meeting type that says school, and any recording
  marked as showing students at an event. A student may be on video.
- **Decisions about young people.** A decision whose headline, outcome or statement has a word for a child or young
  person (student, youth, children, a high school, a day care, scouts and the like), and any other decision at the same
  second of that video. A council may be recognising a student, and we can't tell from the words, so the clip is left
  out. "School" alone and "minor" stay: a school zone or a minor subdivision is not a child.
- **Recordings that aren't a meeting of a public body.**
- **A start we can't trust** ([#5591](https://github.com/getcommunityone/open-navigator/issues/5591), 29 December 2026). The AI
  read put some decisions at a time after the talking in the recording stops.
  - With timed captions, a clip that starts after the last caption is left out: 47 clips.
  - Without them, a clip that starts more than 12 hours in is left out: 36 more.
  - `assert_decision_clip_is_safe_to_play_5432` checks both rules.
- **A repeat of the same moment.** Two decisions that share a video and a start second make one clip.
- **Unsafe words.** A clip whose headline, outcome, body or place name matches `api/content_safety.py` is left out of the
  list and of `total`.
- **Private names.** Headlines and outcomes pass through the serve-time name filter (`api/privacy_redaction.py`).
  [#5471](https://github.com/getcommunityone/open-navigator/issues/5471) covers a gap in that filter: a full name after
  "Presentation by" isn't shortened yet.
- **Removed or private YouTube videos** ([#5785](https://github.com/getcommunityone/open-navigator/issues/5785)). YouTube
  answers with a small grey picture (120×90) in place of the still of a video that is gone. `/reels` looks at the stills of the
  clip on the card and the two after it, playing or not, and takes out a gone clip without saying "skipped". Home's strip drops
  the clip and fills its place from its pool. A picture that can't be fetched says nothing about the video, so the clip stays: a
  reader whose connection drops still sees every clip.
  `python -m scrapers.youtube.check_reel_thumbnails` keeps each video's newest answer in `bronze.bronze_youtube_video_check`,
  and `reel.sql` leaves out the gone ones (`stg_youtube__video_gone`) without deleting any recording or transcript. It asks for
  one picture a second and stops at a 403 or 429, and the next run goes on from there. A video that comes back returns.
- **Videos YouTube won't play on other sites** ([#6010](https://github.com/getcommunityone/open-navigator/issues/6010)). Some
  governments turn off YouTube's embedding, and YouTube then shows "Video unavailable" in our player. Their stills look fine, so
  the check above doesn't see them. `python -m scrapers.youtube.check_reel_embeds` asks YouTube's Data API (50 videos a request;
  an answer is asked for again after 7 days) and keeps the answer in `bronze.bronze_youtube_embed_check`. On 2027-01-01 it asked
  about 7,663 videos: 171 can't be embedded and 5 are gone.
  - **archive.org's copy plays instead**, in our own player, when archive.org names the same YouTube video id and its file is as
    long as YouTube's video, within 2 seconds. 60 videos have one. The clip keeps its `video_id`, so its page, captions and map
    buttons stay. We link to the copy and never store it.
  - **A copy of another length is not used by itself.** When a city trims its YouTube video after the copy was made, the same
    second shows another moment: Worcester, MA's copy of 5 May 2026 is 273 seconds behind. Such a copy is matched by hand, by
    the words said, in `youtube_archive_copy_seed`, for the checked seconds only. `reel.media_offset_seconds` carries the
    difference; the player adds it, and the captions don't.
  - **Only the clip is loaded.** For any archive.org MP4, Open Publica's too, the player asks archive.org for the clip's own
    seconds (`?start=…&end=…`). A whole meeting's file opens with an index of up to 17 MB, which a slow archive.org server takes
    most of a minute to send; the cut's is under 0.2 MB. The whole recording opens only when the reader skips outside the clip,
    presses Keep watching, or the cut doesn't load.
  - **Without a copy the clip leaves Reels.** No recording or transcript is deleted, and a video that can be embedded again goes
    back to YouTube's player.
  - **A video blocked since the last check** makes YouTube's player report error 100, 101 or 150. The card then says "YouTube
    won't play this video here." with a link to it on YouTube, and Prev and Next work as always.

The video is the government's public recording, shown as the record shows it.

## The card

Reels shows one clip as one full card ([#5520](https://github.com/getcommunityone/open-navigator/issues/5520), after the
ChatGPT prototype; owner, 28 December 2026: "still far off from prototypes"). On a phone the card has the whole screen
above the bottom bar: this page's header, with the search box and the town button, is hidden below 768 px. On a wider
screen the header stays and the card is at most 465 px wide. From 1,024 px [the whole meeting](#the-whole-meeting) is beside
it, on a dark page.

From the top of the card:

1. **The top row:** the clip's topic, as a small tag that plays that topic's clips (plain words when they are already the
   list, and no tag for a clip without a topic), and **Timeline** on the right. From 1,024 px there is no Timeline button:
   the panel beside the card is the timeline.
2. **The picture:** YouTube's still of the recording fills the card, with a round **Play** button, the only one at rest.
   After Play, YouTube's own player takes its place at its own shape (16:9), and nothing covers it.
3. **The words:** place and date, the headline, which opens the decision, then the result with its vote, the body and
   "Summary". A value the record lacks is left out.
4. **Three map buttons:** **Map**, **Officials** and **Topics** open [the Topic map](#the-topic-map), as Timeline does.
5. **Prev**, **Details** and **Next**. While a clip plays on a phone, **Pause** (or **Play**) comes after Prev (#5590). Prev
   and Next go through the meeting's clips, then on to another meeting. Pause is a command to YouTube's own player, and the
   button follows what the player says it is doing.

While a clip plays, a row under the video has **Back 15 seconds** and **Forward 15 seconds**. Between them, or on its own
when nothing is playing, **Back to: [headline]** returns to the clip the reader was on before, up to 20 back in one list
([#5900](https://github.com/getcommunityone/open-navigator/issues/5900)).

**Save** and **Follow [town]** are the first buttons in **Details** ([#5787](https://github.com/getcommunityone/open-navigator/issues/5787),
from the ChatGPT prototype of 30 December 2026; they were on the card before, #5475). The line under them says that following
turns on the weekly email. Follow closes Details, so the page's answer is in sight. A right swipe still follows, and its
stamp says the same.

On a short screen the buttons keep their size and the words give way: a smaller headline on fewer lines, and no body. The
result and its vote always stay. While a clip plays, YouTube's player also gives way, down to 180 px high, so **Prev**,
**Pause**, **Details** and **Next** are not cut off.

The clip's number ("3 of 6,504") is for screen readers only. It is the clip's place in the list, out of `total` from `GET /api/reels`, which the Reels tile and **See all N clips** on
Home read too. A skipped clip keeps its number, so the count never jumps back. The reader's own tab joins several lists and
has no total, so it shows no number.

**Details** opens a sheet over the card, so the reader keeps their place: the headline, a line saying an AI wrote the
summary, the decision's sentence, the body with the outcome and vote, the clip's length and start, the words said in it,
the full meeting from that moment, the decision with its sources, more from the town, **Share**, **Not for me** (skip), and **From this meeting**:
the meeting's other moments, each a button that plays it. Escape, Close or a tap outside closes it.

**Captions that light up each word** ([#5749](https://github.com/getcommunityone/open-navigator/issues/5749), 30 December
2026). While a clip plays, the words being said are large under the video, up to four at a time, with the one being said in
yellow (`ClipCaptions.tsx`).
A line left out to protect a resident shows "Left out for privacy", small and grey, for as long as it is said (it was "…",
which read as a caption cut short), and an address already taken out reads "[address]"
([#5891](https://github.com/getcommunityone/open-navigator/issues/5891)). Words stay up through a pause of up to 3
seconds. A few planning words that YouTube's automatic captions keep getting wrong ("multif family", "reszone") are put
right ([#5837](https://github.com/getcommunityone/open-navigator/issues/5837)). Every other word is as YouTube heard it.

- They are under the player, never on it: YouTube doesn't allow anything over its player.
- Our transcripts time each caption (about 2 seconds, 6 words), not each word. A caption's words share its time by their
  length, so the lit word can be a little early or late.
- They follow the player's own clock, so they stop on pause and jump when the reader moves through the video.
- They leave out what "Said in this clip" leaves out: words that may name a resident, give an address or be about a child.
- While ours are up, YouTube's small captions are asked to go. The button beside the words turns ours off, brings
  YouTube's back, and is remembered in the reader's browser (`reel-captions-off`).
- A clip with no timed captions shows no box, and keeps YouTube's own.

**Said in this clip**, in Details, is the caption lines that start between the clip's start and end, marked "Machine-made
captions, may have mistakes" ([#5591](https://github.com/getcommunityone/open-navigator/issues/5591), 29 December 2026).

- It is there only when we hold timed captions with words in the clip that we can show: 279 of the 2,242 decision clips. While they
  load, their room is kept, so the links below don't move. If the load fails, it says so, with **Try again**.
- The lines come from `GET /api/meeting/{video_id}/transcript`, asked for when Details opens, with that route's name and address
  filter. Captions are cut and misheard, so that filter misses some. A line that may still name a resident, give an address
  or be about a child or someone's family is left out with the lines beside it, and "…" marks the gap (`GIVES_AWAY` and
  `saidInClip` in `components/reels/clipWords.ts`). 50 of 280 have a gap (31 December 2026; 98 before
  #5891, which stopped hiding lines that only look private: `HARMLESS` in the same file lists them).
- When a speaker is asked for a name and address, the captions that follow are left out too, also when they were asked in the
  half minute before the clip.
- The words are not laid over the video. YouTube's own captions are there, and nothing covers the player.

| Gesture | Button | Effect |
|---|---|---|
| Swipe left, right arrow key | Next | The next clip of the meeting; after its last, the next meeting |
| Swipe right, left arrow key | Prev | The clip before in the meeting; before its first, the meeting before |
| Swipe up, down arrow or Page Down key, one turn of the wheel | The button below the card (wide screens) | The next meeting |
| Swipe down, up arrow or Page Up key, one turn of the wheel | The button above the card (wide screens) | The meeting before |
| Tap on the picture, Space | Play | Plays the clip |
| M | Map | Opens the Topic map, and closes it |
| | Follow [town], in Details | Follows the clip's town (its weekly email turns on); signed out, asks to sign in. A clip with no town on record has no Follow. A town already followed reads "Following [town]" |
| | Save, in Details | Keeps the decision on this device, with no account: [Saved decisions](./saved-decisions.md) |
| | Not for me, in Details | Skips the clip for this visit |

Sideways is the meeting, up and down changes meeting (owner, 31 December 2026). A meeting's clips are the list's own and,
where the list allows, its other moments; Next goes through them in the order they happened. Before a meeting's first clip with
no meeting before it, Prev does nothing. Going back up or down to a meeting lands on
the clip the reader left there. Under a topic, a search, "Near you" or a reader's own list with followed topics, the list is a
filter, so sideways stays with that list's clips of the meeting, and the words over the card stay true.

**The card follows the finger** ([#5643](https://github.com/getcommunityone/open-navigator/issues/5643), 29 December 2026). The
clip it is going to rises behind it, and a stamp says what lifting the finger will do: "Next in this meeting", "Earlier in
this meeting", "Next clip", "Clip before", "Next meeting" or "Meeting before". At the first and last clip the card gives only a
little. A mouse drag does the same. A reader who asks for less motion gets the new clip at once.

**From 768 px wide, two round buttons beside the card** go up and down one meeting. One wheel or trackpad gesture over the card
is one meeting; Details, the meeting beside the card and the map scroll as usual. In a window too short for the page (a small
window, or a page made larger), the wheel, Page Up and Page Down scroll the page instead, and the arrow keys and the buttons
still change the clip.

### The cards on Home, and the picture of every clip

Home's row of clips uses the look of our [two-sided reels](#two-sided-reels-for-our-own-channel)
([#6055](https://github.com/getcommunityone/open-navigator/issues/6055); owner, 1 January 2027: "reuse the formatting on our
top 10 reels more"). On teal at the top: what it is about, then the place and date. At the bottom: the result or the viral
badge, then the headline in dark boxes. The reels' capitals aren't used: the site has no all-capitals text. A topic clip's
headline is its topic already, so the line at the top names the body ("City Council"). "Viral" is never that line: the badge
says it.

Where a clip's picture comes from (`web_app/src/components/reels/clipStill.ts`):

| Recording | Picture |
|---|---|
| YouTube | YouTube's still |
| archive.org | archive.org's picture of the recording |
| One side of a decision, from any file | Our own frame, cut to the speaker as the side's reel plan frames them (#6095) |
| A file on a city's own meeting portal | One frame we take about 3 seconds into the clip, served by `GET /api/reels/stills/{reel_id}.jpg` (a 404 when we hold none: the card stays plain teal) |

`python -m ingestion.meetings.reel_stills` takes the frames: one file at a time, 5 seconds apart, as `open-navigator`, and a
403, 429, login or bot check ends the run. It cuts off black bars and a second, smaller camera at the side. Each frame is a
row of `bronze.bronze_reel_still`; the dbt model `reel_still` (one row per clip, PK and FK `reel_id`) serves it. The nightly
platform read takes up to 15 a night and the topic job builds the table after it, so a new clip has its picture the morning
after it joins Reels. A file that gives no frame is asked again after 30 days. On 1 January 2027 that was 24 clips from 19
recordings, all Stockbridge, Georgia's.

### Playing on

([#5900](https://github.com/getcommunityone/open-navigator/issues/5900); owner, 31 December 2026: "it should auto go to the
next reel", "i dont like waiting 3 seconds".)

- **A clip plays to the end of its discussion** when the list says where that is (`discussion_end_seconds`), else to
  `end_seconds`. Next is on the card the whole time, so a long discussion never has to be sat through.
- **The next clip of the same meeting starts at once.**
- **One side of a decision is followed by the other at once**, then by another meeting ([#6095](#both-sides-of-a-decision)).
- **A clip from another meeting is named first**, with its town, where the video was, and starts after 2 seconds. **Stay
  here**, or a press on that box, stops it. It also waits while something is open over the card or the page is out of sight.
  The box offers **Keep watching this meeting** (on from where the clip ended, with no end) and **Watch again**.
- **The player is put away while that box is up**, since YouTube allows nothing over its player.
- **One YouTube player serves the whole list.** A later clip is sent to it (`loadVideoById`), because a phone starts a video by
  itself only in a player the reader has already started. A new player is made only when the one there has not answered.
- **After Back 15, Forward 15 or Keep watching**, the clip's end stops nothing.

In the Topic map, a town opens its newest meeting. When that recording has no meeting page of its own, the town plays its clips,
or, in a list narrowed by topic or date, opens the page of its newest recording.

**"My block"** is on Reels for a signed-in reader, with or without a town, and never for a signed-out one
([#6101](https://github.com/getcommunityone/open-navigator/issues/6101); owner, 2 January 2027). With a saved neighborhood it
shows the clips there. Anyone can take a one-time look at `/near-home`, by location or ZIP code; block clips need the
location, which a browser gives only to an https page or `localhost`.

A swipe starts above or below the video, not on the player. No key works while the reader is typing in a field, Space on a
button presses that button, and holding M opens or closes the map once. Left and right are left to a slider, a row of tabs or an
open sheet.

### The whole meeting

From 1,024 px wide the card is on the left and one panel is on the right
([#5590](https://github.com/getcommunityone/open-navigator/issues/5590), 29 December 2026, after the Claude prototype).

- **The heading** gives the place, the body, the date and the number of moments we have as clips.
- **A line of numbered marks** has one at each moment's time (`MeetingTrack`). Marks that would cover each other are moved
  apart, and a thin line joins each to its own time.
- **The line ends with the last clip, and says so.** We don't have the length of most recordings, so it is not the
  meeting's length. With one clip, or a start past 12 hours (11 meetings, a fault in the recording's times), there is no
  line.
- **Only the list scrolls.** The heading and the line stay in view, so a mark doesn't move from under the pointer.
- **The list** has the same numbers, with each moment's headline, time and topic. The clip on screen is marked in both, and
  its row has the decision's sentence, marked **Summary**.
- **Pressing a mark or a row** plays that moment right after the clip on screen, so **Prev** goes back to it.
- **The result** on the record, with its vote when both sides were counted, stands over that sentence (#5861).
- **One clip:** the rest of the space has the words said in it (**Said in this clip**, without opening Details) and the
  next three clips in the reader's list, each of which plays in its own place there. With no captions, or no next clip, that
  part isn't drawn (#5861). On a phone, Details says "This is the only decision clip we have from this meeting."
- Every panel links to the full meeting and the town.

The search and the end of a list are about no one meeting, so there the page is one column.

### One choice at a time

A topic, a place, a state, a meeting or searched words can become the list
([#5589](https://github.com/getcommunityone/open-navigator/issues/5589), 29 December 2026). The choice is in the address, so
a reload or a shared link gives the same clips and the same label.

| Choice | Address | Where it is made |
|---|---|---|
| Topic | `/reels?theme=Zoning+and+Land+Use` | The topic on the card; Topic map, All meetings, Topics |
| Topic in one town | `/reels?theme=Parks&place=<jurisdiction id>` | Topic map, All meetings, for one of the reader's towns (#5710) |
| Place | `/reels?place=<jurisdiction id>` | A town's pill over the card; Topic map, All meetings, Map: in the list of places |
| State | `/reels?state=AL` | Topic map, All meetings, Map: press a state, or choose it in the **State** menu |
| Meeting | `/reels?meeting=<event_meeting_id>` | Topic map, One meeting |
| Words | `/reels?q=water+main` | Search reels |

- **Play all N** starts the list. A single clip has no such button.
- **One bar takes the tabs' place** while a choice is on. It names the choice and its count ("Zoning and land use, 411
  clips"), with a button to choose another and **Clear**.
- **Clear and the browser's Back** return to the list and the clip the reader left. Each list keeps its place while the
  page is open.
- **The last clip** is followed by "That's all N clips", with Prev and Clear.
- **One count:** the button, the bar, the card's "N of M" and the Topic map come from the same rows, so they show the same
  number. `tests/test_api_reels_choice_5589.py` checks theme, place, state and meeting.
- **A state here is a choice, not the reader's town.** The header, its search and Home's link keep the reader's own town, and
  a town picked in the header is saved without changing this address (`stateIsAFilter` in `utils/headerPlace.ts`). An older
  address with a town in it (`?state=AL&city=Tuscaloosa`) opens the tabs, not the state.
- **Clips near the reader's block** ([#5580](https://github.com/getcommunityone/open-navigator/issues/5580)) come from
  `/near-home` in the browser's history step, never in the address. Opening the map or the search, and clearing a choice made
  there, come back to those clips. **Show all**, **Back to** the town, **National** and **My town** leave them.
- A topic can be of one town. Of any other two choices a link uses one, in this order: words, meeting, place, state, topic. The label names the one used.

### Search reels

The magnifier beside the tabs, or beside the town's name, opens it in the card's place
([#5834](https://github.com/getcommunityone/open-navigator/issues/5834)).

- **What to choose, with the number of clips:** the reader's own towns that have a clip, **Clips from everywhere**
  ([#5637](https://github.com/getcommunityone/open-navigator/issues/5637)), then every topic. One is on at a time. Pressing one
  shows its clips there and keeps the search open; pressing it again clears it. Typing words clears it too.
- **It opens on** the reader's first town that has a clip, else on everyone's clips.
- **From 1024 px** the choices are a column at the left and the clips a grid of pictures beside it, each with its own scroll bar.
  **On a phone** four topics show, and **All topics** unfolds the rest. Nothing scrolls sideways.
- **A clip** shows its still, headline, place and date, with the words marked, and plays at its own number in the list. It doesn't
  show where it starts in its meeting, which says nothing in a list of many meetings. **Play all** plays the list.

- **It searches only words we serve:** the headline, the decision's sentence, the place, the body and the state, after the
  name and address filter. A resident's surname we shorten, or an address we take out, finds nothing.
- **Every word has to be there.** Five letters or more match anywhere ("zoning" finds "rezoning"), fewer only where a word
  starts ("rent" doesn't find "current"), and a single letter only on its own.
- **Closing it**, there or with the browser's Back, returns the keyboard to the button that opened it.
- **No result** says `No clips for "..."` and links to the site's own search with the same words.

### The Topic map

One meeting's clips four ways, and the same for every town ([#5525](https://github.com/getcommunityone/open-navigator/issues/5525),
after the ChatGPT prototype). It opens over the card, at `/reels?map=map`, `officials`, `topics` or `timeline`, and the
browser's Back closes it. The video stops while it is open. Its scrollbars are dark like the sheet, and the page under it
doesn't scroll while it is open (#5623).

| Tab | One meeting | All meetings |
|---|---|---|
| **Map** | The roads, businesses and public buildings the clips name, as numbered pins on a street map, with the same numbers in the list. Then places we can't put on it, then clips with none. With no pin, the map shows the town and says so | The states with clips, and a list of places. Pressing a state narrows the list to it; a state without clips can't be pressed. A place opens its newest meeting, or plays all its clips |
| **Officials** | A picture of who spoke on the same decisions, with the clips of the person or the line pressed ([below](#officials-who-spoke-on-the-same-decisions)). With fewer than two people named, a short list. When our list of the town's officials confirms no name: also the town's officials today, and a line saying they may not have been there | A list of places to choose from |
| **Topics** | A circle for each theme, bigger with more clips, and the clips of the one chosen | The same over every clip |
| **Timeline** | The clips in the order they happened | Each meeting's first clip, newest meeting first |

**All meetings is about the reader's own towns** ([#5710](https://github.com/getcommunityone/open-navigator/issues/5710); owner,
30 December 2026: "I can't really tell that we are following Tuscaloosa, or how many reels are in Tuscaloosa, during what
time periods").

- **A pill for each town, and All my towns.** The map opens on the town of the clip the reader was on, when it is one of
  theirs. With one town there is nothing to switch to, so its name alone heads the list.
- **The same line heads every tab:** whose clips these are, how many, from how many meetings, and of which months
  ("Tuscaloosa, AL: 163 clips from 99 meetings, Jan 2025 to Dec 2026"). A meeting is a recording.
- **One town:** Map has its places and its meetings to choose from, and Officials has who spoke in any of them.
  **All my towns:** Map and Officials list the towns, and pressing one turns on its pill.
- **Never the whole country by itself.** When a reader's towns have no clip, the map says so and offers **Look in every town**.
  A reader with no town sees the national map in the table, headed **Every town**.
- A topic's circles count decisions, since only a decision has a theme, so they add up to less than the clips.

**All meetings can be narrowed** by a topic and by date (any date, or the past 30 days, 3 months or 12 months). It opens on the
topic Reels is playing. `GET /api/reels/overview` and `GET /api/reels` take the same `place`, `theme` and `since`, so the counts match.
Reels plays one choice at a time and a date isn't one, so a view narrowed by date has no **Play all**.

A moment pressed in any tab plays in Reels, right after the clip the reader was on, so **Prev** goes back to it. Another
meeting of the same town is one choice away in the list at the top. On a phone, **Jump to a moment** has the line of marks
from [the whole meeting](#the-whole-meeting) over a button for each clip's time, with the same numbers. On a screen 740 px
high or less, and always in Officials, the line is at the end of the tab, so the tab keeps its room. From 1,024 px the
timeline stays in view on the left and the other three tabs open beside it, so the Map tab doesn't list the moments again:
a place there has only its moments' times (#5590).

What it doesn't claim:

- **Officials are who came up, not votes.** The record doesn't say how each person voted, and the tab says so. The names
  come from the reading of the whole decision, not only the clip's 60 seconds, so the tab says "on these decisions".
- **A line isn't a vote or an alliance.** It says two people spoke on the same decision, and the tab says that is all.
- **A name our list doesn't have is shown as heard, and says so.** The AI read takes names from captions, which mishear
  them. See [the names](#the-names-in-the-picture).
- **No address that could be a home.** A road or a crossing can be shown. An address with a house number is shown only when
  the headline is about a business or public building on that site, nothing in it points next door or to a home, the
  site's privacy filter would keep it
  ([names and addresses in quoted text](./privacy-and-data-ethics.md#names-and-addresses-in-quoted-meeting-text)), and
  the address lookup found it inside the town (`may_show`). What the rules can't read counts as a house number. If the
  headline's own address is masked, the clip has no place. Nor does it when the decision's sentence, which its own page
  shows, has an address masked (#5543): the map never gives back what the decision's page hides.
- **A pin has to be in its town.** The place passed the checks of `decision_place_label` (#508), and its coordinates lie
  within twice the radius of a circle with the town's area. The address lookup can match the same street in the next
  town, five miles away. Such a road is listed without a pin.
  [#5528](https://github.com/getcommunityone/open-navigator/issues/5528) covers the same check in the data.

#### Officials: who spoke on the same decisions

[#5623](https://github.com/getcommunityone/open-navigator/issues/5623), after the owner's prototypes, with only what our
record holds.

- **A circle is a person.** Its number is the decisions they spoke on, and a bigger circle has more. The one who leads the
  meeting is at the top. Nine at most, those on most decisions; the list beside the picture has everyone.
- **A line joins two people who spoke on the same decision,** thicker for more. The prototypes draw votes. We don't: the
  record hardly ever says how each person voted.
- **A dashed ring** is a name as heard, and the key says so. **A solid ring** is a name on the town's list ("How we know
  who spoke", under the picture).
- **Pressing a person or a line** marks it, dims the rest and lists its clips: beside the picture from 1,280 px, under it on
  a smaller screen, where a yellow bar goes to them. With a keyboard, the lines are the buttons under "On the same
  decisions as".
- **The title is made from the counts.** It names two people only when no other two spoke together as often.
- **Nothing moves by itself,** and the same meeting always looks the same: the places come from the counts, not chance.

#### The names in the picture

`api/reel_officials.py` reads one meeting's records together, so a person has the same name and office on each decision.

1. **On the town's list:** the office and the name both match one current official, and the name is spelled as the list has it.
2. **Not on it:** the office and the surname as heard (`heard`), with "Name as heard in the meeting; spelling may be wrong".
   Near spellings of a surname in one meeting and office are one person, in the spelling most decisions have. Two
   people with one surname get an initial.
3. **Nothing solid heard** (a first name alone, a place, an ordinary word): the office with no name. It can stand for
   several people, so it is listed under "Also on record, with no name" and never drawn.

Never shown: someone recorded without an office, a former official, a candidate, a child, a deputy of a department, and the
chair of a private group. The surname of a "chair" or a "supervisor" needs a public body in the same record. #5525 left
names as heard out because they were often wrong. #5623 shows them and says each time that the spelling may be wrong:
the towns' lists confirm two people in all, in two towns, so without names as heard no meeting would have a picture.

#### The Topic map's API

| API | What it answers |
|---|---|
| `GET /api/reels/overview` | `total` (the same as `GET /api/reels`), `meetings`, `first_date` and `latest_date` of those clips, `themes` with their number of clips, and `towns` with theirs and their newest meeting |
| `GET /api/reels/towns/{jurisdiction_id}` | One town's `moments` from all its meetings, newest first, its own point and its `roster`, as below. It takes `kinds` and `since`. No clip: 404 |
| `GET /api/reels/meetings/{event_meeting_id}` | The meeting, its `moments` (each a clip with `theme`, `place` and `officials`: `role`, `name`, null for an office alone, and `heard`, true for a name our list of the town's officials doesn't confirm), the town's `roster` when that list confirms no name, and the town's meetings with clips (300 at most). No clip: 404 |

### Clips near the reader

`POST /api/reels/near` ([#5841](https://github.com/getcommunityone/open-navigator/issues/5841)) lists the clips about a reader's
block and says how many there are further out. The body holds the narrowest area the reader's device or saved neighborhood gives:
one of `block` (15 digits), `block_group` (12) or `tract` (11), with an optional `zip` and `place` (the town's
`jurisdiction_id`). It takes `level`, `kinds`, `limit` and `offset`. An area is never in the address, a log, a trace or the answer.

| Level | On screen | What counts |
|---|---|---|
| `block` | Block | Clips about a place in that Census block |
| `block_group`, `tract` | Neighborhood | The few blocks around it, then the Census tract |
| `zip` | ZIP | The ZIP given, else the main ZIP of the tract (`public.census_tract_zip`) |
| `place` | Town | The same clips as `GET /api/reels?place=` |

The answer is `GET /api/reels`'s, with `level` and `levels` (`level`, `total`), narrowest first. With no `level` asked, it shows
the narrowest one that has a clip. A level with none says 0 and is never filled from further out.

`public.reel_area` has one row per clip, level and area. A home counts for its block only where the site already names that block
(10 or more homes in it); any other home counts from its tract up. A home somebody only mentioned is left out, and so is a numbered
address nobody has checked. `dbt_project/tests/reel_area_homes.sql` fails the build if a home breaks this rule. `area_key` is an
index value, not a way to hide an area. On 30 December 2026, 135 clips had a block, 189 a block group and 282 a tract and a ZIP.

### My block

Signed in, a reader with a town has a **My block** pill ([#5624](https://github.com/getcommunityone/open-navigator/issues/5624);
owner, 29 December 2026). It lists the clips of `POST /api/reels/near` around the neighborhood saved with their account.

- Under the pills, one button for each distance: **Block** (only when the device gave the block, from `/near-home`),
  **Neighborhood**, **ZIP code** and the town, each with its number of clips. One with none can't be pressed.
- It opens on the closest one that has a clip, and says so when that is further out ("22 clips in your ZIP code. None in your
  neighborhood yet.").
- **Signed in, plain `/reels` opens on My block** (owner, 2 January 2027,
  [#6103](https://github.com/getcommunityone/open-navigator/issues/6103)). Nothing plays until the saved area is read, so the
  towns' clips never come first. An address with a tab, a choice or one clip opens what it names, and "All my towns" is
  `/reels?tab=following`. The rule is `startsOnBlock()` in `web_app/src/utils/reels.ts`; don't change its tests without the owner's yes.
- With no neighborhood saved, the pill opens Home's My block, which says how to choose one and that only the Census
  neighborhood is kept, never an address.
- The neighborhood goes to the list in the browser's history step and the request's body: never in the address, storage, a log or
  our analytics.
- Signing out ends it at once. The browser's history step marks the account's neighborhood (`saved`), and it is not read signed
  out (#6101). An area from a one-time look at `/near-home` stays.
- A town with no clips has no pills. The page says so and plays everyone's clips.

### Whose clips

Where the page opens, and what stands over the card ([#5637](https://github.com/getcommunityone/open-navigator/issues/5637);
owner, 29 December 2026: a reader with a town sees no **National** tab, since it was confusing, and can search for
everyone's clips).

| Reader | Over the card | `/reels` opens on |
|---|---|---|
| **With a town** (picked or followed) | The town's name, or with two or more a pill for each and **All my towns**, which is on; under it, how many clips, from how many meetings and of which months (#5710); and the search button. No tabs | Their own list |
| **With a town, signed in** | The same, with **My block** as the first pill, so one town has pills too (#5624). See "My block" | Their own list |
| **With no town** | **My town** (**My topics** when they follow topics) and **National** tabs, and the search button | **National**, or their topics' clips when they follow any |

| Address | Clips | Words for a reader with a town |
|---|---|---|
| `/reels` | The reader's own list when they have a town, place or topic, else everyone's | The town's name, or the pills |
| `/reels?tab=following` | The reader's own list: their town and the one kept with their account, with the places they follow, one clip from each in turn, then the clips of the topics they follow, which come from every town (#5775). It needs no account when the reader has chosen a town | The same |
| `/reels?tab=national` | Every town's clips | **Everywhere**, and **Back to** the town (**Back to my towns**) |

- The words name what the list holds: **and your topics** or **and your places** (a followed school district, say) are added
  when their clips play there too.
- When the list `/reels` would open has no clip, the page shows everyone's and says so: **No clips from Columbus, GA yet.
  These are from everywhere.** A reader with no town reads **Showing National.** A list that could not be loaded is not
  called empty.
- With no town, the **My town** tab has a **Choose your town** button. The towns are counted by the menu's rule
  ([My towns](../guides/site-navigation.md#my-towns), #5524), so the two always agree.
- A town followed from a clip joins the reader's own list on the next visit, or on **Back to** it.

Code: `web_app/src/pages/ReelsPage.tsx`, `web_app/src/components/reels/` (`ReelStage`, `ReelStill`, `ReelDetails`,
`ReelFilterBar`, `ReelSearch`, `ReelsEnd`, `PlayAll`, `useReels`, `MeetingPanel`, `MeetingTrack`, `FromThisMeeting`, `SaidInClip`,
`useMeetingMap`, `useClipPlayer`, and `map/` for the Topic map), `web_app/src/utils/meetingTrack.ts`,
`web_app/src/utils/reels.ts` (`positionLabel`, `reelsTabLabel`, `myReelSources`, `playOrder`),
`web_app/src/utils/reelChoice.ts` (`readChoice`, `choiceLabel`, `placeIn`, `reelKey`), `web_app/src/utils/reelMap.ts`,
`web_app/src/utils/officialWeb.ts` (the circles, the lines, the title), `api/routes/reels.py`, `api/reel_search.py`,
`api/routes/reel_map.py`, `api/reel_map_rules.py`, `api/reel_officials.py`,
`web_app/src/components/PhoneNav.css` (the hidden phone header).

## Known limits (local warehouse, 30 December 2026)

- **24,482 clips from 18,379 recordings in 1,444 places, in all 50 states and DC (after #5702, 30 December 2026):**
  - `('decision', 'youtube')`: **2,242** clips (`701` videos, `15` places, `7` states) — unchanged.
  - `('topic', 'youtube')`: **8,837** clips (`7,289` videos, `921` places, `51` states/DC; `2025: 3,837`, `2026: 5,000`).
  - `('topic', 'file')`: **13,403** Open Publica MP4 clips (`10,408` videos, `651` places, `51` states/DC; `2024: 2`, `2025: 3,810`, `2026: 9,591`; 2 rows had `topic_transcript_link.event_date >= '2025-01-01'` while `meeting_openpublica.meeting_date` corrected back into late 2024).
  - Progression: **2,242** decisions → **6,504** (initial #5698, 2026 YouTube) / **7,468** (#5698 rebuild) → **24,482** (#5702, 2025+ YouTube and Open Publica).
- **Open Publica `file` clips (`#5702`, `#5801`):** timed segments live in `stg_openpublica__transcript` (fetched via `LEFT JOIN LATERAL (... LIMIT 1)` against `bronze_openpublica_transcript_pkey`). Direct archive.org MP4s play in HTML5 `<video>` (`FileReelPlayer.tsx`) with `#t=start,end` Media Fragments, seek/clamp to the clip window, skip `i.ytimg.com` thumbnails, and link headlines to `/meetings/openpublica/:id`. Open Publica clips share `ClipCaptions` and "Said in this clip" via the `openpublica:` fallback in `GET /api/meeting/{video_id}/transcript`, which calls `openpublica_meetings.get_openpublica_transcript`, runs `default_redactor()`, and omits unsafe spoken cues (`is_unsafe_speech`); `FileReelPlayer` reports playback time through `clockRef` (`#5801`). When both sources hold the same meeting, YouTube wins across `in_our_archive`, `meeting_source_map`, `openpublica_youtube_mirror`, `mo.video_id`, and a `player = 'youtube'` priority tie-breaker in `int_reel_topic_clip.sql`. Date-skewed duplicates beyond those checks (~0.3%, 43 pairs with `minute_text` trigram similarity > 0.45) are tracked in #5802. Restyling captions to calm white-on-black pills and extending them to meeting pages remains open on #5801.
- **Query performance (`#5702`):** `gold.reel` carries partial indexes matching `reel_unsafe_listing_pattern()` (kept in lockstep with `api/content_safety.py::UNSAFE_PG_PATTERN` by `tests/test_reel_topic_rules_5698.py`), `THEME_JOIN` and `_COLUMNS` guard `c.event_decision_id IS NOT NULL`, and search (`q=`) unrolls one bound `ILIKE` condition per word with a `DISTINCT ON (event_decision_id)` CTE join (skipping redaction on static topic-clip labels before the served page). Measured locally on 24,482 reels: `overview` `0.37–0.90s` (`total=24,482`), unfiltered `0.10–0.20s` (`total=24,482`, opens on a decision), `topic` `0.04–0.14s` (`total=2,376`), `place` `0.03–0.11s`, `state` `0.04–0.15s`, `q=housing` `0.95–1.35s` warm / `1.66s` cold (`total=3,305`, down from `7.8–13.3s`).
- **Blind 120-clip quality gate (`#5702`, 30 December 2026; 60 new 2025 YouTube + 60 Open Publica):** both independent blind judges scored **119/120 (99.2%)** — **60/60 (100.0%)** on 2025 YouTube and **59/60 (98.3%)** on Open Publica (both failed `S049`, `openpublica:6a6e764eef89feec72de78a8`, Bike lanes — discusses bike rental shops/aquarium crowding). Judge A (`pro`) flagged `S063` (`openpublica:6a5e5bafed023225c82783af`, Fencing issues, San Antonio Board of Adjustment staff reading agenda item `"9310 Magnolia Grove"`), which is kept as meeting business per `reel_topic_rules.sql`.
- **The outcome of a topic clip isn't known.** We have read no decision for it, so its card says only the topic, place and date.
- **Archive.org's own `ia:` captions** (outside Open Publica) are [#5700](https://github.com/getcommunityone/open-navigator/issues/5700).

The rest is about `decision_clip` with the rules of #5591, which took it from 2,325 clips to 2,242.

- **2,242 clips from 701 meetings in 15 places and 7 states.** Only meetings whose AI read marked the decision's place in
  the recording can be clipped. 212 clips are from 2026; most are from 2017 to 2022.
- **Every clip has a town** (local warehouse, 2026-12-29, after
  [#5470](https://github.com/getcommunityone/open-navigator/issues/5470)): 190 clips, all from Atlanta and
  Tuscaloosa, had none. A meeting's link comes from `event_meeting_jurisdiction`, rebuilt each night right after
  `event_meeting`. `decision_clip` is rebuilt by hand.
- **Few decision clips have a topic:** 144 of 2,242. [#5469](https://github.com/getcommunityone/open-navigator/issues/5469).
- **Very few meetings have a pin:** 2 of 2,242 clips, each in its own meeting, in two places. 47
  clips name a road or place we may show. Every other meeting's Map tab shows the town.
- **Not every meeting has a picture of its officials** (29 December 2026, counted before #5591 held clips out). 1,237 clips, in 466 of the 709 meetings, name an
  office. 317 meetings have two or more people named and get the picture, and in 300 of them at least two spoke on the same
  decision. 100 have one person and get the short list. Tuscaloosa's 56 and Atlanta's 16 have no picture: they show the
  town's officials today.
- **Nearly every name is as heard.** We hold a list of officials for 4 of the 15 places, and it confirms two people. A list
  for a town confirms its names. Two spellings too far apart to be sure of stay two people, so a meeting can show one
  person twice.
- **A vote count on about a quarter:** 582 clips have both a yes and a no count. The rest show the outcome alone.
- **The reader's own list loads 12 clips of each town and topic at a time.** The next 12 of each are added when all of them
  are in, so no clip moves. It says "3 of 106" only when it is made of places alone.
- **A search reads every clip.** The name and address filter takes about a millisecond a clip, so each API process keeps the
  words it has filtered (`api/reel_search.py`) until it reads the list of officials again, each hour. The first search on a
  word most clips have ("the") waits for that, 0.7 to 1.6 seconds; the same words again took 0.1 to 0.8 seconds over 2,325
  clips, and 0.5 to 1.9 seconds when the machine was busiest (local, 29 December 2026). Many more clips will need an index over the filtered words.
- **A clip starts where the recording's own words introduce its item**
  ([#5989](https://github.com/getcommunityone/open-navigator/issues/5989), 1 January 2027). The AI read gave every start
  before, and it was often wrong: 1,960 of the 2,242 clips came from transcripts with no times at all, so their starts were
  guesses, and of the 282 with times about half didn't start on their item. `int_decision_spoken_start` now finds the item in
  the timed words by rule, with no AI. Read by eye on 36 starts it moved: 35 right, 1 unclear. (#5591's simpler rule, the
  first caption that names the item, got 20 of 30.)
- **No timed words, no clip.** A decision whose recording has no timed words, or whose words don't say where it is, stays on
  its decision and meeting pages and is not a clip. It joins Reels the night after its captions arrive:
  `python -m scrapers.youtube.fetch_localview_captions --decision-recordings` asks YouTube for them, about 13 seconds each.
- **How long the discussion runs is still the AI read's length**, cut at the next clip.
- **A small state is hard to tap on a phone's map.** The State menu beside it makes the same choice.
- **Not in the panel:** who spoke when. The prototype has a row for each kind of speaker and a curve of when people said a
  word. The page's clips don't carry either (#5590).
- **Not on the card yet:** a topic with its own Follow button (#5469).
- The account menu isn't on Reels on a phone. It is one tap away, on Home.

## Both sides of a decision

Issue [#6095](https://github.com/getcommunityone/open-navigator/issues/6095) (owner, 1 January 2027: a full reel for each side,
"and we link them together with next"). Each side's whole statement is a clip with `kind = 'side'`, 15 to 120 seconds, from
`dbt_project/seeds/curated_side_reel_seed.csv`. The two sides share a `pair_id`, the name of their
[reel plan](#two-sided-reels-for-our-own-channel).

- **Next goes to the other side first**, from either one: the button, a swipe, and the end of the clip. Once both have played,
  Next goes on to another meeting, never back round. Prev goes back to the first.
- **The two are treated alike.** Both cards have the same result, vote and date, and headlines in the same words. The side that
  spoke first in the meeting is listed first, so neither "for" nor "against" always leads.
- **The card says** the side in green or red, "Next: the other side", the result with its vote, and the day it was decided.
- **Where they are:** in the lists of their town and topic, in everyone's list, and on their own with **Both sides** in the
  search (`/reels?kinds=side`).
- **To add a pair:** make the plan's `full` section, then two rows in the seed with the same seconds, labels, source and result.
  `tests/test_api_reels_side_6095.py` compares the two and refuses a pair with one side. Use the `video_id` whose captions we
  hold, or no words are lit. The speaker must be an adult, is never named, and starts after giving a name and address: a clip
  starts on a whole second, so listen from the second before.

## Curated viral full-segment clips (#5959)

Owner-approved full-segment viral meeting moments live in `dbt_project/seeds/curated_viral_reel_seed.csv` and enter
`public.reel` with `kind = 'viral'` (15–360 seconds, relaxing the 60-second cap used for `decision` and `topic` clips only)
and `player` in `('youtube', 'file', 'vimeo')`:

- **Safety & privacy gates:** every row must have `speaker_adult_verified = true`, `safety_approved = true`, clean listing and
  speech regex checks, and no minor or private resident full names.
- **Categories:** each row carries a `viral_category` slug from `packages/scrapers/src/scrapers/youtube/viral_categories.py`.
  Discovery priority weights stay strictly internal and are never displayed as measured ratings.
- **API & UI:** `GET /api/reels?kinds=viral` orders viral clips by reported `viral_view_count DESC`, supports `viral_category`,
  and returns `viral_view_count`, `viral_source_url`, and `viral_checked_date`. `/reels?kinds=viral` plays them with Vimeo
  embed support (`vimeoEmbedUrl`), solid amber **`Viral · <views>`** badges (falling back to **`Viral`** when uncounted), **`Viral clips`** navigation/filter labels, and no `"Summary:"` prefix. Home's `HomeViral` row (#6058) renders up to 10 clips with `>= 100,000` verified views (one per meeting, most viewed first) with outlined side rank numbers, overlaid titles, and bottom-center view tags; Home's `ReelsStrip` also surfaces
  eligible viral clips first on National/Everywhere while keeping the strip total and the `HomeTiles` count equal.
