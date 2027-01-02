---
sidebar_position: 38
title: Who spoke up about data centers
description: The rule for which public comments and which votes count as being about a data center item, what the rule misses, the two marts and the endpoint that serve the counts, and how to build them.
---

# Who spoke up about data centers

[Issue #930](https://github.com/getcommunityone/open-navigator/issues/930) puts five figures at the top of the
[data stories](../guides/data-stories.md) hub and gives the Data Center Story a "Who spoke up" screen: how many public
speakers spoke for a data center item, how many spoke against, how many asked a question, and the votes for and against
where a tally was recorded. This page is the rule for what counts, and what the rule misses.

## In short

- A public comment counts only when it is **about the data center item**. A comment on another item of the same meeting never counts.
- "About the data center item" means one of four things, all checked with the same data center words the rest of the site uses ([#932](https://github.com/getcommunityone/open-navigator/issues/932) added two).
- Votes count only for decisions that are about a data center **and** recorded both a yes and a no count.
- A figure with no data behind it is null in the table and the API, and reads "not recorded" on the page. It is never zero.
- Speaker figures are the exception ([#1059](https://github.com/getcommunityone/open-navigator/issues/1059)). When meetings in scope were reviewed but none had a public speaker on a data center item, the page shows **0** and says so, for example "The 40 meetings reviewed in Georgia had no public speaker on a data center item." Only a place with no reviewed meeting reads "not recorded".

## The rule for a public comment

`public_comment` has one row per meeting, public speaker and item, with the speaker's stance. A row counts when any of
these holds. The table keeps the first that applies, in this order, in `match_basis`.

| `match_basis` | The comment counts when |
| --- | --- |
| `data_center_decision` | It is linked to a decision (`public_comment.event_decision_id`) whose `headline` or `decision_statement` says a data center word |
| `data_center_item` | It is on an uncontested (consent) item (`event_uncontested_item`, matched on the meeting and `item_id`) whose `headline` says a data center word |
| `own_words` | The speaker's own quoted words (`stance_evidence`) or the comment's `summary` says a data center word |
| `same_item` | Another public speaker on the **same item of the same meeting** says a data center word in their own quoted words (`stance_evidence`, not the summary). The item is about a data center even though its headline names it another way |

`same_item` is what catches an item like Casa Grande's "Phoenix Mart PAD major amendment (DSA 2600139)": the headline never
says "data center", but one speaker on it says "The data centers need to go away". The ten other speakers on that item ("We
ask that you deny this PAD", "Is there a way that the applicants can address the diesel generators?") are about the same
project, so they count. It needs an `item_id`, so general public comment (no item) never counts because of another speaker.

"A data center word" is the one definition in `dbt_project/macros/data_center_terms.sql` (`data_center_regex`): "data
center", "data centre", "datacenter", "datacentre", "hyperscale" and "hyperscaler", matched on word boundaries, so "metadata
center" is no match. `data_center_meeting_mention`, `data_center_project_mention` and `decision_company_mention` use the same
macro. There is no second definition.

Being made in a meeting where a data center came up is **not** enough. A meeting can discuss a data center for three minutes
and a park budget for an hour; the speakers on the park budget are not data center speakers.

### Each speaker once per meeting

A speaker who has several counted rows in one meeting (a comment on the rezoning and another on the water contract) is counted
once. The row that stands for them is the one with a known stance first, then the earliest in the recording, then the lowest
`public_comment_id`. `is_counted` marks it.

### Stance

`stance_bucket` on the served comment is the side on data centers, not the side on the agenda item (#3748). The
extraction's own value is the side on the item. On an item that restricts data centers (the headline says moratorium,
conditional use, regulation, restriction or setback), a for or against is kept only when the speaker's own quote says
that side about a data center. Praise for the tighter rule, or a quote that never names a data center, is null, and the
map card shows no side. A quote that says both is null too. On any other item the extraction's for, against, question
or neutral is kept. The four meeting counts use that same served side. A speaker whose side is unknown (null) is in
none of the four. Unknown is never counted as neutral.

### What the rule misses

Comments that are about a data center and are **not** counted:

- General public comment that never says the words. It has no item, so only `own_words` can catch it, and "Please do not approve this project, our wells are already low" names no data center.
- A comment on an item whose headline and statement name the project some other way ("the Project Sail rezoning") when no speaker on that item says a data center word either.
- Comments from a superseded analysis. When a recording has more than one analysis, `public_comment` keeps only the
  preferred one (`int_preferred_event_analysis`), and `data_center_meeting_position` has one row per preferred
  analysis, so a second model's run never counts the same speakers twice or adds to `meetings_reviewed` (#1992).
- Anything said in a meeting that has no analysis. `public_comment` only holds analysed meetings, so the counts cover fewer meetings than the "meetings where a data center came up" count, which comes from transcripts.

Comments that are counted and are arguably not about the data center:

- A comment on a data center item (by its headline, or through `same_item`) is counted even when the speaker talked about a side issue of that item.
- Through `same_item`, one speaker's passing mention of a data center pulls in every speaker on that item, even when the item itself is about something else. `same_item` reads only the speaker's verbatim quote (`stance_evidence`), never the AI's `summary`, so it takes a speaker's own words to spread.

Rules that were considered and left out:

- Counting a comment because it was spoken during a transcript passage that mentions a data center. A passage is three minutes long, and the next speaker on another subject often falls inside it, so it would count comments that are not about the data center. (The comments' timestamps are also null in the light analyses, so the rule could not be applied.)
- Matching the decision's narrative fields (`competing_views`, `smart_brevity`, `human_element`). Measured in #932: they matched no decision the headline had not already matched.
- A wider vocabulary. Measured in #932 over all comments and decisions: "megawatt", "servers", "substation", "backup generators" and "digital infrastructure" hit more often in meetings where no data center came up than in meetings where one did, so they would add more wrong rows than right ones.

## The rule for a vote

`event_decision.vote_tally` is JSONB with two keys, `yes` and `no`. Either value may be a number, a numeric string or null.
The analysis prompt sets both to null when a decision was made by consensus or without a recorded vote.

- A decision is a **data center decision** when it passes the headline and outcome rule below (on the latest extraction of the recording's preferred analysis in `int_preferred_event_analysis`, matching `data_center_decision`, [#1299](https://github.com/getcommunityone/open-navigator/issues/1299)).
- A decision has a **recorded tally** only when both `yes` and `no` are whole numbers. A tally with a yes count and no "no" count is not used, because writing 0 for the missing side would invent a number.
- `decisions_with_tally` counts those decisions. `votes_for` and `votes_against` are the sums of `yes` and `no` over them, and are null when there are none.

What this misses: votes on uncontested items, and decisions where the extraction did not capture the tally. Uncontested items
are in `event_uncontested_item` since #932, but their `vote` is text as said ("voice vote", "5-0"), not a tally, so they are
not summed into `votes_for` and `votes_against`. When the page was built, the data center decisions the live API returned all had a null `vote_tally`, so in
production the two vote figures may read "not recorded" until tallies are extracted.

## The tables

All three are dbt marts in `gold`, published to `public` by `publish_public_serving`. The two `data_center_*` marts are copied
to Neon. `event_uncontested_item` is not yet (it is `NON_SERVING` in `hosting.neon.sync_public_to_neon` until
[#933](https://github.com/getcommunityone/open-navigator/issues/933) gives it a reader). `event_uncontested_item` is read from `bronze.bronze_uncontested_items_from_ai`, which unpacks `structured_analysis->'uncontested_items'` with the same publishable-analysis filter as the other `bronze_*_from_ai` extractions.

| Model | Grain | Primary key | Foreign keys |
| --- | --- | --- | --- |
| `data_center_meeting_position` | One row per meeting where a data center came up | `data_center_meeting_position_id` | `event_meeting_id` to `event_meeting` |
| `event_uncontested_item` | One row per uncontested (consent) item of a recording's preferred analysis (`int_preferred_event_analysis`, as `event_decision` uses); the sibling of `event_decision`, which holds only contested decisions. An `item_id` the analysis repeated within one meeting keeps its first item only (13 such items on the local warehouse, 24 Nov 2026) | `event_uncontested_item_id` | `event_meeting_id` to `event_meeting` |
| `data_center_public_comment` | One row per counted public comment | `public_comment_id` | `public_comment_id` to `public_comment`, `data_center_meeting_position_id` to `data_center_meeting_position`, `event_meeting_id` to `event_meeting`; `event_decision_id` to `event_decision` as a relationships test |

The rule itself is one intermediate view, `int_data_center__public_comment`. Both marts read it, so the counts and the
quotes can never use different rules.

### The public-comment count: YouTube and Open Publica (#2980)

The story's public-comment count (`caption_comments` in `GET /api/topics/data-centers/caption-facts`) and the map's
comment count per place used to read only `data_center_comment`, the comments we segment from YouTube captions. Since
#2980 they also count `data_center_openpublica_comment`: Open Publica's public comments on a data center item.

- **Which Open Publica comments count:** the same selection `data_center_meeting_position` uses for Open Publica speakers
  (#2904). The comment is not from an official, and the comment or the vote it's linked to says a data center word
  (`data_center_regex`).
- **Counted once:** a meeting whose YouTube recording we read for data centers (a passage in
  `int_data_center_transcript__passage`, the rule the map's meeting set uses, or a `data_center_comment` row) is left out
  of the Open Publica model, so it counts as its YouTube reading. The dbt test
  `assert_data_center_openpublica_comment_counted_once` checks it.
- **No local government matched:** 117 Open Publica comments come from meetings with no `jurisdiction_id`. They count in
  the story's `comments` but not in `governments`, and the map, which counts per government, leaves them out.
- **No names, no text:** the model has no speaker and no comment column. It has no `serving` tag, like
  `openpublica_meeting_comment`. Where it's absent, the API counts YouTube alone and `caption_comments.openpublica` is
  null.
- **Where it's served (#2984):** `publish_public_serving` lists it next to `meeting_openpublica`, so the local
  warehouse gets a `public.data_center_openpublica_comment` view (the API reads `public`). Neon gets an empty table
  (`where false`), as `meeting_openpublica` does (#2190), so the published site counts YouTube alone until the owner
  decides to publish Open Publica.
- **The response:** `caption_comments` gives `comments` (both sources), `governments`, and `youtube` and `openpublica`
  separately. The map's for/against cue counts stay YouTube-only, since Open Publica comments have no stance shape.

On the local warehouse, 9 December 2026: 2,993 YouTube comments plus 3,012 Open Publica comments make 6,005 public
comments at 576 local governments, up from 286. California went from 52 to 522, Texas from 287 to 402, and Georgia
from 250 to 382.

A meeting has a row in `data_center_meeting_position` when its recording has a passage in `data_center_meeting_mention`, or
it has a data center decision, or it has a counted comment. Its columns are `event_meeting_id`, `video_id`, `meeting_date`,
`jurisdiction_name`, `state_code` and `state`, the four speaker counts (`speakers_for`, `speakers_against`,
`speakers_question`, `speakers_neutral`; 0 means the meeting was analysed and no such speaker was found),
`decisions_with_tally`, and `votes_for` and `votes_against` (null when no tally is recorded).

`data_center_public_comment` carries what a quote on the page needs: the speaker's own words (`quote`, verbatim from the
transcript), `speaker_role`, `stance_bucket` (the side on data centers, #3748), `start_seconds`, `start_basis`, `video_url`, the meeting's place and date, and
`decision_headline`, the item the comment is on (a contested decision or an uncontested item). The headline is shown with the quote ("On: ..."), so a quote that
does not itself say "data center" still shows why it is there.

### When in the recording a quote is said

`start_seconds` is where the player opens, and `start_basis` says where that second came from (#1676). The analysis's own
time for the comment (`public_comment.timestamp_start_seconds`) comes first (`start_basis` is `analysis`). When the
analysis gave none, `int_data_center__public_comment_moment` looks for the quote in the meeting's timed captions, with no
fuzzy matching:

1. The quote and the captions are cleaned the same way: lower case, notes in square or angle brackets and apostrophes
   removed, every other run of punctuation or spaces made one space.
2. The cues are joined in order, so a sentence that a caption splits across two cues is still one run of words. The quote's
   words must occur there as consecutive whole words.
3. The quote must occur exactly once in that meeting. The time is the start of the cue that holds the quote's first word
   (`start_basis` is `transcript_match`).
4. Only if the whole quote is not found and has more than 8 words, its first 8 words are tried, under the same exactly
   once rule. A whole quote that is found more than once gets no time; its first words are not tried.
5. A quote of fewer than 4 words is never placed, however often it is said: "Thank you." said once is as likely someone
   else's.
6. Found more than once, or not found, or too short, or the meeting has no timed captions: `start_seconds` and
   `start_basis` stay null, and the story's button reads "Watch the meeting". A wrong moment is worse than none.

A matched time is served only with the recording it was found in: the mart joins it on the same `video_id` its link
uses.

The captions come from the transcript table for every meeting that has public comments, not only the meetings that say
"data center" (`stg_event_youtube_transcript__data_center`). The cue reading is the `timed_transcript_cues` macro, shared
with `int_data_center_transcript__passage`.

Measured on December 4, 2026, in the local warehouse: `data_center_public_comment` has 29 rows, all with a quote and none
with an analysis time, across 5 meetings that all have timed captions. The quote was placed by the whole quote in 25
rows and by its first 8 words in 2 rows; none was found more than once, 2 were not found, and none was too short (the
shortest placed quote has 7 words). After the build, 27 rows have a `start_seconds` (`start_basis` `transcript_match`)
and 2 have none. In a check of the placed rows, each quote sat in the caption text at the matched second.

The served site shows a new time only after the warehouse is next published to the serving database.

`speaker_display_name` (#1036) is the speaker's name as heard in the meeting, shortened to "First L." (for example
"Audra T."), built by the `speaker_display_name` macro from the analysis's `speaker_id`. It is the first name alone when
the slug has more than two name words (a middle name or a place could pass for a surname), and null when only a role was
heard ("resident_2"). The full surname is never shown. The story shows it before the role ("Audra T., resident"), and
the meeting video popup shows the quote and the speaker above the recording.

The served `speaker_id` is an opaque key (#3003), not the analysis's slug: the slug is the full name heard
("john_smith_resident"), and `public` serves a private resident only as "First L.". The key is
`md5(event_meeting_id || '|speaker|' || slug)`, so it is the same for one person's comments in a meeting and differs for
two people with the same "First L." (John Smith and John Stevens). The passage cards count people with
`count(DISTINCT speaker_id)` and show a name only when one person said the quoted words, so two "John S." still count
as two. The slug stays in `int_data_center__public_comment`, which is not served.

`data_center_public_comment` was not in the issue's contract. It was added because the endpoint has to return quotes, the
API may only read `public`, and the rule for which comments count must stay in dbt.

## Decisions on data center items

[#933](https://github.com/getcommunityone/open-navigator/issues/933) lists every decision a meeting took on a data center item. They are the rows of
[`topic_decision`](shared-topic-tables.md) with `topic_id` 100001
([#6119](https://github.com/getcommunityone/open-navigator/issues/6119)):

| Source | `contested` | Counts as a data center decision when |
| --- | --- | --- |
| `event_decision` (debated) | true | its headline names a data center action under the rule below |
| `event_uncontested_item` (taken up without debate: consent agenda, routine vote) | false | it passes the same rule, and no debated data center decision in the same meeting reads like it (see below) |

The decision list and meeting vote totals share `is_data_center_decision` (#945). The headline must name a data center
or hyperscale facility. A statement alone can mention one in passing, so this deliberately misses decisions with a generic
headline. The test skips public comment headings, changes to agenda order, and purchases of IT services such as backup or hosting where the headline
ends with a provider name such as "from Cspire Data Center". It skips outcomes that only record discussion, public
comment, a note or no action. An ordinance, moratorium or rezoning can count even when rejected or tabled.
These filters apply to the two sources above. Public comment attribution and Open Publica votes have separate rules.

- `votes_for` and `votes_against` come only from a debated decision whose tally records both sides as whole numbers (the
  vote rule above).
- An item taken up without debate keeps its vote as said in `vote_text` ("voice vote", "5-0"). It's never turned into
  numbers.
- Only debated decisions have a page, so `decision_url` (`/decisions/:id`) is null for the others.
- "Without debate" is not "passed". Those items include ones that were tabled or recommended for denial, so
  the screen says "taken up without debate" and titles each dot with its recorded `outcome`.
- **One action, two lists.** The analysis sometimes lists the same action both as a debated decision and as an
  uncontested item (Wayne County: "Data Center Ordinance Approved" 5-0 and "Approve Data Center Ordinance" 5-0). An
  uncontested row is dropped when a debated data center decision in the same meeting reads like it: pg_trgm
  `word_similarity` of either headline against the other's headline and outcome is at least 0.4. On 25 Nov 2026 there
  were 3 such pairs. The 2 that were one action scored 0.44-1.00, and the 1 that was two actions ("regulation
  discussion" vs "agenda order changed") scored 0.18-0.30. That's a small sample, so re-check the threshold as the table
  grows.
- Both sources read only the recording's preferred analysis (`int_preferred_event_analysis`).
- `decision_id` (`data_center_decision_id` in the API) is the source row's own id. The foreign key `event_meeting_id` points to
  `event_meeting`.

`GET /api/data-centers/decisions?state=&city=&limit=` returns:
- the scope;
- `counts`: `contested`, `uncontested` and `meetings`, over the whole scope;
- the decisions, newest first.

When the mart isn't loaded, `available` is false and the counts are null. The Data Story's **Decisions** screen draws one
dot per decision in two groups: "Debated" and "Without debate" ([Data stories](../guides/data-stories.md)).

## The endpoint

`GET /api/data-centers/positions?state=&city=&limit=`

- `scope`: the filters applied (national, state or city), as every data center endpoint returns it.
- `available`: false when the table is not in the database yet. Every total is then null.
- `totals`: `meetings` (meetings with at least one counted speaker or one recorded tally), `meetings_reviewed` (all rows in scope), the four speaker counts, `decisions_with_tally`, `votes_for` and `votes_against` (null when `decisions_with_tally` is 0).
- `quotes`: `for`, `against` and `question`, up to `limit` each (default 3, at most 10). Each has `public_comment_id`, `quote`, `speaker_role`, `speaker_display_name`, `jurisdiction_name`, `state_code`, `meeting_date`, `video_url`, `start_seconds`, `jump_url`, `decision_headline` and `match_basis`. Quotes are spread across meetings (one per meeting first), newest meeting first.

`available` and `meetings_reviewed`, and the quote's `jump_url`, `decision_headline` and `match_basis`, are additions to the
issue's contract.

## Build it

The tables do not exist until dbt has built them. Until then the endpoint answers with `available: false` and the page shows
"Who spoke for and against is not loaded yet."

```bash
./scripts/dbt.sh run --select bronze_uncontested_items_from_ai event_uncontested_item public_comment+ data_center_meeting_position data_center_public_comment
./scripts/dbt.sh test --select event_uncontested_item int_data_center__public_comment data_center_meeting_position data_center_public_comment
./scripts/dbt.sh run-operation publish_public_serving
```

The first command also rebuilds `public_comment` and what reads it. If `public_comment` is already current, select only
`int_data_center__public_comment data_center_meeting_position data_center_public_comment` (with `event_uncontested_item` the
first time, since the rule reads it). Every `dbt run` publishes the
`public` views when it ends, so the third command is only needed after a run that failed part-way.

## How it was checked

There was no warehouse where this was written. The three models' Jinja was rendered by hand and run against a throwaway
PostgreSQL 16 cluster holding a handful of made-up test rows: a meeting with speakers on both sides plus speakers on a park
budget and on roads (not counted), a speaker with an unknown stance (in no count), a speaker with two rows (counted once), a
decision with a tally, one without, one with only a yes count (not used), one with string values, a superseded extraction of
a decision, a meeting dated in the future (date null), and "metadata center" (no match). The endpoint's own SQL was then run
against those tables for national, state and city scopes, and with the table dropped. Those rows exist only in that cluster.
`dbt parse` could not be run there (the dbt packages could not be downloaded), so the first `dbt run` is the first real
compile.
