---
title: Votes and public comments from Open Publica summaries
description: How we read votes, who spoke and their side from Open Publica's meeting summaries (#2772).
---

# Votes and public comments from Open Publica summaries

Issue: [#2772](https://github.com/getcommunityone/open-navigator/issues/2772).

## Why

Speakers, decisions and questions came from different meetings, so they barely overlapped. On 2026-12-09, of
17,726 meetings with speaker turns, only 42 had extracted decisions and 557 a policy question. Open Publica's
summaries, which we already hold in `bronze.bronze_openpublica_meeting.summary`, write the missing parts down:

- 61,475 have a **Key Outcomes** section: the item, the outcome, the tally and how members voted.
- 44,639 have a **Public Comments & Testimony** section: the speaker, the item and their position.

Reading these costs nothing: no Open Publica Pro plan, no paid model, no GPU (owner, 2026-12-09).

## Terms

We read [the Open Publica terms](https://www.openpublica.com/terms) (effective 2026-12-07) and the
[API page](https://www.openpublica.com/api-docs) on 2026-12-09.

- The API is free "for public-interest, research and civic projects".
- The terms have no clause on attribution, republishing or AI training.
- Summaries are AI-written and "can contain errors. The official record is authoritative."

The owner has talked with Open Publica's founder, who has our repository link (2026-12-09). Every row keeps its
`meeting_id`, so the site can link to the meeting.

## Models

All three are free dbt models. None is served yet: nothing in `public` reads them.

| Model | Grain | Keys |
|---|---|---|
| `intermediate.int_openpublica_summary__bullet` | one row per bullet of the two sections | meeting_id, section, bullet_index |
| `gold.openpublica_meeting_vote` | one row per Key Outcomes bullet that records an action | PK `openpublica_meeting_vote_id`; FK `meeting_id` → `meeting_openpublica` |
| `intermediate.int_openpublica_comment__speaker` | one row per kept public-comment bullet, speaker in full (private) | openpublica_meeting_comment_id |
| `bronze.bronze_openpublica_comment_speaker` | private name map: one row per comment whose speaker is a person (#2785) | PK `openpublica_meeting_comment_id` |
| `intermediate.int_openpublica_comment__vote_candidate` | possible (comment, vote) pairs in the same meeting, for Jev to confirm (#2780) | comment id, vote id |
| `gold.openpublica_meeting_comment` | one row per public-comment bullet naming a speaker or topic | PK `openpublica_meeting_comment_id`; FK `meeting_id`, `openpublica_meeting_vote_id` |

## Rules

### Votes

- **Outcome:** the first outcome word in the bullet wins: approved, failed, postponed or referred. So "adopted 3-1
  after the continuation motion failed" is approved. A bullet saying no vote or action was taken has no row.
- **Tally:** read from a parenthesis ("(7-0)") or after a vote word ("passed 5-1", "roll call vote of 5-2"). An item
  number ("25-01", "2026-39") is never read as a tally.
- **Members:** the names before "opposed", "dissenting" or "voting no", and before "recused" or "abstained". Lists
  such as "Barnes and Doumbouya" and "Commissioners Baldin, Lincas, Joseph" give one entry per name. These are
  elected officials, so the names are public record.
- **Item key:** the first item or ordinance number in the bullet ("2026-39", "25-117").

### Comments

- **Speaker:** taken from the bold label ("Name (Role)"), or from the start of the bullet ("Toby Seavey of …").
  - When the role names a public office or government staff, the speaker is an official and keeps their name.
  - Everyone else is a private person and is shortened to "First L." (privacy rules in `AGENTS.md`).
  - The full name as written is kept only in the private map `bronze.bronze_openpublica_comment_speaker` (#2785).
    It is used to match a person across meetings, to honour correction and removal requests (#1064), and to check
    the parse. It is not in the served list and never reaches `public`.
  - A label that names a topic has no speaker.
- **Side:** decided by the wording alone.
  - **For:** support, in favor, urged approval.
  - **Against:** oppose, against, urged denial, requested postponement, "does not support".
  - **Unclear:** the bullet has both for and against wording.
  - **Concerns only:** concerns or questions.
  - **Unclear:** anything else, which waits for a Jev reading (`side_method` is null).
- **Vote link:** a comment links to the vote on the same item key in the same meeting.
- **Vote candidates (#2780):** most comments name the item in words, not by number. A comment and a vote in the
  same meeting are a candidate pair when they share a distinctive word: 5+ letters, not a number, not a generic
  meeting word such as "approved", "budget" or "ordinance". A comment gets at most 5 candidates.
  - On 2026-12-09 this gave 25,134 pairs over 20,762 comments.
  - Word overlap alone was right about 80% of the time on a 25-row check. Place names and common nouns pick the
    wrong item, so a candidate is only a question for Jev (#2779) and is never shown as a link by itself.
- **Stored text:** `comment_text` and `outcome_text` keep Open Publica's wording, which can hold names and home
  addresses. They stay in gold for checking and are never served as is.

## Coverage (local warehouse, 2026-12-09)

| | Count |
|---|---|
| Votes | 160,265 in 50,570 meetings |
| … with a tally | 47,621 |
| … naming members opposed | 3,547 (974 with several) |
| Public comments | 153,137 in 36,884 meetings |
| … with a speaker | 110,284 |
| … with a side from wording | 78,467 |
| … linked to a vote by item number | 764 |

## Jev reading (#2779)

`python -m llm.typesafe.screen_openpublica_comments` sends each comment to Jev once, with up to two kinds of question:

- **Side** (Choice: for, against, concerns only, no position), only for comments the wording rules left unclear.
- **Vote** (yes/no, one per candidate vote from #2780): "the public comment is about this agenda item".

Before anything is sent, the speaker's name and street addresses are replaced. A comment that mentions a student, a
grade or an age in years is never sent, and neither is anything from a school-board meeting. The answers land in
`bronze.bronze_openpublica_comment_jev`, one row per comment, and a stopped run resumes without paying twice.

`gold.openpublica_meeting_comment` uses a reading only above a threshold, both set from the 194-comment pilot of
2026-12-09:

- **Side:** a Jev side counts at probability 0.8 or above (`side_method = 'jev'`, `side_confidence`). On the
  pilot sample, readings at or above 0.8 were right about 13 times in 14; below that they got shaky.
- **Vote:** a vote link counts when Jev rates the candidate 0.7 or above (`vote_link_method = 'jev'`,
  `vote_link_confidence`). Pilot links at or above 0.7 were all right; low scores rejected unrelated items. Links
  by item number stay `vote_link_method = 'item_key'`.

Cost: the pilot averaged 482 input tokens a call. The dry run counted 84,476 comments (72,843 side questions and
24,551 vote questions), about $1.86 at Jev's $0.042 per million input tokens. The owner approved a one-off run of up
to $5 (2026-12-09).

### The full run (2026-12-09)

- Read 84,282 comments, 0 failed: 40,480,877 input tokens, about **$1.70**. Usage rows went to the usage log files
  (`llm.usage.calls`), which the usage loader copies into `bronze.bronze_llm_call`.
- Of 153,137 comments in `gold.openpublica_meeting_comment`:
  - **111,765 (73%) have a side**, up from 78,467 (51%) on the wording rules alone. Jev added 18,701 for, 9,485
    against and 5,112 concerns only.
  - 10,315 more are `no_position`, and 31,057 stay unclear.
  - **10,823 are linked to a vote**, up from 764 by item number alone. Jev added 10,059.
- **Hand check of 15 random Jev sides and 15 random Jev vote links** (stand-in for the 100-row labelled check):
  - Sides: about 12 of 15 right. The 3 misses were general comments with no proposal to be for or against (a
    social-media complaint, a ceasefire call, "fund root causes, not punishment"), each read as "for".
  - Vote links: 13 of 15 right. One was wrong (a flooding complaint linked to a fire-rescue fee vote) and one weak
    (a concern about the historic preservation board linked to its annual report).
  - The weak spot is general public comment that isn't about one item. #2887 tracks it.

## Ordinances and resolutions

Issue: [#2827](https://github.com/getcommunityone/open-navigator/issues/2827). Design:
[One legislative item model](legislative-item-model.md).

Numbered ordinances and resolutions in the vote items become `gold.local_legislation` (one row per item per
government) and `gold.local_legislation_action` (one row per time it came up at a meeting), together with
`event_bill` (our own meeting analysis). The same number in the same government from both sources is one item.
`int_local_legislation__mention` holds one row per source row and number.

- **Several numbers in one item:** the text is cut at each number, so each number gets its own action and tally
  ("Resolution 2025-74, Ordinance 4345, and Resolution 2025-73 passed 6-0" is three items; only the last has the 6-0).
  A plural list ("Ordinances 4343 and 4344") is also one item per number, and those share the sentence's tally.
  A tally is shared with the item only when the item names one number. A suffix such as `-7B` stays on the number.
- **Action:** the first outcome word after the number wins (adopted, failed, postponed, referred). "First reading",
  "second reading" or "introduced" override an approval, because approval on a reading is not the adoption; "all three
  readings", "third reading" and "final passage" are the adoption. Where `local_legislation_final_reading` says second
  reading is final, an adoption on second reading stays adopted (New Jersey ordinances, N.J.S.A. 40:49-2).
- **Status:** the latest adopted or failed action decides (adopted is `passed`). Without one, a second reading,
  postponement or referral is `pending`; a first reading or introduction is `introduced`. `enacted` only when the
  source says signed, effective or in effect, and never for a resolution.
- **Left out:** unnumbered mentions ("an ordinance amending chapter 5"); a number right after amending, repealing,
  replacing or "pursuant to" (the law being changed, not the item); a bare current year ("Resolution 2026-___"),
  placeholders ("26-XX"), and a resolution "number" like 8.4 (an agenda item number); a short letter-and-digit label
  (`SR1`) unless the text says "No."; `event_bill` rows that aren't legislation (Motion, Contract, Article, ...) or
  whose number isn't a number. Titles drop markdown and a `)` glued to the number.

| Measure (local warehouse, 2026-12-09) | Count |
|---|---|
| Items | 24,597 (resolutions 15,487; ordinances 9,110, of which amendments 920 and rezonings 401) |
| Governments | 898 (23,646 items matched to a jurisdiction) |
| Actions | 27,657 (items with more than one action: 2,187) |
| Items seen in both sources | 22 |
| Status passed / enacted / failed | 21,299 / 51 / 446 |
| Status pending / introduced / none | 1,343 / 957 / 501 |
| Open Publica items naming an ordinance but no numbered one | 8,860 |
| Open Publica items naming a resolution but no numbered one | 10,392 |
| `event_bill` legislation rows with no usable number | about 2,500 of 10,002 |

The two "no numbered one" rows count items whose text says ordinance or resolution and that emit no row (unnumbered,
or only a reference to a law being amended). Only a few items are in both sources, because our analysed meetings and
Open Publica's cover different towns and dates.

## Data centers (#2904)

Open Publica meetings, votes and sided comments feed the data center figures: see
[Data center meeting lean](data-center-meeting-lean.md), "Open Publica as a second source".

## Next

- **Serving:** show votes and who spoke on meeting pages, with the "First L." rule and a link to Open Publica.

## Decision (9 Dec 2026, #2991): "asked a question" is its own side

A speaker who only asks something (who pays for the water line, why a project takes 15 months) has not raised a concern
and has not taken a side. Until #2991 the side question lumped "concerns or questions" into `concerns_only`, and the data
center story's **Asked a question** box (`speakers_question`) counted every Open Publica `concerns_only` speaker.

- Jev's side question (`llm.typesafe.screen_openpublica_comments`) has five choices: `for`, `against`, `concerns_only`
  (concerns without a side), `asked_question` (a question or a request for information, without a side or a concern) and
  `no_position`. The question version changed with it (`c30153b790ae`).
- `openpublica_meeting_comment.side` takes Jev's `asked_question` at P ≥ 0.8 for comments the wording rules left
  `unclear` or called `concerns_only`. A rule `for` or `against` never changes, and Jev never turns a rule concern into a
  side.
- `data_center_meeting_position`: for Open Publica, `speakers_question` counts `asked_question` speakers and
  `speakers_neutral` counts `concerns_only` speakers (they took no side). YouTube keeps its own `question` bucket.
- Run: `python -m llm.typesafe.screen_openpublica_comments --state AL --include-concerns --max-usd 0.10`.
  `--include-concerns` sends rule concerns too, and re-reads comments stored under an older question version.

**Alabama, 9 Dec 2026** (1,244 comments re-read, $0.028): 61 comments read as questions, 31 of them at P ≥ 0.8 and
served. A hand check of 12 served ones found all 12 real questions. Most people who ask something also take a side or
raise a concern, and they keep that side, so the category stays small. 363 public comments stay `unclear` (Jev below
0.8).

## Decision (15 Dec 2026, #2887): general public comment with nothing to take a side on is `no_position`

The full run's hand check found its misses in general public comment: comments with no proposal to be for or against,
read by Jev as "for". Every Open Publica comment comes from the "Public Comments & Testimony" section, so the section
can't tell them apart. The rule uses what the comment points at instead:

- A Jev `for` or `against` becomes `no_position` (still `side_method = 'jev'`) when the comment names no item (no
  `item_key`) **and** has no word-match vote candidate in its meeting (`int_openpublica_comment__vote_candidate`).
- A comment that names an item, or has a candidate vote, keeps Jev's side. A rule `for` or `against`, from the wording,
  never changes.
- No names change (`side`, `side_method`, `vote_link_method` keep their values). Counts downstream (data center
  positions, topic place readings) lose only these misread sides.

**Correction (16 Dec 2026, #2887): a comment that names a data center keeps its `against`.** The first rebuild moved
24,319 comments to `no_position`, and 360 of them name a data center. The map's data center positions lost 225 of 960
speakers against and 57 of 460 speakers for (all sources; a few came from newer readings). Claude read a random 30 of
each, with no second reader:

| Jev's side, comment names a data center | Moved | Right in the sample |
|---|---|---|
| `against` | 288 | 25 of 30 |
| `for` | 72 | 9 of 30 |

- The comment names the thing it opposes, which is the exception the issue asked for, so a Jev `against` stays.
- A Jev `for` still takes no side. Most weren't support for a data center: they asked for rules, studies or a vote, and
  at least 4 of the 30 wanted a ban or a pause. About 3 in 10 were real supporters, so this undercounts support until
  the side on data centers itself is read.

Still open on #2887:

- Score a labelled sample of 100 Jev sides and 50 Jev vote links and record accuracy by confidence band here.
- Confirm or change the thresholds (0.8 side, 0.7 vote) from that sample.

## A motion's own verb is not its result (#5821)

The first result word in a bullet decides its `outcome`. "A motion to approve four adults failed 3-2" was read as
approved, because "approve" comes first. The verb after "motion to" is now passed over: it says what was asked. It counts
only when the bullet gives no other result. "Adopted 3-1 after the continuation motion failed" is still approved.
