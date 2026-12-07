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

## Next steps

1. **Free:** check a sample of about 10 of the 78 meetings against the official minutes, where the city posts
   them, to see whose outcomes and votes are right.
2. **Paid, needs the owner's yes:** run our full analysis on the 63 light-analysed meetings and repeat this
   comparison, to see whether the full tier closes the gap. Under the
   [GPU and paid compute](https://github.com/getcommunityone/open-navigator/blob/main/AGENTS.md#gpu-and-paid-compute)
   rule it starts only after a cost estimate and the owner's yes.
3. **Paid, needs the owner's yes:** run our own analysis on Open Publica's transcripts for places we don't record,
   graded against their summaries, as the owner decided on #2186. It also needs a cost estimate first.

## Rerunning

The analysis is not materialized. Compile it with
`dbt compile --select compare_openpublica_vs_our_analysis` in `dbt_project/`, then run the compiled SQL with
psql against the local warehouse. The counts change as our analysis and Open Publica's data change.
