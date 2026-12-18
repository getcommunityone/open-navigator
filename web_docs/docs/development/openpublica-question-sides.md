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
topic. There are two paid prompts: Entertainment's, and one for six more launch topics (#4133, see below). Access to
health care was read in an agent session instead. `COMMENT_PATTERNS` holds the words that pick a topic's comments.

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

### Without a paid run (#4029)

```bash
python -m llm.claude.openpublica_question_side --topic access-to-health-care --export comments.jsonl
python -m llm.claude.openpublica_question_side --topic access-to-health-care --answers answers.jsonl \
  --model "claude-opus-5-5 (agent session)"
```

`--export` writes the same redacted comments. A person or an agent session reads them and writes one JSON object per
line: the comment's `id` and the same fields the paid reply has. `--answers` runs the same checks against the comment in
the warehouse, and stores the answers with `prompt_version` `op-question-side-session-v1` and the `--model` given.

### Data centers: the side on data centers, not on the item (#4040)

Open Publica's own side on a data center comment is the side on the agenda item. On a ban or a moratorium, "for" the
item is against data centers. So `data-centers` is a question-side topic: its comments (those that name a data center,
the same words as dbt's `data_center_regex()`) can be exported and read against its three questions
(`p1-approve-project`, `p2-siting`, `q-incentive`) with `--export` and `--answers`, or with the paid prompt (#4133).

One more check runs on every data center answer: **a yes on a ban, pause or limit is never `for`.** A `for` whose
evidence backs a ban, moratorium, pause, halt, prohibition, restriction, limit, setback or freeze is dropped to `none`,
unless the same words oppose, reject, lift, end or repeal it ("urged the council to lift the ban on data centers" stays
`for`). Backing a ban is read as `against` by the reader, with its quoted words. Tests:
`packages/llm/tests/test_openpublica_question_side_data_centers_4040.py`.

```bash
python -m llm.claude.openpublica_question_side --topic data-centers --export comments.jsonl
python -m llm.claude.openpublica_question_side --topic data-centers --answers answers.jsonl --model "<who read them>"
```

**How the marts count it.** `int_openpublica_comment__data_center_side` turns a comment's stored answers on the three
data-centers questions (newest prompt version per question) into one `side_on_centers`:

- `for` when at least one answer is `for` and none is `against` or `mixed`;
- `against` when at least one answer is `against` and none is `for` or `mixed`;
- no side when the answers disagree, are `mixed` or all `none`, or the speaker isn't a resident.

`data_center_openpublica_comment.side`, the speakers in `data_center_meeting_position` and the comment counts in
`data_center_meeting_lean` use that side through the macro `openpublica_side_on_centers`. A comment read with no side
keeps only an "asked a question" or "concerns only" reading of the item, never the item's for or against. A comment
not read yet keeps the item's side, as before, so nothing changes until answers are stored. The rule is pinned by the
dbt unit test `openpublica_data_center_side_agrees_across_questions`.

**Decision (cloud worker 3, 2026-12-16):** all three questions count toward the side, because each one's "for" is for
the data center (approve it, build it here, give it a tax break); a comment for the project but against the tax break
has no side.

The comments were read on 2026-12-16 (#4133, see below).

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

## Access to health care (2026-12-15, #4029)

Claude Opus 5.5 read 542 comments from 2026 meetings in an agent session, at no API cost. Every side passed the evidence
check. `speaker_kind` was judged only where a side was taken, so most rows with no side say `unclear`.

| Question | For | Against | Both |
|---|---|---|---|
| Fluoridate drinking water | 1 | 8 | 1 |
| Allow an addiction treatment or recovery facility here | 13 | 7 | 2 |
| Syringe services, naloxone, harm reduction | 18 | 8 | 1 |
| Public money to keep hospitals open | 9 | 0 | 1 |
| Send clinicians to crisis calls | 51 | 0 | 0 |

How the close calls were read:

- A worry, or a complaint about one sober living home, is no side. Opposing a site, or asking to move a clinic, is
  against it there.
- Asking for a private hospital or a maternity ward to stay open is no side unless public money or a public hospital
  is in it.
- Co-responders (a clinician with an officer) count as for sending clinicians: the question says "instead of or
  alongside police".

**The fluoride count looks more one-sided than the rooms were.** A comment counts once however many people it covers. The
one "for" comment summarises over 30 speakers, and the one "both" covers 19 speakers for fluoride and one against. The
comments "against" are mostly single speakers.

So where Open Publica comments are in the counts, the headline gives the counts and says some of them sum up many
speakers. It never says "hardly anyone disagreed" or "most residents" from them (`headlineText` in `questionReads.ts`).

After leaving out meetings already read in full, the local map counts sides in 10 meetings on fluoride, 18 on treatment
sites, 25 on harm reduction, 8 on hospitals and 41 on crisis calls.

No second reader has checked these answers.

## Six more launch topics (2026-12-16, #4133)

**How a comment gets its topic.** By words in the comment (`COMMENT_PATTERNS`). Nothing else we hold can do it: Open
Publica's `topics` are broad subjects for a whole meeting ("Zoning and Land Use"), and our Jev scan of these comments
stored only a side on the agenda item. Claude then answers "none" when the comment isn't about the question.

**The prompt.** `TOPIC_NOTES` says what each question's "for" and "against" look like, which matters where "for" means
for a limit or a ban. It has its own version, `op-question-side-v4`, so Entertainment's answers stay valid. A pilot of
169 comments (`v3`, $0.05) came first. One more check in code: a yes on a ban or a pause is never "for" license plate
cameras or an industrial project.

**The run.** The owner approved at most $6 in total. It read 11,159 comments from 2026 meetings for $3.52, the pilot
not included. 38 answers broke the format, and a retry of some of them is in both figures.

| Question | For | Against | Both |
|---|---|---|---|
| Data centers: approve the named project | 30 | 393 | 10 |
| Data centers: allow one here | 102 | 1296 | 40 |
| Data centers: give a tax break | 2 | 68 | 0 |
| Homelessness: approve the shelter or housing site | 166 | 60 | 9 |
| Homelessness: clear camps or ban camping | 84 | 242 | 15 |
| Homelessness: spend more public money | 677 | 23 | 7 |
| Jobs: prevailing wage, local hiring or a labor agreement | 124 | 7 | 2 |
| Jobs: allow a warehouse or plant here | 14 | 111 | 5 |
| Jobs: approve a tax abatement | 37 | 177 | 5 |
| License plate readers: limits on the data | 138 | 1 | 1 |
| License plate readers: buy or keep the cameras | 135 | 1147 | 46 |
| Short-term rentals: approve the permit | 14 | 36 | 10 |
| Short-term rentals: restrict them | 181 | 105 | 25 |
| Traffic safety: lower a speed limit | 110 | 9 | 1 |
| Traffic safety: speed or red-light cameras | 48 | 29 | 1 |
| Traffic safety: fix a dangerous road | 160 | 10 | 0 |
| Traffic safety: take a lane or parking | 213 | 95 | 11 |
| Traffic safety: stop signs, speed humps or a street closure | 332 | 38 | 0 |

These are stored answers, after the hand corrections below. The map counts fewer: it leaves out meetings already read in
full, and comments with no place.

**Hand check.** Claude Opus 5.5 checked these in an agent session. No person has reviewed them yet.

| Sample | Right | Debatable | Wrong | Wrong way round |
|---|---|---|---|---|
| 60 sides at random | 54 | 4 | 2 | 0 |
| 103 sides, the same number from every side of every question | 77 | 13 | 13 | 1 |

The second sample gives rare answers as much weight as common ones, so it shows where mistakes gather. All 75 answers in
six rare groups were then read, and the clear errors found in either step were corrected: 32 comments, stored with
`--answers` as `op-question-side-session-v1`. The main mistakes were:

- opposing a *cut* to homeless services read as opposing the spending (4 comments);
- wanting license plate cameras gone read as opposing limits on their data (7 comments);
- a comment with many speakers read as "mixed" when they disagreed about something else.

**Data centers on the topic map.** The topic's total (`'all'` in `topic_place_reading`) counts only
`data_center_openpublica_comment.side`, so a comment whose answers disagree has no side there either (#4040). 49 comments
are left out that way. Each question's own row still shows them.

**What the counts can't say.** People who come to speak are often against something, and a summary may put many of them
in one comment. A count of comments against is not a share of residents.

## Where it stands

- **Done:** the read, the hand check, the table, the counts and the credit on the page, on the local site.
- **Not on the live site:** the new rows reach it only when the owner publishes the data.
- **No sides in Alabama:** none of the comments we counted there took a side on these questions, so its Question menu stays
  hidden.
