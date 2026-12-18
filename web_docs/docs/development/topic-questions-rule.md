---
title: Topic questions rule
description: A topic question must be one that people in our meetings take both sides on, and it names both sides in plain words.
sidebar_label: Topic questions rule
---

# Topic questions rule

Owner issue: [#3346](https://github.com/getcommunityone/open-navigator/issues/3346).

## The rule

- A topic question must be something people in our meetings take both sides on.
- Each question names its two sides in plain words, for example "For building it here" and "Against building it here". These replace For and
  Against on the page.
- Both names are data, not copy in the page. They live in `SIDE_LABELS` in `llm.gemini.audio_extract`, travel in the
  `pass2_question` seed as `for_label` and `against_label`, and are served by `topic_question`.
- A test fails when a question has no pair of distinct side names.

## How a question is chosen

The evidence is the public and official sides per question in `gold.meeting_reading_side`. The table is in
[#3346](https://github.com/getcommunityone/open-navigator/issues/3346). A question that one side held alone is
replaced. Questions on the same axis are merged. A contested subject with no reads yet is kept.

The set is 26 questions across the 8 Tier 1 topics. Slugs that were kept have the same text as before, so their
stored reads stay valid.

## How the reads count sides

Both reading passes carry one rule. Indirect opposition is against the phrase: "not in our neighborhood", "put it
somewhere else", "we already have too many", or asking for a different place or a smaller version. A resident only
asking for something, with no one opposing, is still for. The sides pass is `pass2-v3`.

## What the page shows

The home topic map draws one question at a time, from the meetings read (#3346).

- **Side names.** Where one question is shown, the speaker rows, the headline and the map key use that question's
  `for_label` and `against_label` ("For building it here", "Against building it here"). The colours stay as `propositionColor.ts` sets them
  (teal for the question's yes, red for its no; a restrict question swaps them). Where a label is missing, as under All
  questions or in an old response, the words stay For and Against.
- **Divided.** An area where the public took both sides is drawn in a third colour, the plum of `BOX_COLORS.neutral`
  (`DIVIDED_COLOR` in `readingKey.ts`), and the key names it "Divided" only where it is drawn. Divided means a meeting
  where people spoke both ways, or one meeting only for and another only against, in the same area. An area where one side
  spoke keeps that side's colour. An area with no sides keeps the light-to-dark shading by its share of recorded meetings.
  **2026-12-15 (owner, #3747): Divided is counted on residents, not meetings.** An area is Divided only when the smaller
  side is at least 30% (`DIVIDED_FLOOR`) of the residents who took a side (`public_speakers_for`, `public_speakers_against`)
  and at least 5 residents took a side (`DIVIDED_MIN_RESIDENTS`). Reason: Texas was drawn Divided with 14 residents against
  and 1 for, because 1 of its 3 meetings had a resident for it (1 of 3 meetings, 1 of 15 residents). Below 5 residents with
  the smaller side at 30% or more (1 for, 1 against) the area shows no side: grey, and the headline says it is too few to
  say. Below 5 residents with a clear larger side (1 and 3) it keeps that side, light. Where a side is not clear from the
  meetings (both-way meetings only), the residents' majority gives it. Where both people counts are missing or sum to 0
  (an old response), the meeting counts decide, with the 30% line and no 5-resident minimum. One function
  (`disagreementShare` and `readingDivided` in `readingKey.ts`) decides this for the map, the county map, the headline, the
  popup and the ⓘ. Before this, the line was 20% of the meetings.
- **The headline.** It takes the meetings in the scope where the public took a side. When the smaller side, counting a
  meeting where people spoke both ways on each side, is under 20% of the residents who took a side (of those meetings where residents were not counted), it says "Hardly anyone disagreed
  about the question in the meetings we read in Alabama." instead of "Most were for it: 15 of 15", and adds the two counts of residents, larger first, so a reader sees which way they agreed. From 20% up to 30% it names the larger side and gives both counts ("On the question, most residents spoke against it in the meetings we read in [place]", then the two counts). At 30% or more it says
  "In the 30 meetings we read in Alabama, residents who spoke were divided on the question: 5 meetings against building it here, 3 both, 1 for building it here." (#4566: never a verdict for the place, and the number of meetings read is given) Below 5 such meetings it says the
  count and that it is too few to say. With none it keeps the "took no side" line. The counts and the 20% and 30% lines are behind
  the headline's ⓘ. The API opens on the question where the public split most (`default_reason` `most_divided`).
- **The Question menu (#3400).** It lists only the questions where residents took a side (for, against or both) in the
  scope (nation, state or county map), from `sided_by_question` in `GET /api/topics/{topic}/question-readings`
  (`{slug: resident-sided meetings in scope}`). A question with none leaves the menu. With none in scope the menu doesn't
  show, and the map keeps to the AGENTS.md topic-map rule for a topic where the public took no side (meetings shading, no
  green or red). An explicit `?question=` with no side still opens and stays in the menu, so the link stays valid. An API
  without the field lists every question, as before.
- **No row of zeros (#3400).** Where meetings were read and no resident took a side on the question, the left column's
  resident and meeting rows are one plain line, "Residents took no side on this topic in the meetings we read here.",
  with the counts behind the ⓘ.

## Removed questions

The stored reads for a removed question stay in bronze. They leave the page, because the topic question list no longer
holds them, until a re-read. A re-read costs money and waits for the owner.
