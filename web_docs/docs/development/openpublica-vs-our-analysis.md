---
title: Open Publica vs our light analysis
description: A free comparison of Open Publica's meeting summaries with our own light analysis on the 78 meetings both have, and what it means for the paid next step (#2236).
---

# Open Publica vs our light analysis

Measured 2026-12-06 for [#2236](https://github.com/getcommunityone/open-navigator/issues/2236), under story
[#2186](https://github.com/getcommunityone/open-navigator/issues/2186). The owner asked to grade our own analysis
against Open Publica's summaries. This page is the free first look: it compares output both sides already
produced, with no model calls.

- Source data: [Open Publica meetings](../data-sources/openpublica.md).
- What light and full mean: [Batch analysis light vs full](./batch-analysis-light-full-design.md).
- The SQL behind every number here: `dbt_project/analyses/compare_openpublica_vs_our_analysis.sql`.

## Which meetings

Open Publica has 65,231 meetings. Only **78** are the same YouTube video as a meeting in our archive. Almost all
of the rest are places we don't record, so for most of their coverage Open Publica adds meetings we don't have,
rather than a second opinion on meetings we do.

The 78 are narrow:

| | Meetings |
|---|---|
| Tuscaloosa, AL | 68 |
| Mobile, AL | 4 |
| Casper WY, Jersey City NJ, Norman OK, Omaha NE, Post Falls ID and Springdale AR | 1 each |
| Held July to December 2025 | 60 |
| Held January to November 2026 | 18 |

We ran our light analysis on 63 of the 78. The other 15 have decisions in the warehouse but no analysis-tier
record. None of the 78 has our full analysis. Open Publica's transcripts for all 78 are downloaded.

The models behind our side vary. Of the 63 light analyses, 50 used Gemini 2.5 Flash-Lite, 12 used Gemini 2.5
Flash and 1 used DeepSeek Flash.

So this is mostly a test of our light analysis on one city's council and committee meetings, not a broad sample.

## What we measured

For each meeting we counted:

- **Decisions:** our `event_decision` rows, against the bullets under Open Publica's "Key Outcomes" heading (76 of
  the 78 summaries have that heading).
- **Vote tallies:** our decisions that carry a vote count.
- **Summary length:** characters in our `meeting_summary` and in their summary.
- **Public comment:** whether their summary has a public-comment section.

Topics are not compared. Our side tags meetings with a broad list (58 tags on one meeting) and Open Publica uses a
short weighted list (6 on the same meeting). The two lists don't line up closely enough to count matches.

## Results

| | Light analysis (63) | No tier recorded (15) |
|---|---|---|
| Our decisions, total | 140 | 13 |
| Open Publica outcomes, total | 315 | 46 |
| Meetings where we found no decisions | 13 | 8 |
| Meetings where we found fewer than they did | 55 | 12 |
| Meetings where we found more | 5 | 2 |
| Average summary length, ours | 303 characters | 307 characters |
| Average summary length, theirs | 4,926 characters | 4,112 characters |
| Their summary has a public-comment section | 42 | 8 |

**Our light analysis finds fewer than half the outcomes Open Publica lists:** 140 against 315. On 55 of the 63
meetings we found fewer. Every decision we kept has a vote tally.

**The 13 meetings with no decisions were not empty meetings.** They are regular council meetings and finance,
public-projects and planning committee meetings. For 12 of them Open Publica lists between 2 and 7 outcomes. The
13th is a Tuscaloosa committee meeting from October 14, 2025, where their summary describes 13 items considered
but no "Key Outcomes" bullets.

**Our summary is a two-sentence overview; theirs is item by item.** Theirs runs about 16 times longer, with
headed sections for the consent calendar, public comment, discussion items and key outcomes, and a vote count
on each outcome.

A count of outcomes is not a count of correct outcomes. Open Publica's summaries are AI-written too and can be
wrong, and one outcome bullet can bundle several items, such as "various resolutions and ordinances adopted".
These numbers show how much each side reports, not who is right.

## A worked example

Tuscaloosa City Council, April 21, 2026 (our meeting 4310):

- **Both found** a denied beer-and-wine license for a neighborhood market, and three demolition orders for
  condemned houses.
- **Only Open Publica found** two zoning amendments adopted 7–0, the consent agenda adopted 7–0, and a hearing that
  set demolition costs and a lien.
- **The vote on the license differs:** we recorded 6–0 against, and they recorded 0–7. Neither has been checked
  against the transcript or minutes.
- **The business name differs:** we spelled the market's name differently from Open Publica. Both names come from
  machine transcription of speech.

Their summary also names the residents who spoke in public comment, with their home addresses. On our site those
names are shortened to "First L." and the addresses are masked, by the same privacy filter as the rest of the
API. This page does not repeat them.

## What it means

- The light tier is cheap on purpose and misses most routine outcomes: zoning amendments, consent agendas and
  contract approvals. If we want every outcome, the light prompt or the full tier has to change.
- Open Publica's summaries already show those outcomes on our site for these 78 meetings, through the "Also from
  Open Publica" panel. For their other 65,000 meetings, they are the only analysis we have.
- To say who is right rather than who reports more, someone has to check a sample against the transcript or the
  official minutes.

## Checked against the official minutes

Added 2026-12-07 for [#2242](https://github.com/getcommunityone/open-navigator/issues/2242). Tuscaloosa publishes a
synopsis of each meeting, and the warehouse already holds its text (`event_meeting_document`, document type
`minutes`) for 57 of the 78 meetings. We read 10 of them against both sides' outcomes: 6 City Council meetings
and 4 committee meetings (3 Planning and Zoning, 1 Public Projects). They were picked to include meetings where
we found fewer, the same and more than Open Publica. All 10 are light analyses.

| Meeting | In the minutes | Ours | Open Publica |
|---|---|---|---|
| Council, Jul 29, 2025 | About 20 actions | 1 decision, correct | Nearly all, correct |
| Council, Oct 7, 2025 | About 20 actions, one split 4–3 | 1 decision, correct; missed the 4–3 vote | Nearly all, including the 4–3 vote; the other counts say 5–0 where 7 voted; an invented end time |
| Council, Oct 14, 2025 | About 30 actions | 1 decision; outcome right, but called a multi-family rezoning "single-family homes" | All of them, correct |
| Council, Nov 4, 2025 | About 30 actions, three with "no" votes | 4 decisions, outcomes right, the one "no" vote right | Nearly all, grouped; misnamed an appointee |
| Council, Dec 9, 2025 | About 35 actions, one split vote | None | Nearly all; split vote shown as 4–2 where the minutes give 2 "no" of 8 present |
| Council, Mar 10, 2026 | About 20 actions | None | Nearly all, grouped; listed two separate hearings as consent items |
| Planning, Aug 18, 2025 | About 15 items, three split votes | 8 decisions; one outcome reversed (a rezoning "approved 7–0" that was not recommended) and three wrong vote counts | All of them, outcomes right, two vote counts uncertain ("4–5?") |
| Planning, Sep 15, 2025 | About 12 items, all unanimous | 9 decisions, correct | "All unanimous", correct but few details |
| Planning, Nov 17, 2025 | 10 items, two denials, one split plat | 3 decisions, all with correct votes (1–6, 1–6, 6–1) | All 10 items; vote counts reversed, the wrong commissioner named on the split, and the model's own "wait, re-reading" notes left in the summary |
| Public Projects, Dec 9, 2025 | 18 items, all unanimous | 2 decisions, outcomes right; "7–0" on a four-member committee | "All 18 approved", correct; two dollar figures that are not in the minutes |

What it shows:

- **Coverage:** Open Publica recorded nearly every action in 9 of the 10 meetings. We recorded 0 to 9, and found
  nothing in 2 council meetings with more than 20 actions each. We were more detailed only on the Planning meeting
  of September 15.
- **Outcomes:** we found one reversed outcome in our analysis (Planning, August 18, 2025) and none in Open Publica's.
- **Vote counts:** both sides get them wrong, in different ways. Ours were wrong in 2 of the 10 meetings (the
  August 18 Planning meeting and a "7–0" from a four-member committee) and right on the split votes we caught on November 4 and November 17.
  Open Publica's were wrong or reversed in 3 meetings, and right on the one 4–3 council vote.
- **Invented detail:** Open Publica adds things the minutes don't support: an "estimated" end time nearly 4 hours late,
  dollar figures, and the model's own working notes. We saw none of this in our analysis, which says less.
- **Both** garble names heard in speech: street names, a business, an appointee.
- **Both missed** two ordinances on November 4, 2025 that passed with two "no" votes.

So Open Publica is the better record of what a meeting did. Neither side's vote counts can be shown as fact
without checking them against the minutes, and the minutes record "no" votes only, so the minutes are the better
source for votes where we have them.

## What the full analysis would cost

Estimated 2026-12-07 for #2242. Nothing has been run.

**Owner decision, 2026-12-07:** no Gemini for this. Any rerun uses Claude Haiku 5.5 (`claude-haiku-5-5`), the light
tier's default since #871, paid from the Anthropic credit. Rates from `packages/llm/src/llm/usage/prices.yaml`
(read 2026-11-24): $0.10 per million input tokens and $0.50 per million output, half that through the Batch API.

The full tier makes two calls per meeting:

- **Part 1 (the analysis).** Input: the prompt (38,923 characters, about 9,700 tokens) plus the transcript. The 63
  transcripts average 44,232 characters (about 11,000 tokens), and the longest is 168,427 (about 42,000), under the
  100,000-token prompt guard. Output: about 10,000 tokens measured on a four-item test meeting
  (`transcript-analysis-cost.md`); real meetings with 20 or more items will produce more, so we allow 10,000 to
  25,000.
- **Part 2 (the report).** Input: the Part 2 prompt (about 1,300 tokens) plus the Part 1 result. Output: about
  3,000 to 5,000 tokens.

| On Claude Haiku 5.5 | Per meeting | 63 meetings | All 78 |
|---|---|---|---|
| Input tokens | 33,000 to 48,000 | about 2.1 to 3.0 million | about 2.6 to 3.7 million |
| Output tokens | 13,000 to 30,000 | about 0.8 to 1.9 million | about 1.0 to 2.3 million |
| Cost, interactive | $0.01 to $0.02 | **about $0.60 to $1.25** | about $0.80 to $1.55 |
| Cost, Batch API | under $0.01 | about $0.30 to $0.65 | about $0.40 to $0.80 |

The light tier uses a shorter prompt and returns less, so a light rerun costs less than this. These are estimates
from lengths and published rates. The real cost is read from the usage log (`python -m llm.usage.report`) after a
run.

## Next steps

1. **Done:** checked 10 of the 78 meetings against the official minutes, above.
2. **Recommended: run nothing on these 78 for now.** Open Publica's summaries already show on the site for them, and
   where votes matter the city's minutes are the better source than either model.
3. **If wanted, paid, needs the owner's yes:** rerun these 63 meetings on Haiku (about $0.60 to $1.25 for the full
   tier) and repeat the minutes check. Under the
   [GPU and paid compute](https://github.com/getcommunityone/open-navigator/blob/main/AGENTS.md#gpu-and-paid-compute)
   rule it starts only on the owner's yes for that run.
4. **Paid, needs the owner's yes:** run our own analysis on Open Publica's transcripts for places we don't record,
   graded against their summaries, as the owner decided on #2186. It needs its own cost estimate first.

## Open Publica transcripts on the maps

Since #2284, the Open Publica transcripts we've downloaded feed `event_documents`, the transcript corpus that the
free keyword links read (`int_transcript_keyword_topic` → `topic_transcript_link` → the story maps' meeting counts and
Browse counts). Each one is a row with `document_source = 'openpublica'` and `video_id = 'openpublica:<meeting_id>'`.
Its link is the meeting's openpublica.com page, as Open Publica's terms ask. A meeting whose YouTube recording we
already transcribe, or that the crosswalk marks as in our archive, is left out, so no meeting counts twice. No model
reads these transcripts for sides or stances: that analysis is paid and waits for the owner's yes (see above). The
transcript pull is still running; rebuild `event_documents` and its downstream models to pick up the rest.

## Rerunning

The analysis is not materialized. Compile it with
`dbt compile --select compare_openpublica_vs_our_analysis` in `dbt_project/`, then run the compiled SQL with
psql against the local warehouse. The counts change as our analysis and Open Publica's data change.
