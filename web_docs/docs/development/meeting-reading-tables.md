---
title: Meeting reading tables
description: The Claude Pass 2 meeting reads in the warehouse, how to load them and what each table holds (#3076).
sidebar_label: Meeting reading tables
---

# Meeting reading tables (#3076)

Pass 2 (`python -m llm.gemini.audio_extract analyze`, #3042) reads a stored transcript on Claude and writes
`data/cache/gemini_audio/<video_id>/pass2-v1-<stamp>-report.json`. These tables put those reads in the warehouse so the
home maps and topic pages can use them. Plan: [topic sentiment and diarization](topic-sentiment-diarization-plan.md)
section 7.

## Load

```bash
python -m llm.claude.load_pass2 --dry-run          # count only
python -m llm.claude.load_pass2                    # dev target: OPEN_NAVIGATOR_DATABASE_URL or NEON_DATABASE_URL_DEV; --database-url overrides
python -m llm.claude.load_pass2 --dir <cache dir> --include-failed
```

It only loads: reports whose code checks passed (all of them with `--include-failed`) and the transcript turns, numbered
T1, T2 ... exactly as Pass 2 numbered them. A rerun upserts onto the same keys. Names stay whole in bronze; privacy is
applied in dbt where data is served. Then build only the new models:

```bash
cd dbt_project && dbt build --profiles-dir . --select stg_meeting_pass2 stg_meeting_pass2_turn meeting_reading meeting_reading_vote meeting_reading_side topic_place_reading
```

## Tables

| Table | Grain | Primary key |
| --- | --- | --- |
| `bronze.bronze_meeting_pass2` | one report | `(video_id, prompt_version, run_at)` |
| `bronze.bronze_meeting_pass2_turn` | one transcript turn | `(video_id, transcript_id, turn_id)` |
| `meeting_reading` | newest passed read of a meeting | `(video_id, prompt_version)` |
| `meeting_reading_vote` | an item the body voted on | `(video_id, item_id)` |
| `meeting_reading_side` | a speaker's side on a sub-question | `meeting_reading_side_id` = md5(video_id, slug, turn_id, speaker_label) |
| `topic_place_reading` | topic, sub-question (or `all`), government | `topic_place_reading_id` |
| `topic_question` | a sub-question Pass 2 asks, under its topic (#3077) | `(topic_id, proposition_slug)` |

Every mart row carries `video_id` and `video_url` (the source recording) and `loaded_at` (freshness), plus `state_code`
and `state`. Foreign keys: to `meeting_reading`, `civicsearch_topic` and `jurisdictions`.

## Privacy and what `public` shows

- A turn Pass 2 flagged (possible minor or student, a speaker's own illness or personal case) is dropped from
  `meeting_reading_side`. Only for, against and asked-question sides are kept.
- `speaker_display` is a roster official's full name only when the heard surname matches exactly one current
  `person_government` row of the meeting's own government. Otherwise "First L.", or null (a title and surname gives null).
- The `public` views are `meeting_reading`, `meeting_reading_vote`, `meeting_reading_side` and `topic_place_reading`.
  `public.meeting_reading_side` has **no raw quote**. It serves `quote_served`, the name-filtered quote (#3085), and
  `quote_name_filter` (`kept`, `cut`, `held_back`, `official`). The raw `quote` stays in gold.
- **The name filter is an allowlist** (dbt macro `dbt_project/macros/meeting_reading_name_filter.sql`, run inside the
  `meeting_reading_side` model; officials from the `person_government` roster, heard names from
  `int_meeting_reading_heard_name`). Earlier rounds tried to recognise names by pattern, and every review found another
  shape that slipped past (surname-like place words, given names that are also months, states or directions). #3115 now
  decides the other way: a quote is served only when everything capitalised in it is provably safe, so a name nobody
  imagined cannot leak. Privacy wins over completeness: a held-back quote is a lost quote, a served name is a leak.
  - **Official and staff** speakers: contact details removed, and a resident the chair called by name is cut to
    "First L.". Since #3162 the same allowlist runs over the quote too, with the meeting's roster names
    (`person_government`) and the names heard on official and staff turns added, so a resident's full name the transcript
    never heard as a speaker name ("Thank you, [full name], for coming") is no longer served. A quote that passes is
    `official`; one that does not is `held_back` with `quote_served` null.
  - **Everyone else**: email, phone and street addresses are removed, then the quote is `kept` only if every capitalised
    word is safe. Safe means: (a) the word "I" and its contractions; (b) a word that opens a sentence (or the quote)
    and is followed by a lower-case word (not a comma or a capital); (c) a word on the allowlist, built in SQL from our
    own data: the names of governments in the meeting's state (`jurisdictions` rows with `is_government`, not census county
    divisions or other places, #3162), every US state name, the words of the
    meeting's body and place, and the short civic list `mr_civic_words()` in the macro file (City, County, Council,
    Planning, Zoning, Mayor, Chairman, Police, Data, Center, Amazon, Google, Meta, Microsoft, Flock, Airbnb ... and a few
    discourse words such as Yes, Thank, We); (d) a run of capitalised words needs EVERY word on the allowlist and a LOCAL proof that it is a place or
    body (#3162). Dashes (including en and em), digits, brackets, slashes, ampersands and quotation marks end a run, like
    a comma. Then either the whole run is a government or state name of the state, a phrase in `mr_civic_phrases()`
    ("Alabama Power") or sits inside the meeting's body text; or it holds a proof word from `mr_run_proof_words()` and
    the words left once the civic words are taken out are together one whole government name or sit inside the body text
    ("Tuscaloosa City Council" leaves "tuscaloosa", a government, and passes; "Margaret Allen District" leaves "margaret
    allen" and is held back). A street-type proof word (`mr_street_proof_words()`: Street, Road, Avenue ...) never clears
    a leftover word, so "Margaret Street" is held back. Titles (Mayor, Chairman) prove nothing. "Jane Montgomery" fails
    (Jane), and so does "Virginia Washington" (two state names, no proof).
  - Otherwise `quote_served` is null and `quote_name_filter` is `held_back` (the side is still counted).
  - `cut` remains only for a quote where a name the transcript heard was first shortened to "First L."; the shortening is
    optional and is never the guard (what is left must still pass the allowlist).
  - Known gaps, by design of the rule: a lone capitalised word that opens a sentence before a lower-case word is served
    ("Pruitt said it was fine"), a lone allowlisted word is served even if it is also a given name (a state, county or
    town name such as "Georgia" or "Marion"), and a lower-case name is not caught (transcripts are cased). Held-back cost:
    place names outside the state's governments and the civic list ("First Baptist Church", "Central Park") hold a
    quote back. Tracked in #3116.
  Flagged sides never reach it. Tests: `assert_meeting_reading_name_filter_fixtures` (every leak shape the reviews of #3115 found,
  the run-proof and separator probes of #3162, official-quote cases, plus plain civic quotes that must stay kept; the strings live in the test, never served, and run against the real
  Alabama allowlist), `assert_meeting_reading_side_no_heard_private_name`,
  `assert_meeting_reading_side_held_back_has_no_quote`.
- They are classified `NON_SERVING` for Neon and Lakebase: nothing is published until the owner decides.

## Place and coverage

The place is the government the recording is attached to (`meeting_video_jurisdiction`), keyed as `topic_place_meeting`
keys the topic maps: `jurisdiction_id`, with `geoid`, `county_name`, `latitude` and `longitude`. A county has its geoid;
a city is placed in its county on the map by point in polygon. A read meeting with no attached government is left out
of `topic_place_reading` (20 of the 60 loaded on 2026-12-10).

`meetings_read` counts the meetings read at the place that are ON the topic (#3157): a read meeting that
`topic_transcript_link` ties to the topic, or whose Pass 2 reading found a side or a vote on it (so a meeting the keyword
linker missed still counts). It is not every meeting read at the government. `meetings_discussed` is
`topic_place_meeting.meetings` plus the read meetings only Pass 2 found, and never less than `meetings_read`; a dbt test
(`topic_place_reading_meetings_read_lte_found`) asserts `meetings_read <= meetings_discussed` on every row;
`recorded_meetings` is all recorded meetings there; `meets_floor` is 20 recorded and 3 discussed. The counts belong to one
load and are not a period: do not rank or compare them as raw counts (CLAUDE.md, "Trends Are Shares").
Votes are on the `all` row only. Where an item has two votes, the earlier one is kept.

Rows exist only for topics Pass 2 asks questions about (`topic_question`). A vote on an item of any other topic is
dropped from `topic_place_reading`, so it can't make a row whose `meetings_read` reads as measured when nothing was
asked: before #3167, 12 votes under Local taxation (no questions) made 4 `all` rows in Alabama. A dbt `relationships`
test asserts every `topic_id` is in `topic_question.topic_id`. The votes stay in `meeting_reading_vote`.

## Which topic a question belongs to (#3077)

`topic_question` lists the sub-questions Pass 2 asks for the 7 Tier 1 topics, in order: Homelessness and shelters 5,
Traffic safety 4, Access to health care 4, Jobs and workforce 4, Data centers 3, License plate readers 3, Short-term
rentals 3. It is built from the seed `dbt_project/seeds/pass2_question.csv`, which
`python -m llm.claude.question_seed --write` writes from `tier1_subquestions()` in `llm.gemini.audio_extract`; the
seed's test (`packages/llm/tests/test_question_seed.py`) fails when the registry changes and the seed doesn't.

A question can carry another topic's prefix: `local-taxation.abatement` is asked under Jobs and workforce, and
`water-fluoridation.p1-fluoridate` under Access to health care. `topic_place_reading` files each side under the topic
the question is asked under (from `topic_question`), so a topic's `all` row covers every question its menu lists. Every
Tier 1 topic has `all` rows where its meetings were read, with or without a side.

## Home map endpoint (#3077)

`GET /api/topics/{topic}/question-readings?state=&question=` (`api/routes/topic_question_readings.py`) serves the home
topic map's Comments layer and its Question menu:

- `questions`: the topic's questions from `topic_question` (`slug`, `label`).
- `question`: the asked slug or `all`; with none asked, the question where the public took a side in the most meetings
  in scope (`default_reason` `most_sides`), else `all` (`no_sides`). A slug from another topic is a 422.
- `areas`: one row per county of `state` (a county government under its geoid, a city or town under the county
  `jurisdiction_county_crosswalk` gives it), or one row per state without `state`. Each has `meetings_read`,
  `meetings_found` (from `topic_place_meeting`, or `topic_place_reading.meetings_discussed` where the meetings were
  read, so read is never more than found), `public_for`, `public_against`, `public_both` (meetings), speaker counts,
  the governments read, and up to 5 served quotes from `meeting_reading_side` with `start_seconds`.
- `totals`, `unplaced` (governments with no county), `sides_comparable` (false under `all`: the questions point
  different ways, so nothing is coloured), `loaded_at`.

It never reads Jev. While the tables are only local, a serving copy without them returns `available: false`.

## Free gate before the paid read (#3099)

`python -m llm.gemini.audio_extract gate --meetings <ids.json> --out <rows.json>` scores each meeting for free from the
topic links, the timed captions and the stored Jev topic screens, and writes `read` or `skip` with a reason,
`keyword_hits`, `minutes_with_hits`, `substantive_minutes` and a `priority`. `batch --gate` reads only the `read`
meetings, most substantive first, and logs the skipped ones. A substantive meeting is always read whole.

Measured on the 60 meetings already read (truth: their Pass 2 report has an item, side or vote on a Tier 1 topic), the
captions cannot tell a passing mention from a short agenda item: a vote on a data center item can be one phrase hit, and
7 of the 60 meetings with no content also have 1 to 4 hits. So the default skips nothing the captions show (0 of 60,
0 of 292 unread Alabama meetings). `--max-skip-hits N` loosens it; at 1 hit it skips 6 of 60 and loses 3 meetings with
sides or votes, at 2 it skips 10 and loses 4. On the 292 unread Alabama meetings (285 caption hours) the same limits skip 0, 60 (52.8 caption hours) and 118 (100.7 hours); the 60-meeting loss rate says those skips would lose real content too, so they stay off. The Jev screen only rescues toward `read`; it does not separate them.

## Haiku caption screen after the free gate (#3140)

`python -m llm.claude.topic_screen --meetings <ids.json> --out <rows.json> --cap-usd <x>` reads each meeting's stored
captions (`bronze.bronze_event_youtube_transcript.segments`, one line per about 30 seconds) once on Haiku 5.5. For each
Tier 1 topic it says whether the meeting has an agenda item, hearing, vote, public comment or sustained discussion on it,
and backs each yes with a quoted caption line and its timestamp; code checks the quote is in the captions and takes the
timestamp from where it finds it. `decision` is `read` when any topic is yes, else `skip`. It errs toward `read`: no
captions, captions too long to send, an unusable reply, or a yes whose quote is not in the captions all give `read`.

How the two screens combine: the free gate comes first and costs nothing, but it reads everything by default (a
passing mention and a one-line vote look alike in phrase hits). The Haiku screen is the one that skips. Run it on the
meetings the free gate keeps, and send only its `read` rows to `audio_extract batch`. A Haiku read costs about
a tenth of a cent to a cent and a half a meeting, against about $0.08 for a Gemini transcript. The cap is enforced like
`audio_extract`: the worst case of each call is reserved on disk and checked against `--cap-usd` before it is sent, the
spend goes to `record_llm_call`, and the instructions are a cached prefix. The cap covers the listed meetings in total:
what earlier runs paid for them (saved rows) or may have paid (a reservation left by a crash) counts first, and an
attempt with no usage is counted at its worst case. A saved row is reused on a rerun for free. A call the API refused
(not billed) is not saved, so a rerun screens that meeting. A failed call, or a yes on a topic id the code doesn't
know, gives `read`, never `skip`.

Measured on the 60 meetings already read (truth: their Pass 2 report has an item, side or vote on a Tier 1 topic; 50 have
content, 46 of them sides or votes): it flagged all 50 (recall 100%, including all 46 with sides or votes). It skipped 3
of 60 (5%), all of them meetings with no Tier 1 content (3 of the 10 such meetings). The prompt leans toward `read`, so
the skip rate is low by design. Cost was $0.149 for the 60 ($0.0025 a meeting). Five of the 60 have no stored captions
and are `read` without a call.

### Name filter counts, local warehouse (#3162)

| `quote_name_filter` | before | after |
|---|---|---|
| kept | 101 | 100 |
| held_back | 13 | 43 |
| official | 199 | 170 |
| cut | 0 | 0 |

The 29 official quotes now held back carry a capitalised street, place or organisation name off the allowlist, or a name
that is neither on the roster nor heard as an official speaker. One resident quote moved from kept to held back.
