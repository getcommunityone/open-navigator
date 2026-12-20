---
title: Speaker names from self-introductions
description: How story-map quote cards name who was speaking, using only what the speaker said on the record ("my name is ..."), with residents shortened to "First L." and no names for students, minors or school board residents.
---

# Speaker names from self-introductions

Issue: [#1231](https://github.com/getcommunityone/open-navigator/issues/1231). Decided 2026-11-26.

## The problem

The owner asked: "Why do I still not see names of people speaking on popup?" Story-map quote cards quote a meeting
verbatim, but almost never say who was speaking. Our transcripts are YouTube captions with timed text and no speaker
labels. Until now a card was named only when a hand-counted public comment (`data_center_public_comment`) matched the
passage word for word, which named 3 of 6,323 data-center passages. Topic stories had no speaker field at all.

## The decision: read self-introductions, no model

The owner chose the free option. Public commenters nearly always say who they are first, and that is on the record.
A regex extractor finds those introductions. It doesn't use TypeSafe, Jev, Gemini or a GPU, and it doesn't guess from
timing alone.

| Pattern (`pattern_id`) | Example in captions | Confidence |
|---|---|---|
| `my_name_is` | "my name is jane doe and i live on elm street" | 0.9 |
| `i_am_live` | "I'm Robert Lee and I live at the end of Oak Road" | 0.8 |
| `this_is_from` | "this is derek olson from the neighborhood association" (first and last name required) | 0.6 |
| `greeting_name` | "Good evening, Ana Ruiz here, 4120 Pine Street" | 0.6 |
| `next_speaker` | the chair: "our next speaker is sam lee" | 0.5 |

The patterns ignore case and tolerate caption noise ("uh", ">>", "[Music]"). A match is dropped when its first word
isn't a name, such as a function word, a role or a filler: "my name is on the list", "I'm here and I live nearby",
"this is consistent with". Trailing words are trimmed ("jane doe and i" becomes `jane doe`). A leading title is
dropped ("Dr. Jane Doe" becomes `jane doe`). A title with only a surname ("Dr. Doe") is rejected, because a surname
must never be shown as a first name. The rules and their tests are in
`packages/ingestion/src/ingestion/youtube/speaker_intros.py` and `packages/ingestion/tests/test_speaker_intros.py`.

## Pipeline

1. **Extract (Python, bronze).** `python -m ingestion.youtube.speaker_intros [--story-passages] [--openpublica | --openpublica-only] [--video-id X]`
   reads `bronze.bronze_event_youtube_transcript.raw_text`. That text is `event_documents.content`, and for timed rows
   it is exactly the `segments` joined by spaces. With `--openpublica`, or whenever `--story-passages` is set (#3064),
   it also reads `bronze.bronze_openpublica_transcript` and stores rows under
   `video_id = 'openpublica:' || meeting_id`, matching home and data-center quote cards that already use that key.
   `--openpublica-only` skips YouTube captions so Open Publica can be backfilled on its own.
   The extractor writes `bronze.bronze_meeting_speaker_intro`, one row
   per introduction, PK `(video_id, char_offset, pattern_id)`, with:
   - the character offset of the introduction;
   - seconds, when the transcript is timed;
   - the raw name tokens;
   - the matched words;
   - `mentions_minor`, set when the 200 characters before the introduction or the 300 after it mention a student, a
     grade, a school or an age under 18 ("I'm 16", "sixteen years old").

   It writes only to the local warehouse (`OPEN_NAVIGATOR_DATABASE_URL`). Re-running it replaces each video's rows.
   The PK uses `char_offset` rather than `start_seconds`, because most transcripts have no usable timing (caption
   text with two timestamps, or untimed text). Offsets work for every transcript.
2. **Stage (dbt).** `stg_bronze_meeting_speaker_intro` types the rows. It sets `says_resident` when the introduction
   says the speaker lives here.
3. **Who it is (dbt mart `meeting_speaker_intro`, gold only).** One row per introduction, in the form we may show:

   | `speaker_kind` | When | Shown |
   |---|---|---|
   | `suppressed` | The speaker said they are a student, in a grade or a school, or under 18 (`student_or_minor`); or a resident speaking at a school board meeting (`jurisdiction_type = school_district`; a jurisdiction named for a school, ISD, USD or board of education; or a title naming a school(s) board, school district, school committee, board of ed, BOE, USD/ISD or students: `school_board_meeting`) | Nothing |
   | `unrecognized` | The first word heard is not a known given name: one carried by at least 4 people in the person master (`mdm_person.given_name_norm`, an aggregate of first names only), or an official's first name. Captions are lower-case, so this is what keeps "my name is spelled wrong" from becoming "Spelled W." | Nothing |
   | `official` | A "my name is", "I'm … I live" or "Hi, I'm …" introduction (never a greeting or a chair call, which can name someone else) whose first and last name equal exactly **one** current official of the meeting's own government in `person_government` (office `government` or `county`, same state, normalized jurisdiction name — "*Name* Government", "County of *Name*", "Parish of *Name*") | Full name and title, from our officials data |
   | `resident` | Everyone else | "First L." from the words heard (two words give "Jane D."; one or three words give the first name only, so a middle name is never shown as a surname). Role "Resident" when they said they live here, or an explicit civic/public-role title (`Mayor`, `Councilmember`, `Commissioner`, `Chief`, `Sergeant`, etc. — never courtesy honorifics or religious titles) from the speaker's own introduction; otherwise no role |

   The mart has no column with a private person's full name. The raw tokens stay in bronze and staging, in the
   private warehouse.
4. **Which passage (dbt mart `meeting_passage_speaker`, served in `public`).** A quoted passage is placed in the
   transcript by finding the first 80 characters of each ts_headline fragment (with the `<mark>` tags removed) in
   `event_documents.content`. A fragment that can't be found, or whose words occur more than once in the transcript
   (a motion read twice), gets no speaker. Each fragment takes the **nearest preceding** introduction in the same recording within
   **2,500 characters**. That is about three minutes of speech: a usual public-comment limit, and the window
   `int_data_center_transcript__passage` already uses for untimed text. A later introduction always ends the earlier
   one's window. A two-fragment excerpt is named only when both fragments take the same introduction. If the nearest
   introduction is suppressed or unrecognized, the passage is served with no name, never an older speaker's name.
   The nearest introduction is found in one ordered pass per recording (a running count of introductions), not by a
   scan per passage.
   FKs: `meeting_speaker_intro_id`, `topic_transcript_link_id`, `data_center_meeting_mention_id`.
5. **API.** `GET /api/topics/{id}/states` `newest[]` gains `speaker_display_name`, `speaker_role`, and nullable
   `audio_url` (an `https://archive.org/` media recording URL from `meeting_openpublica.video_url` when an Open Publica
   meeting has one, keeping `video_url` as the citation page; #3064).
   `GET /api/data-centers/meeting-mentions` uses `meeting_passage_speaker` as a fallback when no hand-counted comment
   names the passage, sets `jump_url` to the matching YouTube recording from `meeting_openpublica` when an Open Publica
   meeting has one (#3064; `video_url` stays the Open Publica citation), and sets nullable `audio_url` to the
   `https://archive.org/` media URL when available (from `video_url` or `meeting_openpublica.video_url`).
   Both shorten any resident name to "First L." again, keep `speaker_role` when a role is known without a name (never
   for suppressed speakers), and keep officials' name and title. `_SAID_CTE_TMPL` on `GET /api/topics/{id}/meetings`
   also filters `speaker_kind IS DISTINCT FROM 'suppressed'` as defense in depth. A database without
   `meeting_passage_speaker` leaves the speaker fields null.
6. **UI.** `HomeTopicStoryCard`, `HomeCandidateTopicCard`, `HomeShapeMap`, `TopicStory` (including county map
   passages), `stanceGame`, `saidCards` / `TopicRecordCards`, and `CitationLink` pass and display `speaker_role` even
   when `speaker_display_name` is absent (`speakerName` / `role`, or role alone), matching `QuoteCard`.
   When there is no YouTube recording (and not in still-only popup mode), `QuoteCard` plays a strictly validated
   `https://archive.org/` `audio_url` via native HTML5 `<video controls>` (or `<audio controls>` for audio-only files)
   with `#t=<seconds>` seeking (#3064), and hides `"No video"` when playable media is present.

## Open Publica speaker numbers (#4892)

Open Publica labels each transcript segment with a speaker number and, for some meetings, sends a `speaker_names` map
from number to name. On 2026-12-20 the local warehouse held 18,849 diarized Open Publica meetings, and about 11,700 of
them came with no names, so their speakers stayed `op:S<n>` in the full meeting read (`llm.openpublica.turns`, #3410).
The introductions above can't name those numbers: they are placed by character offset, and none of the Open Publica
introductions had a time.

`python -m ingestion.openpublica.speaker_names` names them turn by turn instead, with rules only (no model, no
network):

| `name_source` | Rule |
|---|---|
| `openpublica` | Open Publica's own `speaker_names` entry. It always wins. |
| `self_intro` | A self-introduction (the patterns above) inside the speaker's own turn. The loose "Hi, I'm …" form needs a first and last name. |
| `chair_call` | "Next speaker is …", "Jane Doe, you have three minutes": names the first different speaker who then says at least 6 words, within 120 seconds of the end of the calling turn. Short interjections ("Thank you, madam chair") are skipped, and the student check reads the called person's own words. |
| `roll_call` | A short turn (8 words or fewer, or one that says "roll") ending with a title and surname ("Councilmember Smith?"), then a short answer from a different speaker (here, present, aye, yes, no). Not after "motion by", "seconded by" or "thank you". Stored as title and surname. |
| `conflict` | Two different names for one number. Open Publica often gives the podium microphone one number for every resident, so that number stays unnamed. |
| `suppressed` | The speaker said they are a student or a minor. Never named. |
| `none` | No evidence. |

It writes `bronze.bronze_openpublica_speaker_name`, one row per meeting and speaker number, PK
`(meeting_id, speaker_number)`, private warehouse only. A run does only the meetings not yet done at the current
`extractor_version`, newest meeting first; `--all` redoes every meeting.

**Where the names are used.** `llm.openpublica.turns` reads the table and fills only the numbers Open Publica left
unnamed, before roles are set (so a name can match the officials roster). An official keeps a name from their own
introduction or the roll call, never from a chair call, so a resident's name can't land on an official. Anyone else is
"First L."; a derived name of a non-official is dropped at a school board meeting (jurisdiction type
`school_district`, a school word in the government, body or meeting title, or a meeting we can't place), and a
roll-call name (a title and surname only) is kept only for an official.

**When it runs.** It is free, so it runs in the light part of every schedule, and always before a full read:

- after the 3:00 a.m. Open Publica pull, on the night's new transcripts (`openpublica-nightly.service`);
- as the `speaker-names` step of the batch launcher (`youtube_run_priority_states_last_n.sh`), which Run all starts
  with the other light steps;
- at the start of `analyze-full`, before the full analysis.

**Speed (2026-12-20, owner's warehouse).** The rules name about 520 meetings a minute (100 meetings in 11.6 s,
profiled). Picking the meetings to do is one query that took 19 to 86 seconds, depending on how busy the warehouse
was. The whole backlog of 18,849 diarized meetings takes about 40 minutes, and a night's new transcripts take seconds.
In a dry run on the newest 500 meetings, Open Publica had named 466 of 9,718 speaker numbers. The step named 1,632
more (1,251 from self-introductions, 168 from chair calls, 213 from roll call), left 283 unnamed as conflicts and
suppressed 76.

## Privacy

This follows [Privacy and data ethics](privacy-and-data-ethics.md) and
[People in meetings](people-claim-and-privacy.md):

- A name is shown only when the transcript itself says it. Nothing is looked up about a resident, and nothing is
  added from elsewhere.
- Residents are "First L." in served data, at most.
- No name is served for a speaker who says they are a student or under 18. No resident is named at a school board
  meeting. The minor check is conservative: "a senior at", "high school" and "my daughter's elementary" all suppress.
- No sensitive trait is attached to a name. The role is "Resident", an official's title, an explicit civic/public-role title from their own introduction, or nothing.
- A hide or remove on this name ([#1281](https://github.com/getcommunityone/open-navigator/issues/1281)) clears
  `speaker_display_name` and `speaker_role`. The request is a `speaker_claim` row whose `comment_source` is
  `passage_speaker` and whose `public_comment_id` is the `meeting_passage_speaker_id` or the
  `meeting_speaker_intro_id`. Pending and approved both clear the name; a rejected request does not. The quote stays.
  The card then has no name. `GET /api/topics/{id}/states`, `GET /api/data-centers/meeting-mentions`, the meetings
  list for a place, and "What was said" all read that store. A database without `speaker_claim` still serves the
  mart's name.

## Two people with the same name (#3002)

"First L." makes John Smith and John Stevens both "John S.". So we count people by a key, never by the name shown.

- `meeting_comment.speaker_key` is one per person per meeting. It comes from the whole name heard in the introduction,
  but it's built from where that person first spoke, so no part of the surname is in the key. A comment with no name
  takes `meeting_speaker_id`. Count people with `count(DISTINCT speaker_key)`.
- `meeting_comment.same_name_number` is 1, 2 ... in order of first appearance among people in the meeting who share a
  "First L.". The topic "What was said" list shows the second as "John S. (2nd speaker)". Nothing more of the surname
  is shown.
- The data center passages count speakers by `data_center_public_comment.speaker_id` for the same reason.
  That column itself is a full-name slug, which is filed as #3003.
- Captions spell one person several ways ("Jeff Kittelson", "Jeff Ketelson"), so two heard names are one person
  unless both have a surname and the surnames differ in at least 60% of their letters (edit distance over the longer
  surname). On 2026-12-09, 50 of the 255 same-"First L." pairs stayed apart under that rule, nearly all different
  people ("Price" and "Phelps"). An exact-name key had split all 255, most of them one person misheard.
- `meeting_speaker_id` is unchanged. It still merges two "John S." in a meeting, but the restored speaker stance
  readings are joined on it, so it stays as it is until they can be re-keyed.
- A comment with no introduction gets no candidate name from an earlier intro when two people with the same first name
  introduced themselves in that 180-second window. The candidate is never served. On 2026-12-09 this applied to 10 of
  the 1,218 comments with a candidate.

## Coverage on the local warehouse (2026-11-27)

The extractor ran over the 18,090 transcripts behind story-map quotes (`--story-passages`). It found 51,221
introductions in 10,660 recordings: 42,986 "my name is", 4,881 chair calls, 2,033 "I'm … I live", 745 greetings and
576 "this is … from". It flagged 4,494 as student or minor.

| | Passages | Named | Residents | Officials | Withheld (student, minor, school board) | First word not a known name |
|---|---|---|---|---|---|---|
| Topic passages (`topic_transcript_link`) | 16,459 | 847 (5.1%) | 847 | 0 | 98 | 122 |
| Data-center passages (`data_center_meeting_mention`) | 6,323 | 696 (11.0%) | 696 | 0 | 40 | 118 |
| Topic map cards (newest passage per topic and state) | 284 | 19 | 19 | 0 | | |

Only 5 introductions matched an official, and none of them is next to a story quote. The officials data has about
550 local officials.

### Open Publica & role coverage update (2026-12-19, #3064)

Scanning the 136 distinct Open Publica transcripts behind `quotes_per_state=3` (`--openpublica-only`, 23.0s; 121/136 had
introductions, 1,213 rows, 53 flagged minor), adding `office = 'county'` official matching (`"County of X"` /
`"Parish of X"` normalized), preserving explicit civic/public-role `title_token` values on self-introductions (no
courtesy or religious titles), and exposing nullable `audio_url` (`https://archive.org/` media URLs):

| Endpoint (`dev`, uncached, `quotes_per_state=3`) | Metric | Before | After |
|---|---|---:|---:|
| `GET /api/data-centers/meeting-mentions` | Quotes (`openpublica:`) | 153 (132) | 153 (132) |
| | `speaker_display_name` (OP) | 6 (3) | 40 (37) |
| | `speaker_role` (OP) | 0 (0) | 1 (1) |
| | YouTube `jump_url` (OP) | 47 (28) | 47 (28) |
| | `audio_url` (`https://archive.org/`) | 0 | 123/132 OP (99/104 without YouTube) |
| | Playable media (YouTube or `audio_url`) | 47/153 (28/132 OP) | 148/153 (127/132 OP) |
| `GET /api/topics/100001/states` | Quotes (`openpublica:`) | 153 (10) | 153 (10) |
| | `speaker_display_name` / `speaker_role` | 16 / 0 | 16 / 0 |
| | `youtube_id` (OP) | 3/10 | 3/10 |
| | `audio_url` (`https://archive.org/`) | 0 | 10/10 OP (7/7 without YouTube) |
| | Playable media (YouTube or `audio_url`) | 146/153 (3/10 OP) | 153/153 (10/10 OP) |

Warehouse totals after `dbt build --select meeting_speaker_intro int_meeting_passage_speaker_input meeting_passage_speaker`:
- `gold.meeting_speaker_intro`: `official` 76 → 108; `resident` with `speaker_role` 18,041 → 19,089; 0 `suppressed`/`unrecognized` leaks.
- `public.meeting_passage_speaker`: 107,599 rows (`openpublica:` 182 → 739: 643 named `"First L."`, 22 with `speaker_role`, 67 unrecognized, 29 suppressed; 0 leaks).

## Known limits

- **Attribution is by position, not by voice.** A council member who replies within three minutes of a resident's
  introduction, without introducing themselves, would be attributed to that resident. The 2,500-character window
  and the two-fragment rule keep this rare, but it is not diarization. WhisperX diarization (GPU, on hold) would
  replace the window with real speaker turns.
- **Officials data coverage (2026-12-19, #3064).** `person_government` now holds 41,625 current `office = 'government'`
  officials across 3,573 governments (plus 5,716 `office = 'county'` rows, 5,454 formatted `"County of X"` — now
  normalized to match `event_documents.jurisdiction_name`). Earlier notes saying ~550 officials are from 2026-11-27.
  Still, most speakers in recordings do not match a named official row, so explicit civic/public-role titles from the
  speaker's own introduction fill `speaker_role` while keeping residents `"First L."`.
- **Caption spelling.** Names are as the captions heard them ("Mccclure"), so only the first name and an initial are
  shown for residents.
- **Coverage.** Only topic passages and data-center passages whose recording has an introduction nearby can be named.
  Run the extractor over every transcript (no flag) to cover new story passages as they are added.

## Incremental build and statement timeout (#3469, #3900)

`meeting_passage_speaker` is materialized as `incremental` (`unique_key: meeting_passage_speaker_id`, `incremental_strategy: merge`):

- Change detection is clock-free (#3900): `int_meeting_passage_speaker_input` computes one MD5 `input_hash` per non-school-board recording (`video_id`) across all `meeting_speaker_intro` fields (including `speaker_display_name`, `speaker_kind`, `speaker_role`, `char_offset`, `confidence`, `pattern_id`), all `topic_transcript_link` and `data_center_meeting_mention` excerpts, the chosen `event_documents` transcript metadata, `speaker_attribution_rules`, and `speaker_attribution_version`.
- On an incremental run, only recordings whose `input_hash` differs from `meeting_passage_speaker_scan` (or is absent from it) are recomputed. This catches speaker suppressions (#1281), roster updates, new or edited data-center excerpts, and late upstream builds without relying on timestamps.
- The post-hook `meeting_passage_speaker_sync()` deletes any stale row (`attributed_at < run_started_at`) from every recomputed recording — including recordings that now produce zero qualifying passages — plus any recording that left `int_meeting_passage_speaker_input` (school-board recordings or removed intros), and updates `meeting_passage_speaker_scan`.
- Pass `--vars '{full_run: true}'` or `--full-refresh` to recompute every recording (104,822 rows on the local warehouse, 2026-12-15, in 44m 16s; down from >26h).
- `dbt_project/dbt_project.yml` sets a 60-minute default `statement_timeout` via `build_time_limit()` (#3697), raised to `2h` for `meeting_passage_speaker` full rebuilds via `pre_hook`. Override for one known-long run with `--vars '{build_time_limit: "3h"}'`.
