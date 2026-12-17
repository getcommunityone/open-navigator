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
off by default. `strip_timestamps_batch` rewrites up to N rows per run:

```bash
dbt run -s events_text_search event_documents --vars '{strip_timestamps_batch: 2000}'
```

**Redo the speaker introductions for the same videos in the same sitting.** `bronze_meeting_speaker_intro` and
`bronze_meeting_official_mention` store a character position in the text, and `meeting_passage_speaker` uses it to say who is
speaking. Cleaning the text moves every position, so an old position could put a quote under the wrong speaker. Run
`python -m ingestion.youtube.speaker_intros` for the rewritten videos before rebuilding `meeting_passage_speaker`. It follows
the text `event_documents` serves at that moment, stamps or not, so running it before a row is rewritten is safe too.

`assert_event_documents_no_inline_timestamps` reports how many are left.

## What changes for readers

More meetings match a name, a topic or a phrase, mostly in past years, because that is what LocalView covers. Counts for
those years go up without anyone talking about a topic more, so comparisons stay on the share of recorded meetings
([Trend measures](trend-measures.md)). Topic links change only when the topic tagger scans these transcripts again (#2620).
