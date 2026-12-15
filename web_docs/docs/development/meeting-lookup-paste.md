---
sidebar_position: 69
title: Meeting lookup from a Google paste
description: How the owner asks Google AI Mode for the top 10 local government meetings per state and topic (one link per topic, questions numbered Q1..Qn), pastes the answer, and how we parse it with code rules, match it to our catalog and queue unread meetings.
---

# Meeting lookup from a Google paste

[#3422](https://github.com/getcommunityone/open-navigator/issues/3422), changed to one link per topic in [#3424](https://github.com/getcommunityone/open-navigator/issues/3424), story READ-3.1. We pick meetings to read with a
transcript keyword gate, which misses short resident comments and meetings with no transcript. The owner asks Google AI
Mode for the top 10 meetings in 2026 where residents argued each Tier 1 question of a topic, one link per topic and state (7 pastes a state, not one per question), pastes the answer, and we
match it to our catalog. It is the same loop as the [Google website lookup](../data-sources/google-website-lookup.md).
No tool fetches Google or any search engine: the owner opens each link, because Google's terms forbid automated
searching.


## Round 2: top 10 with a recording link (#3467)

On 13 December 2026 the owner asked for the top 10 meetings per question instead of the top 5, and the prompt now asks
for a recording link (#3463). An answer counts toward the queue only when its prompt asked for the top 10 (the fallback:
up to 10) with a recording link (`pairs.is_current_round`), so every topic is asked again, Alabama first. Answers to the
older prompts, and the meetings they matched, stay stored and keep counting in the report.

## Register it

From the repository root, once, on the machine that has the local warehouse:

```bash
claude mcp add --scope user meeting-lookup -- "$PWD/.venv/bin/python" -m navigator_mcp.meeting_lookup_admin
.venv/bin/python -m navigator_mcp.meeting_lookup_admin --check
```

`--check` prints the tool names and `OK` when the warehouse answers, or `FAIL` with the reason (no
`OPEN_NAVIGATOR_DATABASE_URL` in `.env`, or the database is down). The server is stdio only, runs on the owner's
machine and writes the local warehouse (`OPEN_NAVIGATOR_DATABASE_URL`). It is not part of the public MCP server.

### From the phone

The phone uses the server through Claude Code Remote Control: the phone drives a Claude Code session running on the
machine, and that session starts the server ([#3432](https://github.com/getcommunityone/open-navigator/issues/3432)).

- **Register with `--scope user` and an absolute path**, as above. Without them (the plain `claude mcp add` the page
  gave before), the server loads only in the folder it was added from, and a relative `.venv/bin/python` does not
  run anywhere else, so a phone session started from another folder has no meeting lookup tools.
- **Start a new session after registering.** A session loads its MCP servers when it starts. Check with `/mcp` in that
  session: `meeting-lookup` should show as connected.
- **Open the Remote Control session, not a new claude.ai chat.** A plain chat in the Claude app runs in the cloud and
  cannot reach a server on your machine. Use the session listed under Code in the app, or the link Claude Code shows
  (Remote Control on: `/remote-control`, or `/config` → "Enable Remote Control for all sessions").
- The prompt asks for short lines, so a select-all copy from Google and a paste into the chat is enough.

## One question at a time (the default)

The per-question prompt names the state's local bodies (`pairs.LOCAL_BODIES`, #3440, #3446), so Google is asked for the
meetings that state holds:

| States | Wording |
|---|---|
| AK | city council or borough assembly |
| LA | city council or parish council |
| AZ, CA, IA, MS, VA, WI | city council or county board of supervisors |
| AR | city council or county quorum court |
| KY | city council or county fiscal court |
| TX | city council or county commissioners court |
| NY | city council or county legislature |
| IL | city council or county board |
| SC, DE | city council or county council |
| HI | county council (no city governments) |
| CT, RI | city council or town council (no county government) |
| MA, VT, NH, ME | city council or select board |
| every other state | city council or county commission |

Google AI Mode often refuses a whole-topic prompt ("no response available", or 0 results), so the MCP walks the owner
through short per-question links, one at a time ([#3438](https://github.com/getcommunityone/open-navigator/issues/3438)):

1. `meeting_lookup_step(state=None)` returns one `item`: `step` (for example "Access to health care, 3 of 5"), `q`,
   `slug`, `question`, `prompt` and `google_url`, plus `left_in_state`. Questions go in topic order; one is done when
   it has an answer or an empty record, or when its whole topic was answered.
2. The owner opens the link and pastes Google's answer. Claude files it with
   `meeting_lookup_submit(state_code, text, proposition_slug=<slug>)`, or with
   `meeting_lookup_empty(state_code, proposition_slug=<slug>)` when Google found none.
3. Claude says what matched, then calls `meeting_lookup_step` again.

`meeting_lookup_set_aside(answer_id, reason)` marks a test or mistaken answer `void`. Nothing is deleted: the answer
and its meetings stay in `bronze`, but it no longer counts as answered, and its meetings leave the status list, the
report, the done list and the queue. Answers 1 and 2 (test pastes from the first night) were set aside this way on
2026-12-13.

## The loop (whole-topic links, for tabs)

1. `meeting_lookup_next(count=5, state=None)` returns up to 20 unanswered (state, topic) items, Alabama first, then
   by state. Each has `state_code`, `topic`, `questions` (`[{q: "Q1", slug, question}]`), the `prompt` and one
   `google_url`. Open them in tabs.
2. The owner pastes each answer, in any order (paste order doesn't matter), with
   `meeting_lookup_submit(state_code, text, topic=...)`. The paste is stored as pasted and parsed at once; matching
   runs on a thread pool (one connection per worker), so the call returns an `answer_id` straight away and several
   submits can run together. `proposition_slug=<question>` instead of `topic` still files an answer to one question
   (the older per-question form).
   If Google returns nothing for a topic link, `meeting_lookup_empty(state_code, topic)` records that and returns one
   shorter link per question (`items`: `q`, `slug`, `question`, `prompt`, `google_url`). Paste each answer with
   `meeting_lookup_submit(state_code, text, proposition_slug=<slug>)`; when Google finds none for a question,
   `meeting_lookup_empty(state_code, topic, proposition_slug=<slug>)` records it as empty. The report shows
   "Google found none" for it, and the topic counts as answered once every question is answered or empty.
3. `meeting_lookup_status(answer_id=None)` shows whether each answer is still matching, and its matched and read counts.
4. `meeting_lookup_report(state_code)` gives each question's found, matched and read counts and the not-found meetings
   (place, body, date, link) for discovery.
5. `meeting_lookup_done(state=None)` ([#3432](https://github.com/getcommunityone/open-navigator/issues/3432)) lists
   the complete (state, topic) items: answered (a topic answer, or per-question answers covering every question) with
   no answer still matching. Each has `state_code`, `topic`, `answer_ids`, `last_pasted_at` and its `found`,
   `matched` and `read` meeting counts. Items still matching are under `in_progress`, items with a failed answer
   under `errors`, and `states` gives `topics_done` of `topics_total` for each state with an answer.
6. `meeting_lookup_queue(state_code)` writes the matched, unread meetings to
   `data/cache/gemini_audio/lookup-<state>-<YYYYMMDD>.json`, the list `python -m llm.gemini.audio_extract batch
   --meetings` reads (`video_id`, `place`, `state`, `date`, `minutes`, `title`). It never starts a run: a paid read
   needs the owner's yes, and 2026 meetings only.
   `minutes` is always a whole number (#3442). A YouTube video with no stored duration takes its length from where its
   timed captions end, rounded down, so no slice runs past the end of the video (the result counts these in
   `length_from_captions`). A video with neither is left out and listed in `skipped_no_length`. The batch itself
   skips a row with no `minutes` as `skipped_no_length` instead of guessing a length.

## The prompt

One link per topic. The prompt is short, because the owner pastes from a phone:

> For each question below, the top 10 local government meetings in 2026 in Alabama where residents argued it. Only
> meetings with a public video recording; the link is the recording (YouTube, Granicus, CivicClerk, Legistar, Swagit or
> the government's own video page), not news or social media. Answer ONLY as lines:
> `Q<n> | place | body | date (YYYY-MM-DD) | recording link`. No other text. Q1: whether to ... Q2: whether to ...

**Why a recording (#3463, 2026-12-13).** The prompt used to ask for "link", any link, and Google returned news stories,
agendas and Facebook posts. Of 92 Alabama meetings Google named, 46 matched no meeting of ours. A meeting Google can
point to a recording of is one we can read. Facebook is not asked for: its terms forbid automated collection, so a
Facebook video can be linked but never transcribed.

The answer lines look like this (Q number, place, body, date, link):

```text
Q1 | Montgomery | City Council | 2026-11-03 | https://example.org/a
Q2 | Autauga County | County Commission | 2026-03-09 | https://example.org/b
```

Questions come from the active Tier 1 list (`llm.gemini.audio_extract.tier1_subquestions()`), grouped by topic in list
order, which fixes each question's Q number. A topic counts as answered for a state when it has a topic answer, or when
every one of its questions has a per-question answer; answered topics are skipped.

The fallback prompt, one per question (looser than the topic prompt, up to 5):

> Up to 10 Alabama city council or county commission meetings in 2026 that debated whether to ... Only meetings with a
> public video recording; the link is the recording (...), not news or social media. One per line:
> `Q<n> | place | body | date (YYYY-MM-DD) | recording link`

## Parsing (code rules, no AI)

`ingestion.meeting_lookup.parser` reads the asked-for pipe lines and also free prose bullets, because Google often
ignores the format. A prose bullet needs a place, a body (City Council, County Commission, Board of Education and so
on) and a date: an ISO date, `December 1, 2026`, `November 2026` or a range such as `October-December 2026`. A date
written next to a body later in the bullet (for example "County Commission (unanimously on December 1, 2026)") wins over
the heading's range. The `Q<n> |` column (or a `Q<n>:` prefix) maps a line to that question's slug. A line without it (an old four-field
line or a prose bullet) keeps the answer's question when the answer has one question, otherwise it is stored with no
question (`proposition_slug` null) and still matched. Anything else, including a bullet with a cut-off start or only a year, is listed as `unparsed`
and never guessed.

## Matching

`ingestion.meeting_lookup.matcher`:

- **Place:** the state's government counties, cities and towns in `public.jurisdictions`, matched on the whole name. A
  body or place that says "County" picks the county, any other body the city or town ("Montgomery" is both).
  `ingestion.news.paste.PlaceIndex` is not used because it drops every name two places share.
  Alaska's names match on their bare name too: "Anchorage municipality", "Nome Census Area" and "Juneau City and
  Borough" are "Anchorage", "Nome" and "Juneau" ([#3440](https://github.com/getcommunityone/open-navigator/issues/3440)).
- **Recording link first (#3463):** when the link is a YouTube video we hold (`bronze.bronze_event_youtube`, else
  `gold.event_documents`), that video is the match (`match_basis = 'video_link'`), when it is the named place's or the
  place is unknown. Otherwise the place-and-date match below runs; if it finds nothing and the link was a recording
  (YouTube or a meeting platform such as Granicus, CivicClerk, Legistar, Swagit), the basis is
  `recording_not_in_catalog` and the link stays on the row for cataloging.
- **Meeting:** `bronze.bronze_event_youtube` for that place, within 3 days of a single date; for a month range, every
  meeting in the range (the newest 10). When a body is given, its distinctive words (council, commission, education)
  must appear in the title. The place's own name doesn't count as one of those words ("Montgomery City Council" needs
  "council", not just "Montgomery"), and a body with no word of its own left needs a meeting word in the title
  (meeting, council, commission, session, hearing, committee, board). Titles about a meeting rather than of it never
  match: recaps, highlights, promos, trailers, interviews, podcasts, press or news conferences and media or press
  briefings (#3436).
- **Flags:** `has_transcript` is a downloaded transcript or a `gold.event_documents` row for the video;
  `already_read` is a `gold.meeting_reading` row.
- **Not found** keeps a reason in `match_basis`: `no_place`, `ambiguous_place`, `no_date`, `no_meeting_in_window`,
  `no_body_match`.

OpenPublica meetings are not matched yet: the join from `bronze.bronze_openpublica_transcript` to a place and date is
not settled.

## Tables (schema `bronze`, local warehouse)

- `bronze_meeting_lookup_answer`: one row per paste. Key `answer_id`. State, `proposition_slug` (the question slug, or
  `topic:<topic_id>` for a per-topic answer), `topic` (the topic id, null for per-question answers), `prompt`,
  `pasted_text`, `pasted_at`, plus `status` (matching, done, error, empty: Google returned nothing, no meeting rows; a topic-wide empty is stored with `proposition_slug` `empty:topic:<topic_id>`), `unparsed` and `error`.
- `bronze_meeting_lookup_meeting`: one row per meeting result. Key `meeting_lookup_id`; `answer_id` references the
  answer. Place, body, date, link, `jurisdiction_id`, `video_id`, `match_basis`, `has_transcript`, `already_read`,
  its own `proposition_slug` (the question the line answered; null when unknown; the report, status and queue group by it), plus the date range end, the catalog title and date. `ensure_tables` creates both and adds the `topic` and `proposition_slug` columns to older tables.

Code: `ingestion.meeting_lookup` (`pairs`, `parser`, `matcher`, `store`, `assistant`, all tested) and
`navigator_mcp.meeting_lookup_admin` (the MCP wrapper).
