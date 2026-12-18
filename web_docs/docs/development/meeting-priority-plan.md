---
sidebar_position: 34
title: Which meetings we read first
description: The plan for ranking 2026 meetings by decision and controversy with free checks, then Jev, then a full speaker read, with the count, speed, days and cost of each step.
---

# Which meetings we read first

Plan, 2026-12-16 ([#4199](https://github.com/getcommunityone/open-navigator/issues/4199)). The owner asked for it: use
Jev and other cheap checks to profile the meetings, and put meetings with a decision and controversy first.

## The sum that decides everything

We list about 498,000 recordings. A full read, the only step that says who spoke and which side they took, covers about
400 meetings a day on the free Gemini keys (398 on 2026-12-16). All of them would take more than 3 years. So the list
has to shrink before that step, and it has to run best first.

## The steps

| Step | Meetings | Who does it | Time | Cost |
|---|---|---|---|---|
| 1. 2026 meetings with text | 68,133 | already held | done | free |
| 2. Keep the 8 active topics (32,589 from cities, towns and counties, 2,800 from school boards) | 35,389 | code | minutes | free |
| 3. Rank by controversy, at most 3 per place and topic | about 3,300 | code | about 2 hours | free |
| 4. Was something decided? | top 10,000 of the ranking | Jev, from the text | to be measured | about 7 US dollars |
| 5. Full read: who spoke, which side | about 3,300, best first | Gemini, free keys; meetings with Open Publica speaker numbers skip the audio step | up to 8 days | free |

Step 5 comes after the 937 meetings already waiting in the free run, about 2 to 3 days. Those 937 are put in ranked
order too.

Step 4 needs the owner's yes, and waits for January: Jev has passed its December limit (26.53 of 20 US dollars). Steps 1,
2, 3 and 5 don't wait for it.

## What the test showed

580 meetings that were already read in full are the answer key. In 75 of them, people spoke both for and against the same
question. The free score counts three things in the text: the longest run of topic words, how often residents' words of
worry or opposition fall near the topic, and how often someone says they oppose something.

| Reading only the top of the free ranking | Finds this share of the two-sided meetings |
|---|---|
| top 10% | 40% |
| top 20% | 69% |
| top 30% | 75% |
| top 50% | 87% |

How well each check sorts the meetings (0.5 is a coin flip, 1.0 is perfect), on the 258 meetings that Jev has also read:

| Check | People took both sides | A vote on the topic |
|---|---|---|
| Free score | 0.82 | 0.74 |
| Jev, "was the item acted on" | 0.73 | 0.84 |
| Both together | 0.83 | 0.81 |

- **Controversy: use the free score.** Jev adds almost nothing.
- **Decisions: use Jev.** It is clearly better than word counts.
- **Who spoke, and which side: neither.** That stays with the full read
  ([what Jev is trusted for](./jev-what-it-is-trusted-for.md)).

**Limits of the test.** The 580 meetings had been picked because they looked promising, so a random meeting will have two
sides less often. The order should carry over; the percentages may not. A quiet meeting with a big decision ranks low on
controversy, which is why step 4 exists.

## School boards

Not banned; the ranking decides. School boards rarely talk about the 8 topics: of 493 sampled school board meetings, 7
scored above the cut. At that rate about 40 of the 2,800 get a full read, so a ban would save almost nothing and would
drop the few that matter. Residents who speak at a school board are still never named
([people in meetings](./people-claim-and-privacy.md)).

## Meetings that already have speaker numbers

About 17,000 Open Publica transcripts number each voice (speaker 1, speaker 2). On 26 meetings read both ways, those
numbers kept speakers apart about as well as Gemini did (0.835 against 0.815 on the same measure). What they lack is
the name and the role, which is text work, so these meetings don't need the audio read
([#2968](https://github.com/getcommunityone/open-navigator/issues/2968)).

## Meetings without audio, and meetings without text

- **Text but no audio:** steps 1 to 4 need only the text. Step 5 reads the recording from its link, so nothing has to be
  downloaded first.
- **No text:** Jev can't read these. 36,079 of the 59,192 YouTube recordings we list for 2026 have none, and 10,778 of
  those are school districts. They need captions first, and get their own plan. They are not ranked as "quiet".

## Downloading audio

Not in bulk. On 2026-12-16 YouTube refused the download after 14 meetings in 2 hours
([#4149](https://github.com/getcommunityone/open-navigator/issues/4149)). The full read gives speakers without a stored
file. Audio is downloaded only for a ranked meeting that needs it, for example when the full read can't tell the speakers
apart. The archive.org run already going (2026 data center meetings) finishes in about a day and a half and is left to end.

## Checks along the way

1. Read the top 100. Record here how many had two sides and how many had a decision.
2. If fewer than 1 in 4 had either, stop and fix the score before reading more.
3. Repeat after every 500. Stop when a batch finds too little to be worth the day it takes.
