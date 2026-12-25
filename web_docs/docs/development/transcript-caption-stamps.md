---
title: Caption stamps in transcripts
description: LocalView transcripts carried a time stamp on every caption line, which split names and phrases in two. How the text is cleaned, and how rows built before the fix are rewritten.
---

# Caption stamps in transcripts

LocalView's version 27 captions (#2500) put a time stamp at the start of every line of some transcripts:

```text
[0:04:18] sponsors approves a dental
[0:04:20] provider service agreement between the
```

Our loader stored the text as it came, and everything that reads transcripts read the stamps as words. "Dental provider
service agreement" matched nothing here. On December 17, 2026, 72,387 of 246,447 LocalView transcripts had stamps, and no
other source did. In a sample of 284 of them, 22% of the uses of "public hearing" were missed (#4305).

## The rule

- **Bronze keeps the source text**, stamps included. They are the only timing these transcripts have.
- **Everything after bronze reads clean text.** The dbt macro `strip_inline_timestamps()` and the Python helper
  `core_lib.text.strip_inline_timestamps()` apply one rule, and a test keeps them the same. New code that reads
  `bronze_event_youtube_transcript.raw_text` directly must use one of them.
- Only a transcript that opens with stamps (in its first 256 characters) is touched. Ordinary times, such as
  "7:30 p.m." or "[7:30 p.m.]", stay.
- `llm.gemini.transcript_db` turns the stamps into timed segments, so a reading can cite the second.

## Rewriting rows built before the fix

`events_text_search` and `event_documents` are incremental, so old rows keep their stamps until they are read again. This is
off by default. Prefer the package CLI, which counts remaining rows, runs **one** bounded batch, times it, and prints the
big-jobs arithmetic (AGENTS.md) before anyone loops overnight:

```bash
# Remaining counts only (safe; no writes)
python -m ingestion.youtube.strip_caption_stamps

# One timed batch (default 200). Prints days left at that rate; exits 2 if the rest would take >3 days.
python -m ingestion.youtube.strip_caption_stamps --apply --batch 200 --speaker-intros

# Plan without running dbt (assumed seconds per batch)
python -m ingestion.youtube.strip_caption_stamps --assume-seconds 120 --batch 2000
```

Or call dbt through the one-build lock, from `dbt_project/` of the main checkout (the guard runs dbt in the current
folder):

```bash
cd dbt_project
../.venv/bin/python -m hosting.dbt_guard -- run --select events_text_search event_documents --vars '{strip_timestamps_batch: 2000}'
```

**Rebuild the staging views first.** The strip lives in the model SQL. On 2026-12-19 the live view
`staging.stg_bronze_event_youtube_transcript` still passed bronze text through with the stamps, so a batch wrote the
stamps back. The CLI refuses `--apply` while that view's definition has no stamp rewrite in it. Rebuild
`stg_bronze_event_youtube_transcript`, `stg_event_youtube_transcript__homeless`,
`stg_event_youtube_transcript__data_center` and `int_event_documents__source` before the first batch.

**Measure, then multiply.** On 2026-12-17 the warehouse held 72,387 stamped LocalView transcripts. Time a small batch
first (for example 50–200). If `remaining ÷ batch × seconds_per_batch` is more than three days, do not start a loop —
cut the batch list, raise the batch only after timing holds, or report the sum. The CLI refuses `--apply` with
`--assume-seconds` over that limit unless `--force`, and warns the same way after a timed batch.

*2026-12-19:* after the views were rebuilt, one batch of 200 cleared 200 rows in 2,660.8 s. 72,161 rows remained:
361 further runs, about 266.8 hours (11.12 days), over the three-day limit. A batch of 2,000 then cleared 2,000
rows in 1,710.6 s. 70,161 rows remained: 36 further runs, about 17.1 hours (0.71 days).

**Redo the speaker introductions for the same videos in the same sitting.** `bronze_meeting_speaker_intro` and
`bronze_meeting_official_mention` store a character position in the text, and `meeting_passage_speaker` uses it to say who is
speaking. Cleaning the text moves every position, so an old position could put a quote under the wrong speaker. Pass
`--speaker-intros` on the CLI (or run `python -m ingestion.youtube.speaker_intros --video-id …` for the rewritten
videos) before rebuilding `meeting_passage_speaker`. The extractor follows the text `event_documents` serves at that
moment, stamps or not, so running it before a row is rewritten is safe too.

*2026-12-23:* finished. No served transcript opens with stamps, and `assert_event_documents_no_inline_timestamps` is now an
error, so a stamped transcript stops the build.

## Quotes saved before the clean-up

`topic_transcript_link` cuts each quote once, so 250,063 quotes from 58,741 transcripts still held the stamps after their
transcript was clean (#5193). They no longer matched its words, and 5,586 of them lost their speaker in
`meeting_passage_speaker`. The post-hook `topic_quote_stamp_sync()` takes the stamps out of the saved quotes with the same
rule, on every build of `topic_transcript_link`. In a sample of 1,500 quotes, 3 of 1,890 parts matched the clean transcript
before and 1,886 after. Cutting them all again would have taken about two hours. Rebuild `meeting_passage_speaker` afterwards.
`assert_topic_evidence_no_inline_timestamps` reports any left.

*2026-12-24:* taking a stamp out can join up words the sensitive-topic screen
([Privacy and data ethics](privacy-and-data-ethics.md)) had not seen side by side: "i'm [0:04:20] homeless" passed it when
the quote was cut. 24 of 109,378 saved quotes on the five sensitive topics came to name a speaker's own status this way, and
`assert_topic_transcript_link_no_first_person_status` stopped the nightly build. `topic_quote_screen_sync()` now runs last
on every build and screens every saved quote on those topics as it reads after the clean-up. Such a quote is removed and the
tile shows none. The rule also reads the words around a quote when it is cut; quotes cut from a stamped transcript get that
wider check when the topic tagger scans the transcript again.

## What changes for readers

More meetings match a name, a topic or a phrase, mostly in past years, because that is what LocalView covers. Counts for
those years go up without anyone talking about a topic more, so comparisons stay on the share of recorded meetings
([Trend measures](trend-measures.md)). Topic links change only when the topic tagger scans these transcripts again (#2620): the morning batches
reach the ones not in the scan log by about 2027-01-22.
