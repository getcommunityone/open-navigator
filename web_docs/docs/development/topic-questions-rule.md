---
title: Topic questions rule
description: A topic question must be one that people in our meetings take both sides on, and it names both sides in plain words.
sidebar_label: Topic questions rule
---

# Topic questions rule

Owner issue: [#3346](https://github.com/getcommunityone/open-navigator/issues/3346).

## The rule

- A topic question must be something people in our meetings take both sides on.
- Each question names its two sides in plain words, for example "Wants it here" and "Not here". These replace For and
  Against on the page.
- Both names are data, not copy in the page. They live in `SIDE_LABELS` in `llm.gemini.audio_extract`, travel in the
  `pass2_question` seed as `for_label` and `against_label`, and are served by `topic_question`.
- A test fails when a question has no pair of distinct side names.

## How a question is chosen

The evidence is the public and official sides per question in `gold.meeting_reading_side`. The table is in
[#3346](https://github.com/getcommunityone/open-navigator/issues/3346). A question that one side held alone is
replaced. Questions on the same axis are merged. A contested subject with no reads yet is kept.

The set is 21 questions across the 7 Tier 1 topics. Slugs that were kept have the same text as before, so their
stored reads stay valid.

## How the reads count sides

Both reading passes carry one rule. Indirect opposition is against the phrase: "not in our neighborhood", "put it
somewhere else", "we already have too many", or asking for a different place or a smaller version. A resident only
asking for something, with no one opposing, is still for. The sides pass is `pass2-v3`.

## What the page shows

When the smaller side is under 20% of the speakers on a question, the page says "Hardly anyone disagreed". This is
built in a later step of #3346.

## Removed questions

The stored reads for a removed question stay in bronze. They leave the page, because the topic question list no longer
holds them, until a re-read. A re-read costs money and waits for the owner.
