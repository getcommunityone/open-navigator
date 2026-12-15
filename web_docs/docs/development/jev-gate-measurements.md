---
sidebar_position: 60
title: Jev gate measurements
description: The measured gate tables from the Alabama topic unit readings — what Jev may do (topic screening) and may not do (public role or side) on topics whose gates did not fully pass.
---

# Jev gate measurements — decision record

**Issues:** [#3111](https://github.com/getcommunityone/open-navigator/issues/3111),
[#3016](https://github.com/getcommunityone/open-navigator/issues/3016),
[#3029](https://github.com/getcommunityone/open-navigator/issues/3029)  
**Status:** decision record (2026-12-14)

PRs [#3016](https://github.com/getcommunityone/open-navigator/issues/3016) and
[#3029](https://github.com/getcommunityone/open-navigator/issues/3029) were closed as superseded before
merging. The only copy of the gate measurements they carried was in their branches; this page preserves
them so the evidence is not lost.

## What the gates decide

Jev is a classifier used for **topic screening only** (the owner's 2026-12-10 rule). It answers whether a
passage is about the topic. It does **not** determine who is a public speaker, who is an official, or which
side a person takes — unless the topic's side gate passes for that unit kind.

Two gates are measured per topic, unit kind, question version and model:

| Gate | Passes when | If it fails |
|---|---|---|
| **Kind gate** | Role: Jev agreed with labels on ≥ 85% of ≥ 5 compared units. Side: ≥ 85% of ≥ 3, no for/against swap | That kind's role is unknown, or its side is not published |
| **Topic gate — speech units** | Jev agreed with labels on ≥ 85% of ≥ 20 compared speech units | No comment is counted for the topic; no speech unit confirms a meeting |
| **Topic gate — windows** | Jev agreed with labels on ≥ 85% of ≥ 10 compared windows | No window confirms a meeting; a meeting counts only when a speech unit confirms it |

A unit below its gate is never used; a meeting it touched stays "unclear", not "not the topic".

## On-topic gate measurements (Alabama, 2026-12)

Labels were drawn at random across unit kinds (seed `seed3025`; seed `seed3025w` for windows). They were made
by an AI before any Jev call and have not been reviewed by a person (`labels_reviewed = false`;
see [#3026](https://github.com/getcommunityone/open-navigator/issues/3026) for the human-review plan).

### Speech units (needs ≥ 85% of ≥ 20)

| Topic | Jev agreed | % | Passes |
|---|---|---|---|
| Data centers | 43 of 43 | 100% | ✅ |
| Short-term rentals | 47 of 47 | 100% | ✅ |
| Flock and license plate readers | 43 of 43 | 100% | ✅ |
| Homelessness and shelters | 24 of 24 | 100% | ✅ |
| Traffic safety | 37 of 37 | 100% | ✅ |
| Access to health care | 33 of 33 | 100% | ✅ |
| Jobs and workforce | 36 of 36 | 100% | ✅ |

All seven topics pass the speech-unit topic gate; meetings are counted for every topic.

### Windows (needs ≥ 85% of ≥ 10)

| Topic | Jev agreed | % | Passes |
|---|---|---|---|
| Data centers | 28 of 28 | 100% | ✅ |
| Short-term rentals | 27 of 27 | 100% | ✅ |
| Flock and license plate readers | 11 of 11 | 100% | ✅ |
| Homelessness and shelters | 18 of 19 | 95% | ✅ |
| Traffic safety | 20 of 21 | 95% | ✅ |
| Access to health care | 13 of 13 | 100% | ✅ |
| Jobs and workforce | 23 of 23 | 100% | ✅ |

All seven topics pass the window topic gate. The two misses are windows Jev called on-topic that the labels
did not. For health care, 13 of 35 labelled windows were compared (units between 0.2 and 0.8, or labelled
"unsure", are not compared).

## Kind gate measurements (public comments, Alabama, 2026-12)

Who spoke and which side, on **comments** (one comment from the comment splitter — the kind most public
comments come from):

| Topic | Role (≥ 85% of ≥ 5) | Side (≥ 85% of ≥ 3, no swap) | Sides published |
|---|---|---|---|
| Short-term rentals | 16 of 16 (100%) | 12 of 12 (100%) | ✅ Yes |
| Flock and license plate readers | 17 of 17 (100%) | 16 of 18 (89%) | ✅ Yes |
| Traffic safety | 18 of 19 (95%) | 8 of 9 (89%) | ✅ Yes |
| Homelessness and shelters | 14 of 14 (100%) | 10 of 12 (83%) | ❌ No: below 85% |
| Access to health care | 12 of 12 (100%) | 4 of 5 (80%) | ❌ No: below 85% |
| Jobs and workforce | 14 of 14 (100%) | None compared | ❌ No: not measured |
| Data centers | (measured in #3006) | (measured in #3006) | ✅ Yes |

No for/against swap was found on any topic.

Where the side gate did not pass, public comments are still counted toward the meeting count, but no side is
published. Those topics (homelessness, health care, jobs) show meeting counts on the map, never For/Against
bars.

**Other unit kinds — speaker turns:**

- Open Publica speaker turn passes its role gate for short-term rentals, license plate readers (and its side
  gate, 4 of 4), homelessness and jobs.
- YouTube speaker turn passes its role gate for health care only (13 of 14).
- Where a kind's role gate did not pass, its units count as passages with no known speaker.

## What this allows — and what it does not

| Allowed | Not allowed (gate did not pass or rule prohibits) |
|---|---|
| Count meetings where a topic came up (all 7 topics) | Publish For/Against bars for homelessness, health care, or jobs public comments |
| Confirm a meeting via a window (all 7 topics) | Infer who is public vs official where the role gate did not pass |
| Publish For/Against for short-term rentals, license plate readers, traffic safety | Use Jev to determine a speaker's identity, sensitive traits, or any fact beyond the topic and side |
| Count public comments where the side gate passed | Use Jev as a primary measure for a contested question before a human reviews the labels (#3026) |

The 2026-12-10 rule: Jev is kept for **topic screening only**, and only on an axis that passes a check
against full reads. It may screen meetings but it does not define the product's claim about what people said.

## Sample sizes and held-back units

Labels drawn per topic for speech units: 60 at random across five kinds. Long units (> 2,000 characters)
were re-labelled from the full text before any Jev call.

Additional windows labelled (seed `seed3025w`): 30 per topic except license plate readers (10, only 15
windows exist) and data centers (30 extra).

Units held back as possibly a minor's words — never sent, never counted:

| Topic | Units held back |
|---|---|
| Jobs and workforce | 187 |
| Short-term rentals | 73 |
| Traffic safety | 61 |
| Homelessness and shelters | 54 |
| Access to health care | 22 |
| Flock and license plate readers | 1 |

Of these, 164 are windows: until the review of this work, a window was the one unit kind that skipped the
minor check, and none had been sent.

## Coverage as of this measurement (Alabama)

| Topic | Meetings read | Topic came up | Unclear | Places | Public comments |
|---|---|---|---|---|---|
| Data centers | (from #3006) | 146 | — | 20 | (see #3006) |
| Flock and license plate readers | 42 | 31 | 11 | 10 | 22 |
| Short-term rentals | 189 | 122 | 59 | 14 | 43 |
| Access to health care | 282 | 88 | 148 | 23 | 2 |
| Homelessness and shelters | 475 | 177 | 225 | 24 | 7 |
| Traffic safety | 554 | 325 | 205 | 47 | 18 |
| Jobs and workforce | 955 | 216 | 348 | 41 | 4 |

"Unclear" is large by design: a meeting is unclear when no unit reached 0.8 and not every unit was at 0.2
or below. It is never guessed. Most meetings are confirmed by a window alone — that is why windows have
their own gate (see topic-unit-readings.md for per-topic window/speech-unit breakdown).

## Related pages

- [Topic unit readings](./topic-unit-readings.md) — full context for the Alabama six-topic build (from
  branch `feat/3025-al-topic-unit-readings`, closed as superseded).
- [Data center unit readings](./data-center-unit-readings.md) — the original data center gate measurements.
- [Trend measures](./trend-measures.md) — how the site uses topic shares, and coverage requirements.
