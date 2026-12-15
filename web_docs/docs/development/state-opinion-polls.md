---
title: State opinion polls on the topic maps
description: How state-level opinion polls are found, checked against each pollster's own page and shown on the topic maps' Survey choice, each state from its own poll with its own wording; the review record for every poll considered.
---

# State opinion polls on the topic maps

Issue: [#3444](https://github.com/getcommunityone/open-navigator/issues/3444). Builds on the Survey choice
([topic map survey layer](topic-map-survey-layer.md), #3112).

## The owner's decision (2026-12-13)

The owner wants state-level opinion polls on the seven active topics. Polls on one topic rarely ask the same
question in two states. Asked whether to shade only states that asked word for word the same question (none did) or
each state from its own poll, the owner chose **each state from its own poll**:

- A state with a checked poll is shaded on the **share opposed**, as the pollster published it.
- That state's own question (word for word), pollster, field dates, sample and population go with its figure on
  hover or tap, with a link to the pollster's page.
- A state whose poll asked a different kind of question (for example "comfortable or uncomfortable") stays plain.
- The title does not rank states against each other, because the questions differ. It counts the states where most of
  those polled are opposed.
- A state with no checked poll stays plain: "No state poll found". Nothing is filled in.

## How polls are found and checked

1. The owner opens one Google AI Mode link per topic and pastes the answer, as in the meeting lookup. No tool
   fetches Google or any search engine. The pasted answers are kept under `data/cache/surveys/state_polls/`.
2. Each figure is read from the pollster's own page or topline PDF. A figure found only in a news story or a
   sponsor's press release is not loaded.
3. A poll paid for by a group campaigning on the question, whose question comes after framing questions that lean
   one way, is cited at most, not mapped.
4. Kept polls go in the seed `dbt_project/seeds/state_opinion_poll.csv` (one row per poll, question and state; key
   `poll_id`, `question_slug`, `state_code`). `survey_area_estimate` maps each state's **latest** poll for a measure.

No pollster below publishes reuse terms. Every figure is shown as a fact with a link back to the pollster, and no
file is re-hosted.

## Review record

Read 2026-12-13.

### Data centers: "a data center in your community" (`state-polls-data-center-community`)

| State | Pollster | Field dates | Sample | Question (word for word) | Support | Oppose | Unsure | Verdict |
|---|---|---|---|---|---|---|---|---|
| TX | University of Texas / Texas Politics Project ([topline](https://texaspolitics.utexas.edu/files/202606_POLL_TOPLINE-723970a4.pdf), Q43) | 2026-06-05 to 06-12 | 1,200 registered voters | In general, do you support or oppose the construction of a data center in your community? | 29 | 56 | 16 | mapped |
| PA | Franklin & Marshall College Poll ([release](https://www.fandmpoll.org/franklin-marshall-college-poll-release-august-2026/), DC1) | 2026-08-17 to 08-23 | 501 registered voters | Would you favor or oppose having a data center built in your community? | 13 (favor) | 79 | 8 | mapped (PA's latest) |
| PA | Quinnipiac University Poll ([release 3962](https://poll.qu.edu/poll-release?releaseid=3962), Q20) | 2026-07-09 to 07-13 | 895 registered voters | Would you support or oppose building an AI data center in your community? | 16 | 74 | 10 | kept, older than F&M |
| PA | Quinnipiac ([release 3948](https://poll.qu.edu/poll-release?releaseid=3948), Q19) | 2026-02-19 to 02-23 | 836 registered voters | same as July | 20 | 68 | 12 | kept, older |
| MD | UMBC Institute of Politics ([release](https://politics.umbc.edu/wp-content/uploads/sites/778/2026/10/UMBC-Poll-Thursday-Oct-8.pdf), DC_COMM) | 2026-09-22 to 09-27 | 406 likely voters (half of 776) | In general, would you support or oppose a new data center being built near your community? | 16 | 77 | 7 | mapped |
| NC | Elon University Poll ([topline](https://eloncdn.blob.core.windows.net/eu3/sites/819/2026/08/Elon-University-Poll-Topline-8-12-26.pdf)) | 2026-07-23 to 07-31 | 800 adults | Data centers are typically large buildings that contain computers and their infrastructure. If a large data center were proposed to be built in your local community, would you support or oppose its construction? | 20 | 53 | 27 | mapped |
| NC | Elon ([topline](https://eloncdn.blob.core.windows.net/eu3/sites/819/2026/03/Elon-Poll-topline-methodology-4-1-26.pdf), Q25) | 2026-03-13 to 03-20 | 800 adults | same as July | 24 | 44 | 32 | kept, older |

Not mapped:

- **MD, UMBC DC_MD** (the other half): "new data centers being built in Maryland", 13 / 78 / 8. It asks about the
  state, not the community.
- **PA, Emerson College Polling** (Nov 2025, 2,000 adults): the figures (34 support / 42 oppose in or near their community)
  are on the [pollster's page](https://emersoncollegepolling.com/pennsylvania-survey-on-data-centers-artificial-intelligence/),
  but the exact question isn't printed there, and it is older than the 2026 polls.
- **VA, Washington Post–Schar School** (March 2026): the [Schar page](https://schar.gmu.edu/news/2026-10/washington-post-schar-school-poll-shows-virginia-support-data-centers-has-fallen)
  confirms 35% "comfortable"; the 59% and the exact question are not on it, and it asks about comfort, not support.
- **VA, Public Policy Polling for the Virginia League of Conservation Voters** (June 2026): 65% oppose comes from the
  sponsor's release only; its results file returned 404.
- **WV, American Pulse for WMOV** (claimed Nov 2026): no such poll on the pollster's site.

### License plate readers

Google found no state-level polls, only national ones (Gallup; a National Policing Institute survey). National polls
belong in the "What polls say" line (#2966), not the map.

### Homelessness: camping bans

- **IN, Cor Strategies for the Cicero Institute** ([crosstabs](https://ciceroinstitute.org/wp-content/uploads/2025/02/IN-Homelessness-Poll-crosstabs-2-14-2025.pdf),
  Feb 11–14, 2025, 808 likely voters): "Should Indiana prohibit camping in public spaces, such as sidewalks and city
  parks?" 54 yes / 23 no / 23 unsure.
- **WI, same pollster and sponsor** ([crosstabs](https://ciceroinstitute.org/wp-content/uploads/2025/03/WI-Homelesness-Poll-3-10-2025.pdf),
  Jan 19–23, 2025, 1,005 likely voters): "Should Wisconsin prohibit camping on streets and in other public places?"
  52 / 29 / 19.
- Verdict: **cite only**. The Cicero Institute campaigns for camping bans and paid for both polls, and the question
  follows framing questions (encampments as a public-safety threat). Both are from 2025.
- **OR, DHM Research for the League of Oregon Cities** (2025): reported only in a news story; not loaded.

### Short-term rentals

Google found no state-level polls; only national surveys and New York City polls.
