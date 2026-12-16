---
pr: 3896
branch: fix/3049-long-transcript-phrase-match
issue: 3049
commit: 8442be6ff
verdict: approve-with-nits
reviewed_at: 2026-12-15
---

# Review of PR #3896 — `fix(dbt): match multi-word phrases past word 16,383 on long transcripts`

**Verdict:** `approve-with-nits`

## Summary
PR #3896 fixes #3049 so `int_transcript_keyword_topic` matches multi-word keyword phrases appearing past PostgreSQL's 16,383-word `tsvector` position cap on long transcripts, without adding a chunked `tsvector` table or extra GIN indexes. It extends `int_topic_phrase` with `q_plain` (`plainto_tsquery`), `is_multi_word`, and `kw_regex`, evaluates `q_plain` only on transcripts with `content_length >= 60000` inside the existing parallel scan (`raw_hit_candidates`), and verifies fallback candidates by detoasting `event_documents.content` once per candidate document (`unnest(array[d.content])`) against `kw_regex`. Regression tests run against live Postgres confirm that a >17,000-word transcript fails raw `phraseto_tsquery` yet links both `"data center"` and hyphenated `"short-term rental"` while rejecting non-adjacent words.

## Blocking Findings
None.

## Should-Fix Findings (addressed in follow-up commit)
1. `dbt_project/models/intermediate/_schema_int_topic_phrase.yml`: Documented the three new columns (`q_plain`, `is_multi_word`, `kw_regex`).
2. `dbt_project/models/intermediate/int_topic_phrase.sql:32`: Escaped the literal backslash in `regexp_replace` replacement text (`'[\\s-]+'`), matching `topic_transcript_link.sql:92`.

## Nits
1. `dbt_project/models/marts/topic_transcript_link.sql:92` (pre-existing, outside diff): `kw_regex` uses `\s+` rather than `[\s-]+`; curated topics with hyphenated variants already list both forms in `keyword_stats`, so no mismatch today.
2. `tests/db/test_long_transcript_phrase_match_3049.py`: Could optionally add a regex-metacharacter keyword case.
