---
title: Topic map public comment - for, against, questions
description: How the topic map counts what the public said at the microphone per government - for, against, asked a question, no side - from topic_place_comment, and what the counts leave out.
---

# Topic map public comment: for, against, questions

Issue: [#2961](https://github.com/getcommunityone/open-navigator/issues/2961). Decided 2026-12-10.

## The question

A topic map showed meetings but almost never what the public said. The owner asked for the map to say which topic the
meetings were about, and to show whether people spoke for (+) or against (−), asked a question (?), or spoke without
taking a side. The owner also asked that questions be tracked.

## What we count

`topic_place_comment` (gold, served in `public`): one row per (`topic_id`, `jurisdiction_id`).

| Column | Meaning |
|---|---|
| `meetings_with_public_comment` | Meetings with at least one public comment on the topic |
| `comments` | Public comments on the topic: the four buckets below add up to it, and the two source counts add up to it |
| `youtube_comments` | Comments from YouTube transcripts (`meeting_comment`, #2982) |
| `openpublica_comments` | Comments from Open Publica (`topic_openpublica_comment`, #2982) for meetings not already counted from YouTube |
| `comments_for` | `stance_shape` = `clear_for`, or Open Publica `side` = `for` |
| `comments_against` | `clear_against`, `against_concept_open_to_terms`, `for_concept_against_project`, or Open Publica `side` = `against` |
| `comments_question` | No side, and the commenter asked a question (`asks_question` or Open Publica `asked_question`) |
| `comments_neutral` | The rest: `concerns_only`, `conditional`, `unclear`, or null |

**Two sources, counted once (#2982).** `topic_openpublica_comment` (gold, stays local, no speaker or text) tags
non-official Open Publica comments (`openpublica_meeting_comment`) with the same `curated_topics` keyword regex used in
`int_meeting_comment__flags`. School board meetings (#3011) and non-meeting recordings (#3009) are held out. Any
`(video_id, topic_id)` already represented by a public-comment row in `meeting_comment` is excluded from
`topic_openpublica_comment`, so a meeting present in both sources is counted once, as YouTube. `GET /api/topics/{id}/places`
returns `youtube_comments` and `openpublica_comments` alongside the four buckets (falling back cleanly to the six older
columns until the rebuilt mart is published).

All of it is free, with no model involved:

- **Topic:** a `curated_topics` keyword in the comment's own words (`int_meeting_comment__flags.topic_ids`).
- **Side:** the comment's stance cue (#1383).
- **Question:** `meeting_comment.asks_question`, a sentence that starts with question wording (why, how, what,
  will, can, does, ...) and ends in "?".
  - The chair's procedure doesn't count: "any discussion on the motion", "who's next", "still here", "raise your hand",
    "straw poll", time limits.
  - Tag questions ("..., right?") don't count either.
  - `question_text` keeps the first question, up to 300 characters, and is null for a possible minor.

Only adult public commenters count (`is_public_comment`, not `possible_minor`).

## How the map uses it

`GET /api/topics/{id}/places` carries the six counts on every place (0 where nobody commented). On a state's topic map,
where the AI reading colours nothing, the places are recounted from these comments in the same speaker mode the
data-centers map uses (#2400), so the for and against colours and the key match. Where nobody took a side, the meetings
shading stays (#2952).

## Official votes: how officials voted (#3285)

The Official votes layer of the Compare menu (`?compare=votes`) shows how officials voted, not only whether a vote passed.
`GET /api/topics/{topic}/question-readings` gives each vote `ayes`/`nays`, `members_opposed` (the officials the source names
as voting no, public role), `source` (`reading` or `openpublica`) and `meeting_url`, and each area and the totals
`votes_split` (a recorded tally with at least one no) and `votes_unanimous` (a recorded tally with none). A vote with no tally
is in neither. Open Publica votes (`openpublica_meeting_vote`) are included for the data-centers topic only.

- **Card:** "8 yes, 1 no" and "Voted no: Councilor Williams" where the source has them; "Tally not recorded" otherwise.
  Names with no tally still show. Open Publica votes link to the meeting at its source.
- **Map:** an area is rust (`#8C3A12`) where any tallied vote had a no, warm grey (`#8A817C`) where tallied votes had none, else the
  outcome colours (ochre passed, navy failed, slate some of each) for votes with no tally. The key names only colours drawn.
- **Words:** "In Alabama, officials split on 1 of 4 votes on data centers with a recorded tally." Behind the info icon: how many
  passed or failed votes have no tally, and that a no on a moratorium is not a no on the topic. With no tally anywhere the
  line is the old passed/failed count.
- **Left card row:** passed, failed, and "split" and "unanimous" cells when a tally exists.

## Known limits

- **Coverage (re-measured 2026-12-19, #3035).** On 2026-12-10, the topic maps' comment layer was mostly empty
  because only meetings already split into comments could count (13,304 of 142,145 topic-linked meetings, about 9%;
  health care had 2,192 of 14,637 split and 741 with a public comment naming health care). On 2026-12-19, Open Publica
  comments now feed `topic_place_comment` through `topic_openpublica_comment` (#2982, PR #4714), raising total
  counted public comments to **75,352** (**24,723** YouTube + **50,629** Open Publica) across **20,690**
  `(topic_id, jurisdiction_id)` pairs (**68** topics, **1,300** jurisdictions; **10,446** rows / **1,077** places
  have a `for` or `against` comment, and **3,013** rows have a question comment). For `data-centers` (`100001`),
  475 places hold 4,872 comments (1,864 YouTube + 3,008 Open Publica; 677 for, 1,446 against, 642 question, 2,107 neutral).
  For `access-to-health-care` (`100144`), 417 places hold 1,328 comments (650 YouTube + 678 Open Publica; 255 for,
  110 against, 123 question, 840 neutral). `public.topic_place_comment` on the local warehouse matches `gold`
  exactly (**75,352** comments).
- **Remaining input gaps (2026-12-19, read-only local `dev` warehouse):**

  | Transcript source | 2026-12-10 | 2026-12-19 meetings | With timed segments | Split in `bronze_meeting_comment_segment` | Separate comment path |
  |---|---:|---:|---:|---:|---|
  | LocalView | 243,885 | 246,447 (`243,868` in `event_documents`; `338,817` rows in `bronze_events_localview`) | 145 (`segments IS NOT NULL`) | 26 | None yet; fetcher shipped (#3840), manual VPN-guarded run; 518 `unavailable` attempts (2026-12-03 to 2026-12-06) |
  | Open Publica | 61,728 | 66,792 (`bronze_openpublica_transcript`; `63,343` in `event_documents`) | 64,995 (`segment_count > 0`; top-level `segments` is `0`, `200/200` sampled carry `raw ? 'segments'`; `8,514` non-empty `speaker_names` objects) | 0 | **Live (#2982):** `openpublica_meeting_comment` has `157,443` rows (`38,104` meetings); `topic_openpublica_comment` has `50,629` rows (`21,393` meetings, `742` places); `openpublica_comment_question_side` has `40,193` rows (`6,834` meetings, 2026-01-05 to 2026-12-04); OP `meeting_speaker_intro` has `50,189` rows (`4,503` videos); OP `meeting_passage_speaker` has `14,859` rows (`3,299` videos; `12,768` named, `462` with role) |
  | YouTube captions (`youtube_transcript_api`, `youtube_api`, `yt-dlp`) | 50,150 | 65,627 (`64,598` + `810` + `219`; `62,127` in `event_documents`) | 65,627 | 13,728 (`13,489` + `220` + `19`; plus `2` `excluded:non_meeting` = `13,756` total) | `gold.meeting_comment`: `217,548` rows (`11,013` videos; `96,907` adult public comments across `10,970` meetings; `27,424` topic-tagged across `7,712` meetings) |
  | Granicus VTT (`event_documents` only) | — | 1,552 (`granicus_vtt`) | 1,552 | 0 | Not yet read by `comment_segments` |

  `gold.topic_transcript_link` spans **310,872** distinct videos (**254,928** non-Open Publica, **55,944** Open
  Publica); **13,548** are in `bronze_meeting_comment_segment`, **10,879** have adult YouTube public comments in
  `gold.meeting_comment`, and **20,207** have rows in `gold.topic_openpublica_comment`.
- **Status of the seven `#3035` items (2026-12-19):**
  1. **Unsplit timed YouTube caption meetings (#2996, open):** **51,899** timed non-LocalView YouTube caption videos
     (`65,627 - 13,728`) are not in `bronze_meeting_comment_segment` (last `loaded_at`: **2026-12-10**). Because
     `comment_segments.run` writes rows only when it finds a comment, meetings it checked and found empty leave no trace.
  2. **Incremental comment flags (#2996, code done, awaiting the owner's rebuild):**
     `dbt_project/models/intermediate/int_meeting_comment__flags.sql` is now incremental (`delete+insert` keyed on
     `video_id`). Each run re-flags only recordings with a comment row loaded after the newest `loaded_at` in the
     table. A seed change (topics, concerns, entities, roles) needs `--vars '{full_run: true}'`. The first run builds
     everything, so the owner runs it once.
  3. **Timed captions for LocalView (#3034, open):** `scrapers.youtube.fetch_localview_captions` shipped in #3840
     (manual, behind VPN guard), but only `145` of `246,447` LocalView rows in `bronze_event_youtube_transcript`
     have `segments`.
  4. **Open Publica diarized turns into the splitter (#2968, open):** `bronze_meeting_comment_segment` still has `0`
     `openpublica:*` rows, while #2982 (closed 2026-12-19) separately brings `50,629` Open Publica topic comments into
     `topic_place_comment`, and #3064 added Open Publica self-intro scans (`50,189` intro rows).
  5. **On-disk analysis cache vs `bronze_events_analysis_ai` (open, owner-gated):** `bronze_events_analysis_ai` holds
     `8,467` `policy_frame_analysis` rows across `8,424` distinct `video_id`s (latest `created_at`: `2026-12-19`;
     `166` Dec, `766` Nov, `5,993` Jun, `1,542` May). Disk holds `24,827` `02_analysis/*.json` files under
     `data/cache/gemini_transcript_policy` (a full sibling `.meta.json` match was not re-run in this audit, so the
     2026-12-10 count of `4,264` unpromoted stances is not re-verified here).
  6. **Stable IDs on re-split ([#4862](https://github.com/getcommunityone/open-navigator/issues/4862)):**
     `bronze.bronze_speaker_topic_stance_jev` was restored from gold on 2026-12-10 (`12,849` rows,
     `model = 'restored_from_gold'`, still present on 2026-12-19). `#3035` item 6 now points here, not at
     `#2983`. An unchanged re-split already keeps `comment_segment_id` (the hash of video, start and end).
     A slight caption shift reuses the prior id when the new span still covers the old comment, so
     unnamed `meeting_speaker_id` values hashed from that id stay put.
  7. **LLM spend guard and report (#3031, open):** per-step reporting merged in #4092; `#3031` remains open under
     cloud-agent work.
- **Who counts as public.** In a hand-labelled sample of unnamed YouTube "public" comments, only 35% were really the
  public (#2967, which tightens the rule). Named, self-introduced commenters are more reliable.
- **Not a trend.** These are counts in one place. Comparing places or years uses shares of recorded meetings
  (`trend-measures.md`).

## Speed of the places answer (#2539)

`GET /api/topics/{id}/places` reads six things (the propositions, the places, the place and area gates, the county
crosswalk, the comments). Checked with `EXPLAIN (ANALYZE, BUFFERS)` on the local warehouse (topic 100001, MS and LA,
public side), the query itself is fine: 90 to 200 ms with the pages cached, no OR-join, no function on an indexed column.
The 10 to 26 s cold answers are page reads while a dbt build holds the disks, added up because the six reads ran one
after another. The fix, with no change to fields or parameters:

- the reads run at once on their own connections, so a request waits for the slowest, not the sum;
- an in-process cache keeps one answer per (topic, state, side, proposition) for 15 minutes
  (`TOPIC_PLACES_CACHE_TTL_S`, `0` turns it off). The 5-minute HTTP response cache sits in front of it. A rebuilt mart
  shows up within 15 minutes, or at once after an API restart.

No index change: the plan showed none that would help (`proposition_meeting_reading` is read by `topic_id` with an
existing index and returns about 24,000 rows).

**Warm-up after a restart (2026-12-16).** The first call per (topic, state, side) after a restart still pays the cold
reads, and under load those took 3.7 to 22 s. `api/routes/topic_places_prewarm.py` fills the cache in the background once
the API is up, by calling the route itself for every state (the 50 states and DC), two reads at a time. It is off unless
`TOPIC_PLACES_PREWARM` lists topic ids (`TOPIC_PLACES_PREWARM=100001`), because a boot must not wake the database
unless asked (#3539). `TOPIC_PLACES_PREWARM_SIDES` picks the sides (default `public,council`) and
`TOPIC_PLACES_PREWARM_CONCURRENCY` the reads at once (default 2). A state that fails is logged and skipped, so its first
reader reads live. The live p95 check for all 50 states waits for the next deploy.

## The numbers card counts people who spoke (#3286)

The left card's public row used to count meetings ("1 for it, 5 against it, 3 both ways"), and a reader took the 5 as five
people. It now says how many people spoke: "48 spoke against, 10 spoke for" (Alabama, siting question), from the readings'
`public_speakers_against` and `public_speakers_for`. The ⓘ gives the meeting counts and says that each meeting counts its
own speakers, so a person who spoke at two meetings counts twice. The map's colours still come from meetings, and the ⓘ says
so. A place with no meeting read, or no speaker count, shows "—", never 0.

## The pointer card on a drilled state (#3308)

On a state's county map, the small card beside the pointer shows for every county with at least one meeting on the
topic, not only counties with quotes, read passages or votes. It gives the county name and the same plain reading the
line above the map gives (for example "6 of 76 meetings were on data centers; the public took no side here").
Previous and Next appear only when the county has more than one quote, and Sound only with video. A county with no
meetings gets no card, and nothing is made up. The ✕ hides the card for that county's resting point only; resting on
another county shows it again (`cardKey`). The national map's card is unchanged.

## OpenPublica comment sides in `topic_place_reading` (#3294)

For the `data-centers` topic (`proposition_slug = 'all'`), `topic_place_reading` combines public speaker counts from
two sources:

- **`reads`** — Claude Pass 2 meeting reads (`meeting_reading_side`).
- **`openpublica`** — Open Publica public comments with a clear side (`for` or `against` in
  `data_center_openpublica_comment`; `concerns_only` and `unclear` are never counted as a side).
- **`both`** — places that have both Claude Pass 2 reads and non-overlapping Open Publica comments.

Each row carries `speakers_source` (`'reads'`, `'openpublica'`, or `'both'`). A meeting covered by both sources
(matched by `'openpublica:' || meeting_id`, `meeting_openpublica.video_id`, or `(jurisdiction_id, meeting_date)`) is
counted once from the Claude read, never double counted (enforced by
`assert_topic_place_reading_no_double_count_openpublica`).

## Timed captions for LocalView meetings (#3034)

LocalView's 243,885 meeting transcripts have text but no timings, so the comment splitter can't split them. Each has a
YouTube `video_id`, so YouTube's own timed captions can be fetched for them.

- **The job.** `python -m scrapers.youtube.fetch_localview_captions` (a new module, not an extension of the older
  caption loaders, which work from YouTube event rows rather than LocalView documents). It lists LocalView meetings in
  `gold.event_documents` that have no timed transcript, puts tracked-topic meetings first (`--topic-first`, from
  `public.topic_transcript_link`), then the priority states (AL, GA, IN, MA, WA, WI), then the newest. It fetches one
  video at a time with the shared transcript client (Webshare forced off, no client-side retry), at least 6 seconds apart, and reports `fetched`, `no_captions`,
  `failed` and `blocked`, with LocalView coverage (timed meetings, meetings with comments) before and after.
- **Storage.** A video with no transcript row gets a new row in `bronze.bronze_event_youtube_transcript`
  (`transcript_source = 'youtube_transcript_api'`). A video whose row already has text keeps its text and source, and
  only its `segments` are filled, so its topic links don't change.
- **Resumable.** A stored video leaves the list. A video with no caption track is written to
  `bronze.bronze_transcript_fetch_attempts` and skipped for 30 days (`--retry-days`).
- **Blocks.** A `RequestBlocked` or `IpBlocked` waits `--backoff` seconds (default 300) and retries that one video. A
  second block stops the run. There is no home-line VPN retry for YouTube (#2014).
- **Then split.** `--write-fetched ids.txt` writes the newly timed ids. Run `ingestion.meetings.comment_segments` with a
  `--video-id` for each, so only new meetings are split and no existing comment id changes (#2983).
- **Not done by the job.** The job doesn't run on a schedule. The owner starts it on their machine, behind the VPN guard.
