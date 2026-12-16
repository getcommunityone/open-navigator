---
title: Open Publica comments on a topic's own questions
description: How residents' comments in Open Publica's meeting summaries are read against a topic's for-or-against questions, with the privacy rules, checks and cost limits (#3933).
---

# Open Publica comments on a topic's own questions

Issue: [#3933](https://github.com/getcommunityone/open-navigator/issues/3933).

## Why

A question shows on a topic map only once a resident took a side on it (#3400). The Entertainment topic had none:
re-reading 20 Alabama meetings found officials and staff on its questions, and no resident.

Open Publica's meeting summaries already record what residents said ([Votes and public comments from Open Publica
summaries](./openpublica-votes-and-comments.md)), but the side stored there is about whatever was on the agenda. A
resident asking to turn pickleball courts back into tennis courts is `for` there, and against our question, "spend
public money to build pickleball courts or convert other courts to pickleball". So each comment is read again, against
the topic's own questions.

## What it does

`python -m llm.claude.openpublica_question_side` sends Claude Haiku 5.5 each comment once, with every question of the
topic. Today that is Entertainment only (`COMMENT_PATTERNS` holds the words that pick a topic's comments).

For each question it answers `for`, `against`, `mixed` (the comment covers speakers on different sides) or `none`, and
copies the words of the comment that show it.

| Check in code | What happens |
|---|---|
| A side with no evidence, or words that aren't in the comment | The side becomes `none` |
| The speaker isn't a resident (an official, staff, an applicant or their agent, or unclear) | The side becomes `none` |
| An answer that breaks the format | Not stored; the next run asks again |

The evidence is the summary's wording, not the speaker's. It must never be shown as a quote.

## Privacy

The same rules as the Jev reading of these comments:

- The speaker's name and street addresses are replaced before sending.
- A comment that may involve a student or a minor is never sent.
- School board meetings are left out.
- The prompt forbids naming anyone or inferring a sensitive trait.

## Running it

```bash
python -m llm.claude.openpublica_question_side --topic entertainment --dry-run     # free: counts and prices
LLM_BUDGET_USD_OPENPUBLICA_QUESTION_SIDE=1 \
  python -m llm.claude.openpublica_question_side --topic entertainment --max-usd 1  # paid: needs the owner's yes
```

- It sends nothing unless the run fits the [LLM spending budget](./llm-spending-budget.md), the month's limit for the
  model included.
- `--max-usd` is a hard stop: it stops before a call whose worst case could pass it.
- Answers are saved as they arrive, so a stopped run resumes with the same command and pays nothing twice.

## The table

`bronze.bronze_openpublica_comment_question_side`: one row per comment, question and prompt version.
Primary key (`openpublica_meeting_comment_id`, `proposition_slug`, `prompt_version`). Columns: `model`, `speaker_kind`,
`side`, `evidence`, `classified_at`.

A changed prompt, answer format or check gets a new `PROMPT_VERSION`, and the comments are read again.

## From the answers to the map

- `openpublica_comment_question_side` (gold): one row per comment and question, with no name, comment text or evidence.
  It leaves out meetings we read in full, school boards and videos that aren't a government meeting, so no meeting
  counts twice.
- `topic_place_reading` counts those sides at each question's row and at the topic's `all` row. `speakers_source` says
  whether a row's counts come from our own reads, Open Publica or both.
- `GET /api/topics/{topic}/question-readings` gives `includes_openpublica` per area and in total. Where it is true, the
  ⓘ next to the numbers and the map's headline credits Open Publica and says AI read its summaries, not the recordings.
- These sides have no quote to show, so a place with only Open Publica sides shows counts and no quotes.

**The counts are comments, not people.** Each comment counts as one person. A summary sometimes puts several speakers in
one comment, so the number of residents can be higher than shown.

## The first run (2026-12-15)

The owner approved a $1 cap. It read 1,105 comments from 2026 meetings for about $0.33. One answer broke the format and
was not kept.

| Question | For | Against | Both |
|---|---|---|---|
| Ballpark, stadium, arena or sports complex | 74 | 64 | 5 |
| Pickleball courts | 51 | 39 | 4 |
| Concerts, festivals or an event venue | 102 | 22 | 1 |

The first prompt got 7 of 10 sides right on 20 comments, so it was rewritten (`op-question-side-v2`) before the full run.

**Hand check of 60 random sides:** 49 clearly right, 6 debatable, 5 that shouldn't count, and none the wrong way round.
The weak spots:

- private projects with no public money in them
- general praise for how a town spends money
- comments about a festival's date, not its cost
- one comment covering several speakers
- "a smaller arena", counted as for

## Where it stands

- **Done:** the read, the hand check, the table, the counts and the credit on the page, on the local site.
- **Not on the live site:** the new rows reach it only when the owner publishes the data.
- **No sides in Alabama:** none of the comments we counted there took a side on these questions, so its Question menu stays
  hidden.
