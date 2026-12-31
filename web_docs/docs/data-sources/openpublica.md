---
title: Open Publica meetings
sidebar_label: Open Publica meetings
description: How CommunityOne Navigator loads, matches, serves and credits Open Publica's meeting transcripts and summaries.
---

# Open Publica meetings

[Open Publica](https://www.openpublica.com/) publishes machine transcripts, AI summaries and topic tags for U.S. city,
county and district meetings. Its [API](https://www.openpublica.com/api-docs) is free, needs no key, and is "offered
free for public-interest, research, and civic projects". We use it to add meetings for places we don't record
ourselves, and to add a second transcript and summary to the meetings we do record. Story: [#2186](https://github.com/getcommunityone/open-navigator/issues/2186). Loader and marts:
[#2190](https://github.com/getcommunityone/open-navigator/issues/2190). API and site:
[#2191](https://github.com/getcommunityone/open-navigator/issues/2191).

## Why

On 2026-12-06, 711 of Open Publica's 757 governments matched one of our jurisdictions, and we had meetings for only 64
of them. Their recordings come mostly from Granicus and CivicClerk archives, where our own coverage is thin.

## Pipeline

| Step | What | Grain |
|---|---|---|
| `python -m ingestion.openpublica.load --governments` | `bronze.bronze_openpublica_government` | one row per `government_id` |
| `python -m ingestion.openpublica.load --meetings` | `bronze.bronze_openpublica_meeting` | one row per `meeting_id` |
| `python -m ingestion.openpublica.load --transcripts` | `bronze.bronze_openpublica_transcript` + gzipped cache | one row per `meeting_id` |
| dbt `stg_openpublica__governments`, `stg_openpublica__meetings` | typed staging views | as bronze |
| dbt `openpublica_jurisdiction_crosswalk` (gold) | Open Publica government → our `jurisdiction_id` | one row per `government_id` |
| dbt `meeting_openpublica` (gold, published to `public`) | meetings attached to our jurisdictions | one row per `meeting_id` |

**Keys.** `meeting_openpublica` has primary key `meeting_id` and a foreign key `jurisdiction_id` → `jurisdictions`,
which is null when a government has no match. The crosswalk has primary key `government_id`.

**Matching.** Reviewed overrides in seed `openpublica_government_override` apply first (`match_method = 'override'`,
#2198 — consolidated city-counties, municipalities with a "municipality" suffix, and San Buenaventura / Ventura,
bringing crosswalk coverage to 757 / 757 governments). Otherwise, within the same state, the place part of Open Publica's
"Place, State" name must equal our jurisdiction name. Case, periods and spacing are ignored. If that fails, a trailing
city/town/village/borough/township word is dropped from both names and they are compared again. Ties go to the type the
name implies (a name ending "County" or "Parish" matches a county; any other name matches a city, then a town), and then
to the larger population. School districts are never matched.

**Places and meetings we already record.** Open Publica meetings are shown for every matched place, including places
we record ourselves (owner decision, 2026-12-06), because their transcript and summary add to our analysis. When the
same YouTube recording is also one of our analysed meetings, `in_our_archive` is true and `our_event_meeting_id` names
our meeting. Each page then links to the other, and our meeting page shows the Open Publica summary and transcript.

**Transcripts.** All of them are downloaded (owner decision, 2026-12-07; #2186). We run our own analysis on them,
and use Open Publica's summaries to grade and update ours. Running that analysis is paid, so it gets its own cost
estimate and needs the owner's yes. Run `python -m ingestion.openpublica.load --transcripts [--limit-transcripts N]`.
It fetches newest first. Bronze keeps every response whole (owner decision, 2026-12-07; #2295): `raw` holds it
verbatim, and `speaker_names` and `metadata` (transcription model, diarization settings, source file) are also
pulled into their own columns. The cache the API reads keeps only timed text with "Speaker N" labels.
`--transcripts --backfill-raw` fetches the rest, then re-fetches transcripts stored before `raw` was kept, in one
process at one request a second. Output goes to two places:

- `bronze.bronze_openpublica_transcript`: one row per `meeting_id`, holding the plain text, segment count, last
  timestamp and a status (`ok`, `empty`, `missing` or `skipped_host`), plus the whole response (`raw`, `speaker_names`,
  `metadata`).
- `data/cache/openpublica/transcripts/<meeting_id>.json.gz`: the timed segments, which the API serves.

**Start times for quotes (#2725).** Open Publica's response holds the timed segments (`raw.segments`; the `segments`
column is empty). `stg_openpublica__transcript` cuts them to `[{start, text}]` in seconds, and `event_documents.segments`
carries them for `document_source = 'openpublica'`, in the same shape as YouTube captions. Speaker labels and names are
not carried: a start time needs neither, and served speaker names are "First L." or none. `topic_transcript_link.start_seconds`
is the second of the first caption that holds one of the topic's keywords. A quote's card plays the meeting's YouTube
recording from that second when Open Publica's recording is on YouTube (`TopicMeeting.youtube_id`, from
`meeting_openpublica.video_id`); the card's link stays the openpublica.com meeting page, the citation their terms ask for.
Recordings on Granicus, CivicClerk or archive.org are not YouTube and open the citation page instead.

Most `event_documents` rows are older than that change and hold no segments. Rewriting them costs about as much as a full
rebuild, so start times are read from Open Publica's own transcript instead (#2733): `topic_transcript_link` uses
`stg_openpublica__transcript.segments` when the row has none, and `dbt run-operation recut_openpublica_start_seconds` fills
links that have no start time. See [Quote start times](../development/quote-start-times.md).

A reduced transcript is about 44 KB gzipped plus about 40 KB of text in Postgres, so all ~65k come to roughly 5.5 GB.
The run checks free space on Windows C: (where the WSL disk image grows) and stops below `--min-free-gb` (default 15).
At one request per second, the full pull takes about 18 hours. A transcript not yet downloaded is fetched by the API
the first time a page asks for it. Transcripts are never loaded to Neon.

**Refresh.** Run `python -m ingestion.openpublica.load --governments` to pick up new governments. To pick up new
meetings, run `python -m ingestion.openpublica.load --meetings --refresh-older-than 7`, then
`dbt seed -s openpublica_government_override && dbt run -s stg_openpublica__governments stg_openpublica__meetings openpublica_jurisdiction_crosswalk meeting_openpublica`.

**Production.** A publish to Lakebase, the production database, includes `meeting_openpublica` in full: it is on
`LAKEBASE_SERVING` in `sync_public_to_neon.py`. As with any publish, the owner approves it first
([Refreshing the data](../deployment/lakebase-production.md#refreshing-the-data)). Only a publish to Neon leaves it empty,
because about 200 MB of summaries won't fit Neon's 0.5 GB budget.

## Speaker stills from archive.org (#4241)

Archive.org generates one JPEG thumbnail per minute for each video it holds (`<item>.thumbs/<file>_004320.jpg`, where the
trailing digits give the second in the recording). `ingestion.openpublica.speaker_stills` implements the selector for
`gold.openpublica_speaker_still` (one row per `(meeting_id, speaker_number)`):

- **How the still is chosen:** only thumbnails within `[turn_start_seconds + 2, turn_end_seconds - 2]` qualify
  (at least 2 seconds inside the turn, avoiding speaker-transition frames). For each eligible speaker, it keeps the
  longest turn with an interior thumbnail and chooses the thumbnail nearest that turn's midpoint. Duplicate timestamps
  keep the first entry seen.
- **URL allowlist:** accepts and emits only `https://archive.org/` URLs, linking back to `https://archive.org/details/<item>`.
- **Privacy (AGENTS.md):** officials and staff only (`role` in `official`, `staff`). Residents' stills wait for the
  owner's decision. Any speaker flagged `mentions_minor` and any school board meeting are excluded. Religious titles
  (`reverend`, `pastor`, `father`, `sister`, `brother`) are never classified as government roles.
- **Fetcher CLI:** `python -m ingestion.openpublica.fetch_archive_stills --limit 20` fetches
  `https://archive.org/metadata/<item>` politely (default 1.0s between requests, `core_lib.http.USER_AGENT`, stops on
  403, honours 429 `Retry-After`) and writes JSONL to `data/cache/openpublica_speaker_stills.jsonl` (`--apply` upserts
  into local `bronze.bronze_openpublica_speaker_still`).
- **dbt mart:** `gold.openpublica_speaker_still` (PK `(meeting_id, speaker_number)`, FK `meeting_id -> meeting_openpublica`)
  enforces `https://archive.org/`, `still_seconds` inside the turn, and `NOT EXISTS` against
  `int_school_board_recording`. It has no `serving` tag and stays local until the 30-card eye check on #4241.

## The nightly pull (#4206)

Open Publica adds roughly 130 meetings a day, and since October 2026 most of its transcripts carry speaker numbers. A
user timer on the owner's machine pulls what is new at 3:00 a.m. Central:
`python -m ingestion.openpublica.load --nightly [--since-days 45]`. It loads the government list, then every
government's meetings dated in the last 45 days, then the transcripts we don't hold. Open Publica has no "changed
since" filter and posts a meeting days after it happened, so each night looks back over the whole window.

- **How long it takes:** the meeting lists take about 17 minutes for 747 governments. Each transcript takes about a
  second and a half, so a normal night is under half an hour. The catch-up on 2026-12-16 fetched 1,835 transcripts in
  43 minutes on a busy machine.
- **When it stops:** on a 403, or when C: has under 15 GB free. Up to 25 governments may fail in a night before the
  run counts as failed.
- **The last log line** gives the new meetings, new transcripts, failed governments, requests and minutes.

| To | Run |
|---|---|
| Install | `cp packages/ingestion/systemd/openpublica-nightly.* packages/ingestion/systemd/openpublica-nightly-dbt.service ~/.config/systemd/user/ && systemctl --user daemon-reload && systemctl --user enable --now openpublica-nightly.timer` |
| See when it runs next | `systemctl --user list-timers openpublica-nightly.timer` |
| See how last night went | `journalctl --user -u openpublica-nightly.service -n 20` |
| See whether the pull or rebuild failed | `systemctl --user --failed` |
| Stop it | `systemctl --user disable --now openpublica-nightly.timer` |

The timer runs only while WSL is up. If the machine was off at 3:00, the pull runs when it is back.

### Naming the night's speakers (#4892)

After the pull, the same unit runs `python -m ingestion.openpublica.speaker_names` (`ExecStartPost=-`, so a failure
never fails the pull). It names the speaker numbers in the new transcripts from what was said: self-introductions,
the chair calling the next speaker, and roll call. Rules only, no model. How it decides, and where the names are used:
[Speaker names from self-introductions](../development/speaker-names-from-self-introductions.md#open-publica-speaker-numbers-4892).

### Serving the night's meetings (#4231)

When the pull unit succeeds, systemd starts `openpublica-nightly-dbt.service` (`OnSuccess=`). That runs
`python -m hosting.openpublica_nightly_build`: seed `openpublica_government_override`, then
`dbt run --select` of these **named** models only (no `+` walk), through `hosting.dbt_guard` with
`--wait-minutes 0`:

- `stg_openpublica__governments`
- `stg_openpublica__meetings`
- `openpublica_jurisdiction_crosswalk`
- `int_openpublica_meeting__spoken_date` (upstream of `meeting_openpublica`)
- `int_openpublica_meeting__title_date` (upstream of `meeting_openpublica`, #5709)
- `int_openpublica_meeting__platform_date` (upstream of `meeting_source_map`, #5707)
- `meeting_openpublica`
- `int_openpublica_summary__bullet`
- `openpublica_meeting_vote`
- `int_openpublica_comment__speaker`
- `int_openpublica_comment__vote_candidate`
- `openpublica_meeting_comment`
- `openpublica_youtube_mirror`
- `int_meeting_copy__overlap` (upstream of `meeting_source_map`)
- `meeting_source_map`

If another dbt build holds the lock, the rebuild **skips** (exit 0) instead of queuing for hours; the pull still
counts as done. A real dbt failure exits non-zero so `systemctl --user --failed` lists
`openpublica-nightly-dbt.service` without failing the pull unit.

| To | Run |
|---|---|
| Run the rebuild by hand | `.venv/bin/python -m hosting.openpublica_nightly_build` |
| See whether the rebuild failed | `journalctl --user -u openpublica-nightly-dbt.service -n 40` |

**Measured time (2026-12-18, owner's warehouse).** Building every Open Publica model through the lock (22 models:
the `*openpublica*` models, their staging and intermediates, plus `meeting_source_map`,
`int_meeting_copy__overlap` and `topic_summary_link`; none protected) took **15 min 41 s** (PASS=39). Under 30
minutes, so no incremental step is needed. Slowest: `int_data_center_openpublica__passage` 5.4 min,
`int_openpublica_summary__topic` 4.2, `int_openpublica_meeting__spoken_date` 3.5, `int_meeting_copy__overlap` 3.1,
`meeting_source_map` 2.3. The nightly named list above is a subset of that lock set (it leaves out data-center
passage/topic and `topic_summary_link`); expect a night at or under that wall time.

## On the site (#2191)

| Surface | What it shows | Reads |
|---|---|---|
| `/meetings/openpublica/:meetingId` | Title, date, body and place; the summary, labelled "Summary by Open Publica"; topics; links to the government recording, the archive copy and Open Publica; the transcript (loaded when asked for), with "Speaker N" labels and timestamps linked to the YouTube recording; a link to our own analysis when we have the same recording | `GET /api/openpublica/meetings/{meeting_id}` and `/transcript` |
| `/jurisdiction/:jurisdictionId/meetings` | "Meeting summaries & transcripts": the place's Open Publica meetings, newest first, with summary previews and topics; recordings we also analysed say "Also analysed here" | `GET /api/openpublica/meetings?jurisdiction_id=` |
| `/meetings/:id` (our meeting page) | "Also from Open Publica": their summary and transcript of the same recording | `GET /api/openpublica/meetings/by-video/{video_id}` |
| Meeting lists scoped to a state or city (`MeetingCardList`) | Open Publica meetings alongside ours, sorted by date, marked as Open Publica's. Recordings we also analysed are not listed twice | `GET /api/meetings?include_openpublica=true` (sort=recent, no content filter) |

**API parameters.**

- `GET /api/openpublica/meetings` takes `jurisdiction_id`, `state`, `city`, `q`, `exclude_ours`, `limit` (up to 100)
  and `offset`. It returns `{items, pagination, attribution}`.
- Every summary and transcript string passes through `redact_response`.
- A transcript is read from the gzipped cache. When it isn't cached yet, it is fetched from Open Publica's own hosts
  only, at most one request per second for the whole process.

**Compared with our analysis.** On the 78 meetings both sides have, our light analysis found 140 decisions where
Open Publica lists 315 outcomes. The comparison and what it means for paid analysis:
[Open Publica vs our light analysis](../development/openpublica-vs-our-analysis.md) (#2236).

## Checked and rewritten (#2246)

Two model steps read the loaded rows. Both write only to bronze, and nothing here is on the site yet.

**Jev screen** (`python -m llm.openpublica.jev_screen`) reads each downloaded transcript in full, the same way
`llm.typesafe.screen_transcripts` reads ours: chunks of up to 100,000 characters at sentence breaks, up to four per
meeting. It asks the screen's own questions (meeting kind, decisions, topic flags) and one more per meeting,
`right_meeting`: is this the meeting the title names, in that place? The question names the meeting's title, not
Open Publica's category, because the category is a broad bucket that files a zoning board under the council.
Results go to `bronze.bronze_openpublica_screen_jev` (PK `meeting_id`, `question_version`). Topic for/against
readings are not asked until #1792 and #2119 land.

**Haiku rewrite** (`python -m llm.openpublica.rewrite submit`, then `collect`) sends each Open Publica summary, never
the transcript, to `claude-haiku-5-5` through the Message Batches API, with the prompt
`prompts/openpublica_summary_rewrite.md`. The prompt asks for our own words, at most 220 words. It forbids anything
not in the source, names of private people, house numbers and children. House numbers are also stripped in code. Votes are kept only "as reported". An
agenda-only summary becomes "on the agenda", never decisions. Results go to
`bronze.bronze_openpublica_summary_rewrite` (PK `meeting_id`, `prompt_version`). Batches are tracked in
`bronze.bronze_openpublica_rewrite_batch`. A cut-off or refused answer is stored with that status and no text. The full
run is several times the Batch API's 256 MB per-batch cap, so `submit` splits it into batches of about 200 MB (3
for all 64,575 summaries) and records each batch's meeting ids; a meeting in a batch not yet collected is never sent
again (#2286).

Both runs are paid and need the owner's yes for each run (`AGENTS.md`, "GPU and paid compute"). Usage is logged
through `llm.usage`, as stage `openpublica_jev_screen` or `openpublica_rewrite`.

**First test, 2026-12-07 (50 meetings each):**

- **Jev:** cost $0.039, or about $0.00078 a meeting at 18,500 input tokens each. All 64,608 would be about $50 on
  the Jev account.
  - It found 3 recordings with no meeting in them: a cooking demonstration, a mic check and a recording test. For
    those three, Open Publica's summaries say they were built from the agenda.
  - The first question wording named the category and flagged 4 real meetings of other boards. The question now
    names the title.
  - The title's date then caused the same problem (#2272): Open Publica's date is often a day late, and Jev read
    the mismatch as "a different meeting". The full screen of the 1,464 video meetings ($1.18) flagged 236 under
    0.5. The question now takes the date out of the title (`title_without_date`); dates are checked in dbt
    instead (#2271). Re-screening the 229 flagged in that run cost $0.09: 201 now read as the right meeting, and
    the 28 still flagged are mostly real problems (recordings with no meeting, an unintelligible transcript, a
    Nashville committee filed under Nashua).
- **Haiku rewrite:** 50 of 50 succeeded for $0.012 (Batch API), about 2,650 input and 440 output tokens each, or
  about $0.00024 a meeting. All 64,581 would be about $15.60 from the Anthropic credit.
  - The rewrites dropped residents' names.
  - 5 of them kept house numbers from zoning, variance and code-enforcement cases, which are often homes.
  - The prompt now forbids every street number, but a re-check still found them in 3 of 6. So `collect` also strips
    every house number in code before storing, keeping the street name (`strip_house_numbers`). Over the 56 test
    rewrites, house numbers went from 8 to 0.

## Meeting dates (#2271, #5709)

Open Publica's date is often the day the recording was posted, not the day of the meeting. Where a transcript
states its date at call to order (3,651 of 15,160 checked on 2026-12-06), Open Publica's date matched 89% of the
time and was one day late 11% of the time. A caption can also mishear a date, though, so neither of those wins by
default. The date in the title of the meeting's own recording does. `meeting_openpublica.meeting_date` is Open Publica's date, corrected only on evidence, and each row says
how sure we are (`meeting_date_confidence`) and where the date came from (`meeting_date_source`).

**The recording's title.** The government titles its own YouTube video, usually with the meeting's date ("City Council
Meeting - Oct 27, 2026"). `int_openpublica_meeting__title_date` reads it for each Open Publica meeting whose recording is
a YouTube video, from YouTube or from the video's copy on archive.org. Measured on 2026-12-30: of 2,271 such meetings,
Open Publica had the title's day in 70%, was 1 day late in 22%, and was 2 days to years late in nearly all the rest. We checked
the title against the date said at the opening of 594 of them: 530 say the title's date, 57 say an earlier meeting's date
(read out when its minutes are approved), and 7 say Open Publica's date, where the title was mistyped. So the title
wins, except when the words agree with Open Publica. It isn't used when it holds two dates, a date after today, a date
that differs only by the year (a typing slip), or when Open Publica wrote the title itself.

**The words.** `macros/spoken_meeting_date.sql` reads the date the meeting states in its first 2,500 characters,
only in a meeting context ("I call this meeting to order on…", "welcome to the … meeting for…"), in figures or in
words ("November sixteenth, twenty twenty-six"). "Approve the minutes of September 21st" isn't read as the meeting's
date. A weekday said with the date ("Monday, November 2nd") confirms it: it matched in 96% of the meetings where
the two sources already agreed.

| Confidence | When | Date used |
|---|---|---|
| high | The recording's title gives one clear date, and the date said isn't Open Publica's | The title's date |
| high | Two sources agree on the day (the date said at call to order, our archive, Open Publica), or the said date is 1 to 3 days before Open Publica's and the weekday said with it confirms it | The agreed or said date |
| medium | The said date is 1 to 3 days before Open Publica's and falls on that body's usual meeting weekday, or our archive's date is 1 to 3 days earlier and no date was said | The said date, or ours |
| low | One source only, or a disagreement nothing settles | Open Publica's |

Without a title, the date only ever moves 1 to 3 days earlier, because a recording is posted after the meeting, never
before. Open Publica's own date stays in `openpublica_meeting_date`, and `meeting_date_source` says which date won.

**The government's own listing.** When only Open Publica gives a meeting's date, `int_openpublica_meeting__platform_date`
(#5707) looks at the government's own calendar (Legistar, CivicClerk, Granicus and the rest). If it lists that body's
meeting the day before, and nothing that could be it on the day itself, the listed day is used in `meeting_source_map`.
The bodies' names must agree, and "committee" alone never matches. On 2026-12-30 this found 235 meetings in 39 places,
all read by hand and all the same meeting. Pairs 2 to 5 days apart were mostly different meetings, so they are left alone.

**Copies found by their words.** When we hold the same meeting as another recording, `meeting_source_map.meeting_date` is
the day on every copy ([Trend measures](../development/trend-measures.md)). The Open Publica page, the "Also from Open
Publica" block and the meeting lists show that day.

On the first build (2026-12-07, about 16,000 of 64,608 transcripts downloaded), 185 dates moved: 137 at high
confidence, 45 at medium and 3 from our archive. Most rows are low only because their transcript isn't downloaded
yet or doesn't state a date. The share rises as the download finishes and the model is rebuilt.

**Our own dates.** `event_meeting.meeting_date` comes from the AI analysis. Against the date said at call to order,
it matched exactly in 87.5% of 1,083 meetings. `gold.meeting_date_review` (not served) lists our meetings whose
opening states a different date: 170 on the first build, 19 of them confirmed by the weekday said. Nothing changes
`event_meeting` automatically; a person checks the list.

`int_event_meeting__spoken_date`, which reads those openings from our own transcripts, is incremental (#2276): a
nightly build reads only transcripts landed or replaced since the last build, on `bronze_event_youtube_transcript`'s
`last_updated`, instead of all of them (486 seconds for 24,533 transcripts on 2026-12-07). A replaced transcript that no
longer states a date loses its old row. `dbt run --full-refresh -s int_event_meeting__spoken_date` rebuilds it whole.

## Rules we keep

- **Fair use.** Requests identify as `open-navigator` and run at most one per second (the CLI refuses a faster setting).
  They honour `429 Retry-After`, back off on server errors, and resume per government. For higher volume, the owner
  contacts Open Publica first, as their docs ask.
- **Attribution.** Each meeting is cited by title and date, with a link to its Open Publica page (`openpublica_url`). A
  summary is labelled "Summary by Open Publica", and the credit line under it says it was written by AI and may contain errors.
- **Privacy** (AGENTS.md, "Privacy and data ethics").
  - The transcripts' `speaker_names` map is kept in bronze only (`bronze_openpublica_transcript.raw` and
    `speaker_names`, #2295), so all of Open Publica's information is there. It is never served: the transcript cache
    the API reads, and every served model, carry "Speaker N" only.
  - Summary and transcript text pass through serve-time name redaction (`api/privacy_redaction.py`, #1468). A private
    resident becomes "First L.", a home address becomes `[address]`, and at school boards private names are masked.
- **Source forward.** Every served row keeps `meeting_id`, `openpublica_url`, and the government's own `source_url`.

## Not used

Other meeting-search services are listed, with their terms, under
[Public meeting search and transcript services](./citations.md#public-meeting-search-and-transcript-services).
Alabama Record's terms forbid scraping, so we never fetch it.
