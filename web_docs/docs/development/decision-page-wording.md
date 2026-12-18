---
title: Decision page wording
description: How a decision page labels its outcome, says when an item was only discussed, flags the AI summary and the machine transcript, and keeps goals and judgements out of our voice (#4569).
sidebar_label: Decision page wording
---

# Decision page wording

A decision page (`/decisions/:id`, `web_app/src/pages/DecisionDetail.tsx`) shows one item from a meeting, read by an AI
from the meeting transcript. The release review of v1.0.0-rc.1 (2026-12-18) found four ways the page read as more
certain, or more ours, than the record is. These rules fix them (#4569).

## The AI notice comes first

The notice "Written by an AI from the meeting transcript", with the model and the date, then "Verify against the
recording.", is the first block under the page header. It sits above Key Takeaways (or the Decision card), so every AI
section below it reads as an AI summary. The "Report a mistake" button and the analysis details stay in it (see
[Reader reports](reader-reports.md)).

## The outcome chip says what it is

The chip in the header always reads `Outcome: <outcome>`, for example "Outcome: Approved". When no outcome was
recorded it reads "Outcome: not recorded" in the grey style. It is never left out (`outcomeChipLabel`).

## An item that was only discussed is not called a decision

When the outcome says the body only discussed or heard the item (discussion, information, a presentation, a review,
public comment, no action, an update, a briefing, "received") and does not say it acted (approved, adopted, passed,
denied, tabled, deferred, continued, authorized, awarded and the like), the statement is labelled "What was discussed",
not "The decision", and the fallback card is titled "What was discussed", not "Decision" (`isNoActionOutcome`).

## "What's next" is dated

The AI wrote "What's next" from the meeting. When the meeting date is known, the label reads "What was expected next,
as of May 18, 2026" (the meeting date), so a reader months later doesn't take it as current. Without a date it stays
"What's next". The text itself is not changed.

## Machine transcripts say so

Every transcript the meeting player shows (speaker turns or caption cues, on the decision page and every other page
that plays one) carries one grey line: "Machine transcript made from the video's audio or captions. It can mishear names
and places, so check the video before quoting it." The review found "Dennis City Council" for Denison.

## Goals and judgements stay out of our voice

"Why it matters" and "The big picture" are shown as our own words, so they never state an aim or a verdict (AGENTS.md,
plain and measured words, #4493). `api/neutral_voice.py` applies this when `GET /api/decision/{id}` is served, for the
site and every API client:

- A sentence in quotation marks, or one that names a speaker ("said", "told", "argued", "according to"), is kept.
- A trailing clause starting ", ensuring", ", thereby", ", while ensuring" or ", helping to ensure" is trimmed, so the
  fact before it stays: "The ordinance sets a 500-foot buffer, ensuring homes are protected." becomes "The ordinance
  sets a 500-foot buffer." A decimal point inside a figure ("$1.2 million") does not end the clause.
- A sentence that still says "ensure" as an aim ("Ensures development aligns with city planning.") is dropped. "Ensure"
  after "that", "to", "which", "this", "it" or "will", or in a sentence with a figure, says what a measure does and is
  kept: "The grant will cover 95% of the cost for essential equipment that ensures firefighters have adequate air
  supply."
- A sentence that still says "thoughtful(ly)", "responsible" or "responsibly" (but not "responsible for"),
  "wisely", "appropriately", "strike a balance", "balance ... with/against", "grapple" or "maximize benefits" is dropped.
- A plain statement of what a measure does ("The ordinance seeks to limit data centers to industrial zones.") is kept.
- A field left empty becomes null, and its callout is hidden. Nothing is rewritten or made up.

New reads follow the same rule: `prompts/policy_analysis_part_1.md` and `policy_analysis_part_2.md` ask for who the item
affects and how, as the record shows it, and say "Never state a goal or judgement in our own voice". The prompt version
(`prompt_sha256`) changes with that text.

Tests: `web_app/src/pages/DecisionDetail.test.tsx`, `web_app/src/components/MeetingPlayer.test.tsx`,
`tests/test_api_decision_site_voice.py`, `packages/llm/tests/test_policy_prompt_neutral_voice.py`.
