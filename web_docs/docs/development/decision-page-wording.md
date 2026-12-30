---
title: Decision page wording
description: How a decision page puts the decision first (#5365), labels its outcome, says when an item was only discussed, flags the AI summary and the machine transcript, and keeps goals and judgements out of our voice (#4569).
sidebar_label: Decision page wording
---

# Decision page wording

A decision page (`/decisions/:id`, `web_app/src/pages/DecisionDetail.tsx`) shows one item from a meeting, read by an AI
from the meeting transcript. The release review of v1.0.0-rc.1 (2026-12-18) found four ways the page read as more
certain, or more ours, than the record is. These rules fix them (#4569).

## The decision comes first

The order, on every screen size (#5365, #5569):

1. The top both record pages share ([The top of a decision's and a meeting's page](./record-page-top.md)): the meeting's
   picture, the headline, the town, the meeting, the outcome with its vote and the Watch button, then Save, Share and
   Follow.
2. The decision, or "What was discussed", in one block, then the words spoken when we may quote them, and the source. It is the only place the decision text shows: a takeaway that
   repeats it word for word is left out (`withoutDecisionText`; 42 of 12,840 records on 2026-12-25).
3. The notes: the agenda and minutes, the note with "Check the recording" and Details, and the "For information and research only" line, always as visible
   text.
4. The deferral notice and the item's other meetings, when there are any, then Key Takeaways and the rest.

On a phone (390x844) the outcome, the headline, the Watch button and the start of the decision show without scrolling,
above the phone menu and the action bar. A headline over 110 characters is set smaller on a phone to keep that true
(`titleSize` in `RecordTop.tsx`; on 29 December 2026 the start of the decision showed on 14 of 14 decisions picked by
chance).

**Why this changed.** Until 2026-12-25 the AI notice was the first block under the header (#4569), so every AI section
below it read as an AI summary. On a phone that left the decision itself below the first screen, under three notes and
"Why it matters". The owner's plan of 2026-12-25 puts what was decided first. The reason for #4569 still holds, so the
note sits directly under the decision and above Key Takeaways.

## Watch starts where the item is taken up

The Watch button names a time, "Watch from 40:20", only when we are sure where the meeting takes the item up, and the
video starts there. Otherwise it says "Watch the full recording" and starts at the beginning (#5367). The owner's rule is
never to play irrelevant things, so a wrong time is worse than none. "Check the recording" and the full player under
"Watch & verify" use the same moment. The video plays inside the page, on a phone too.

When `findItemStart` finds nothing, the start `decision_clip` gives is used, but only when the item's own words are heard
there (`itemMoment`, #5569, 29 December 2026). See the page above for why the clip is checked first.

`findItemStart` (`web_app/src/lib/transcriptMatch.ts`) reads the timed transcript the page already loads. It gives a time
only when the item's words are heard close together, no other part of the meeting fits nearly as well, an item opens or the
one before it closes there, the words were not already in use, and no near-identical item follows that fits better.

**How it was checked (2026-12-25).** By hand, against the captions; a pass starts within 30 seconds of where the item is
taken up.

| Check | Result |
|---|---|
| First version, 20 matched decisions from meetings not used to build it | 16 of 20, below the bar of 18, so it was tightened |
| Tightened version, the first 20 matched from 190 new meetings | 19 of 20 |
| All 38 it matched in those 190 meetings | 35 of 38 |

One more rule was then added that only withholds a time: the item's words must start within the first half minute. It
dropped 2 of the 3 wrong ones and none of the right ones. The one left is a run of near-identical items (three utility
agreements in a row), where it starts at the first.

It finds a time for about 1 in 5 decisions that have a timed transcript (144 of 759 checked). About 4 in 10 decisions with
a video have one in the local database (5,251 of 12,869). The rest say "Watch the full recording". Anyone who loosens the
rules repeats the hand check on new meetings. The small time pills use an older, looser search that has not been checked
this way (#5377).

## The note is one line

"Check the recording" opens the recording; with no recording it is plain text. It said "Written by an AI" first until the
owner took that out on 30 December 2026: Details is enough (#5671). "Details" opens the model, the date, the prompt and the record number, and says the summary was made from the meeting
transcript and can contain mistakes. "Report a mistake" stays beside it (see [Reader reports](reader-reports.md)).

## The outcome chip says what it is

The top of the page always gives the record's own word, for example "Approved", with its vote beside it when one was
counted. A screen reader hears "Outcome: Approved". When no outcome was recorded it reads "Outcome: not recorded". It is
never left out (`DecisionResult` in `components/record/RecordResult.tsx`, #5569). The colour repeats the word and is the
one the cards and Reels use, so "Not approved" is never green. The vote section further down gives the same word, never one
worked out from the counts ([The vote further down](./record-page-top.md)).

## An item that was only discussed is not called a decision

When the outcome says the body only discussed or heard the item (discussion, information, a presentation, a review,
public comment, no action, an update, a briefing, "received") and does not say it acted (approved, adopted, passed,
denied, tabled, deferred, continued, authorized, awarded and the like), the statement is labelled "What was discussed",
not "The decision" (`isNoActionOutcome`).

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

Tests: `web_app/src/pages/DecisionDetail.test.tsx`, `web_app/src/lib/transcriptMatch.test.ts`, `web_app/src/components/AnalysisProvenance.test.ts`, `web_app/src/components/MeetingPlayer.test.tsx`,
`tests/test_api_decision_site_voice.py`, `packages/llm/tests/test_policy_prompt_neutral_voice.py`.
