---
pr: 5875
issue: 5831
branch: fix/5831-talking-about-town-scope
title: "fix(home): what people are talking about counts the reader's own town"
author: jcbowyer
reviewed_at: 2026-12-31
reviewer: claude-code
head_sha: 57f22bd438267dba86e0ba8ed3fed78c67f6091f
verdict: approve-with-nits
---

# PR 5875: What people are talking about counts the reader's own town

## Summary
Home's card counted a whole state's speakers for a reader with a town, and the whole country's when the state had none. It now counts the town, its county and its school boards, names the town, and isn't drawn when there is no speaker on record. The page it opens reads the same answer, so both print the same number (35 for Birmingham). State and national counts are unchanged. Nothing blocks the merge. One limit should be fixed later: a small part of a city in another county can be missed.

## Scope of Change
- 34 files, 1354 insertions(+), 117 deletions(-) without the generated types.
- `api/town_governments.py` (new): the one lookup of a town's governments.
- `data_center_comments.py`, `data_center_drill.py`, `meeting_quotes.py`: `town_id`. `topic_question_readings.py`: `/topics/{topic}/town-sides`.
- `HomeTalking.tsx`, `HomeFeed.tsx`, `Feed.tsx`, `feed.ts`, `headerPlace.ts`: whose speakers Home's card counts, and the place in the address.
- `WhatPeopleSay.tsx` and `components/say/`: the page on a town.
- Docs: `what-people-say-page.md`, `home-decisions-first.md`, `site-map.md`, `site-navigation.md`.
- Range reviewed: `93da9dc68..883f2ca38`

## Findings
### 🔴 Blocking
None.

### 🟡 Should fix
- `api/town_governments.py`: a city in several counties can still miss one. We file each city under one county, and add another only when the people of a shared ZIP code can't add up unless some of the city's residents live there. That proves New York City's five counties and Hoover's two. It can't prove Birmingham's part of Shelby County: every ZIP code they share has enough other people in it. The info button and the docs say so. `gold.place_county` has every county that holds at least 1% of a city's land, but it isn't published to `public`, which is all the API may read. Publishing it, with its keys, would close this.

### 🔵 Nits
- For a town in Alabama, Home can show 35 speakers in this card and 51 in "What people say at meetings". They count different places, and each says which.
- The page's quotes and sides are matched by a record's id only. The counts also take a record that names the government and has no id, so the two can cover slightly different records.
- Water, transit and other boards aren't linked to a town in our records, so they aren't counted. The issue doesn't ask for them; the owner's words in it name "agencies".
- A list of many counties reads long on a phone (New York City names six governments and "7 school districts").
- On a computer the subjects list has the whole width when there are under 20 meetings, so its counts stand far from their names.

## Rules checked
- **Our numbers always match:** the card and the page read one request, and a test draws both from one answer.
- **No made-up figures:** a town that is still being looked up shows no number, and "none on record" is said only when both sources are empty.
- **Counts, not trends:** counts say what they count (speakers, meetings, local governments, the year). No comparison between places and no trend. Under 20 meetings there is no share.
- **Scope label matches the filter:** the label, address, place list and API request all name the town.
- **Privacy:** speakers aren't named. No resident's name is in the pictures, and no reader's place is stored or logged with an identity.
- **Nonprofit and neutral:** plain verbs, both sides shown alike, and the "For information and research only" line is on the page.
- **Governed layer:** the lookup reads `public` only. A table that isn't published yet gives fewer governments, never an error or the whole state.
- **Secrets, bulk data, deletions:** none in the diff.
- **Tests:** 152 API tests, the web tests of the changed files, the type check and eslint pass. `ruff check` finds only what `main` already has in `data_center_drill.py` and `topic_question_readings.py`. `ruff format --check` fails on the changed files that were already there, as it does on `main`; the two new files are formatted.
- **Seen in a browser** at 375 and 1280 px, for Birmingham and Tuscaloosa. Phone buttons keep a finger's width (44 px). On a computer, the info buttons and text links are smaller.
