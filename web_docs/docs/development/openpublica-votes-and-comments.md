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

## Next

- **Serving:** show votes and who spoke on meeting pages, with the "First L." rule and a link to Open Publica.
