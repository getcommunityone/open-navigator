---
title: Meeting digest
description: One cheap Claude Haiku read of every text transcript, for summaries, decisions, topics and the best for and against statements (#3556).
sidebar_label: Meeting digest
---

# Meeting digest (#3556)

## What it is

`python -m llm.claude.meeting_digest` reads each meeting transcript we already hold as text (`public.event_documents`,
`document_type = 'transcript'`) once, with Claude Haiku 5.5 through the Message Batches API. One request per meeting
returns:

1. a plain summary of at most 80 words and the decisions (title, outcome `passed`, `failed`, `tabled` or `unknown`, and
   the vote when it was said);
2. whether it is a public meeting, and the body as heard;
3. every curated topic (all 68 in `curated_topics.csv`) the meeting substantively discusses: the broad gate, so the
   meeting is never paid for twice when the active topics grow (owner rule, "pay once", #3099);
4. for each question of the 8 active topics (`pass2_question.csv`) that the meeting discusses, up to 2 FOR and 2 AGAINST
   statements, each with a verbatim quote, the speaker, the speaker's role and a reason from the one reason list, `question_reason.csv`
   ([Side reasons](side-reasons.md), #3566);
5. (prompt file version 2, #3595) on each statement, the speaker's `cause` (what they say causes the problem, or what
   the policy will cause) and `moral_evaluation` (their judgment, in their direction): steps 2 and 3 of a frame
   ([Frame analysis](frame-analysis.md)), one short plain sentence each, empty when the speaker gave none.

## Why

The owner's launch goal (2026-12-14) is search, summaries and light analysis for 200,000-300,000 meetings, and a card
for every city like the competitor's: a heat map, "where it is moving" (the latest meetings), and the best FOR and
AGAINST statement per topic with speaker and place. We add the common reasons grouped per side ("Why people opposed:
privacy (12), hacking risk (5)").

Before this job only about 68,000 meetings had a summary (OpenPublica's 64,581 and 3,634 meeting headlines), and quotes
for and against existed only for the ~600 meetings with a full Gemini audio read. The Gemini read stays for the ~1,500
map meetings whose resident sides are checked; this job covers the rest from text.

## Cost

Prices are the batch rates in `packages/llm/src/llm/usage/prices.yaml` for `claude-haiku-5-5`: $0.05 per million input
tokens, $0.25 per million output tokens, cache reads $0.005 and cache writes $0.0625 (half the live rates, for prompts
of 100,000 tokens or fewer).

**Prompt version 2 (#3595, 14 December 2026).** Adding the cause and moral evaluation grew the system prompt and schema
from 9,577 to 9,914 tokens, and the projection now assumes 1,200 output tokens per meeting until answers are measured
(1,000 before). `estimate` (free) gives, before and after:

| | Version 1 | Version 2 |
|---|---|---|
| 500 meetings (the pilot): likely, cap basis, worst case | $0.70, $0.97, $1.36 | $0.72, $1.01, $1.37 |
| 230,000 meetings: likely, cap basis, worst case | $298.83, $425.49, $603.51 | $310.72, $441.83, $608.35 |
| Per meeting, likely and cap basis | $0.00130, $0.00185 | $0.00135, $0.00192 |

No meeting was read under version 1, so nothing is paid twice. The table below is the first measurement, of version 1.

Measured with `estimate` on 2026-12-14 (token counts from `messages.count_tokens`, which is free):

| | |
|---|---|
| Transcripts with no summary yet | 290,314 |
| Characters per token on our transcripts | 3.12 to 3.38 (3.22 on a 30-meeting sample) |
| System prompt and schema | 8,964 tokens, cached |
| The newest 230,000 of them, likely cost | about $302 (system prompt read from the cache, 1,000 output tokens each) |
| The same, on the cap basis | about $420 (every system prompt priced as a cache write) |
| The same, worst case | about $598 (every answer at the 4,096-token output cap) |

Most of the cost is the transcripts themselves (about 4.7 billion tokens for 230,000 meetings), so a $250 cap covers
about 133,000 meetings on the cap basis. Once 50 answers of a prompt version are collected, `submit` prices the
output at their measured mean (when it is above `--output-tokens`) and the system prompt at the measured share of cache
reads less 10 points, so the cap stretches to what the run really costs.

**The cap.** `submit --cap-usd` is a hard stop. Before each batch it adds up what this prompt version has already cost
(collected rows in `bronze.bronze_meeting_digest`), what its uncollected batches are projected to cost, and this batch's
projection, and refuses to send a batch that would pass the cap. A run stopped by the cap exits with code 2. Real cost
is in `cost_usd` on each row, from the answer's own usage; `collect` also logs Claude spend month-to-date from the usage
log (`llm.usage`, stage `meeting_digest`, `api_mode=batch`).

**Long transcripts.** A transcript longer than 90,000 tokens is cut to its first 90,000 tokens at a word break; the
request says so and the row is marked `truncated`. Cutting is cheaper than splitting it into several requests (each
would re-send the system prompt and need its answers merged) and keeps every call under the 100,000-token price tier.
About 0.2 percent of transcripts are that long (787 over 65,000 words).

## Request settings

From the Claude API docs (Python SDK `batches.md`, models and prompt caching pages):

- model `claude-haiku-5-5`, `max_tokens` 4,096;
- thinking off (`thinking: {"type": "disabled"}`, which Haiku 5.5 accepts at effort `high` or below) and
  `output_config.effort` `low`: a digest needs no reasoning, and Haiku bills thinking as output;
- structured output, `output_config.format` with a JSON schema (enums for outcomes, topics, questions, sides, roles and
  reasons). Lengths and counts can't be in the schema, so code enforces them;
- the system prompt is one block with `cache_control` (the cached prefix every request shares);
- batches of at most 10,000 requests and about 200 MB each.

The prompt is `prompts/meeting_digest.md` (versioned in git). The topic, question and reason lists are filled in from
the seeds at run time. The prompt version is `digest-v<N>-<hash>`, the hash of the model, the filled-in prompt and the
schema, so editing the prompt or a seed (a new reason list, a new topic) starts a new version. Override it with
`--prompt-version` to keep one.

## Checks on every answer

Code checks each answer before it is stored (`clean_digest`):

- It must match the schema; otherwise the row is stored as `invalid` with no digest.
- Every quote must be a verbatim substring of the transcript after whitespace is collapsed, curly quotes and long dashes
  are made plain and case is folded. A quote that isn't, or is over 280 characters or under 4 words, is dropped.
- A quote holding a house number before a street name, an email or a phone number is dropped.
- Off-topic and passing mentions get no statements (the prompt's rule; only substantive discussion counts).
- At most 2 statements per question and side are kept; a reason not on that question's list for that side becomes
  `other`.
- (#3595) A statement dropped for its quote takes its cause and moral evaluation with it. An empty one is stored as
  null, and one holding a bracket (a `[name]` mark) is dropped and counted in `frame_text_dropped` (the same rule as
  the side reasons, `frame_text`). Each is cut to 20 words.
- `start_seconds` is found from the caption timestamps when the transcript has them (YouTube captions); otherwise it is
  null.
- Counts of everything the checks changed are kept in the row's `checks`.

## Privacy

AGENTS.md, "Privacy and data ethics":

- Officials and staff keep their role and name as heard ("Mayor Jane Smith").
- Anyone else is stored as "First L." (first name and last initial) or "a resident". A title and surname ("Mr. Smith")
  or a lone name becomes "a resident". Code applies this whatever the model wrote.
- A statement whose speaker is a child or student is dropped, and the prompt forbids quoting anyone about their own
  illness, disability, immigration status or criminal record.
- The summary names no member of the public.
- Quotes stay in gold. Before any of this is served, the quote allowlist rule of `meeting_reading_side`
  (`macros/meeting_reading_name_filter.sql`) must be applied to them. The marts are not in the public publish list.

## Tables

| Table | Grain | Keys |
|---|---|---|
| `bronze.bronze_meeting_digest_batch` | one submitted batch | PK `batch_id` |
| `bronze.bronze_meeting_digest` | one answer per meeting and prompt version | PK `(event_document_id, prompt_version)` |
| seed `question_reason` → `topic_question_reason` | one reason per question and side (shared with [side reasons](side-reasons.md)) | PK `reason_id` |
| `staging.stg_meeting_digest` | one ok digest per meeting and prompt version; `is_latest` marks the newest | |
| `staging.stg_meeting_digest_statement` | one statement per digest and ordinal | |
| `gold.meeting_digest` | one meeting (the newest ok digest) | PK `event_document_id`; FK to `event_documents` |
| `gold.meeting_digest_statement` | one statement of that digest, with `cause` and `moral_evaluation` (#3595, gold only) | PK `meeting_digest_statement_id`; FK to `meeting_digest` and `(topic_id, proposition_slug)` to `topic_question` |

Bronze statuses: `ok`, `invalid`, `refused`, `max_tokens`, `no_transcript` (billed, never re-sent under the same
prompt version) and `errored`, `expired`, `canceled` (not billed; the next `submit` sends them again).

**One reason list (changed 14 Dec 2026, #3566).** The digest reads the site's one reason list,
`dbt_project/seeds/question_reason.csv`, the same list the side reasons tagger uses: active rows (no `retired_on`) in
`display_order`, plus `other` for every question and side. The nine questions where the public argued both ways have the
curated lists; the other 14 questions keep the digest's starter reasons, moved into that file with a family and their
description as the include rule. The old `argument_reason.csv` is no longer read and its seed is disabled. Changing the
list changes the system prompt, so the prompt version hash changes with it and earlier digests stay under their own
version.

## How to run

Run from the main checkout (it reads `OPEN_NAVIGATOR_DATABASE_URL`, the local warehouse; never Neon or Lakebase). Only
`submit` spends money, and only when a person runs it with the owner's yes for that run.

```bash
# Create the bronze tables (CREATE IF NOT EXISTS only)
python -m llm.claude.meeting_digest ensure-tables

# Free: project the cost of the next 500 meetings (count_tokens on a 20-meeting sample)
python -m llm.claude.meeting_digest estimate --limit 500

# Plan and price the pilot, send nothing
python -m llm.claude.meeting_digest submit --limit 500 --cap-usd 2 --dry-run

# The pilot (paid): 500 meetings, about $1
python -m llm.claude.meeting_digest submit --limit 500 --cap-usd 2

# Store the answers (batches usually end within an hour; this waits and looks again every 5 minutes)
python -m llm.claude.meeting_digest collect --poll-seconds 300

# Rebuild the marts
dbt run --select stg_meeting_digest stg_meeting_digest_statement meeting_digest meeting_digest_statement

# The full run, after the owner has judged the pilot cards (the cap counts the pilot's cost too)
python -m llm.claude.meeting_digest estimate --limit 230000
python -m llm.claude.meeting_digest submit --limit 230000 --cap-usd 250
```

Selection options: `--since YYYY-MM-DD`, `--state GA`, `--include-summarized` (also meetings that already have a
summary). The order is newest year first (2026, then 2025 ...), within a year the meetings that touch an active topic
first (`topic_transcript_link`), then newest first. A meeting already answered under this prompt version, or waiting in
a batch not yet collected, is never selected again.

Related: [Meeting reading tables](meeting-reading-tables.md) (the full Gemini read), [Transcript analysis
cost](transcript-analysis-cost.md).
