---
title: Plan for accurate topic maps with sides, speakers, bodies and confirmed places
description: The working plan for side-per-speaker-per-sub-question maps with diarization, the governing body and a confirmed jurisdiction on every meeting. It starts from what exists, sets accuracy gates before any spend, and begins with Alabama data centers.
sidebar_label: Topic sides and speakers plan
---

# Plan for accurate topic maps with sides, speakers, bodies and confirmed places

**Status:** draft for the owner's decision, 2026-12-10. D1, D3 (Gemini back) and the topic scope are decided (below). Nothing else in
section 8 starts until the owner has decided D2 and D4 to D16 (section 9). The only exception is the Stage 0 safety issues that are already open. This page replaces an external
plan the owner pasted on 2026-12-10. That plan is summarised in [Appendix A](#appendix-a-the-pasted-plan-as-received),
and section 4 says what happens to each part of it.

**Goal (owner, 2026-12-10):** "Accurate maps with sentiment and diarization attached to our 30 topics and sub
questions." Also: "we also need to get the body out of the jurisdiction and confirm the jurisdiction."

**Owner decisions so far (2026-12-10):**

- **The 7 active topics come first.** Tier 1 is data-centers, license-plate-readers, short-term-rentals,
  homelessness-and-shelters, traffic-safety, access-to-health-care and jobs-and-workforce, with Alabama data centers as
  the first map. Wider scope comes later.
- **Pay once per meeting.** "I don't want to pay to do all this again later when we add scope." The work that does not
  depend on the topic is done once, for the whole meeting, and kept in bronze. That covers turns, speaker identity and
  role, the governing body and the jurisdiction check. Adding a topic later re-runs only the cheap side-per-sub-question
  step on what is stored (section 3, "Pay once").
- **Health care and jobs get four sub-questions each** (section 4a). Two of the eight reuse readings that already exist
  rather than paying to read the same thing twice.
- **Every meeting gets a short summary (owner, 2026-12-10).** It is a required field of Pass 2 (section 4c), and its
  outcome is derived from the votes in code, so the two can't contradict each other.
- **Gemini is back (owner, 2026-12-10).** "We need to bring gemini back what we are doing is absolutely not working."
  This reverses the 12-07 "no Gemini" rule. It works in **two passes**, after the 12-10 smoke test (section 4c):
  - **Pass 1:** `gemini-3.1-flash-lite` turns the whole meeting into a verbatim diarized transcript, from the public
    YouTube URL at one frame every 20 seconds, in 30-minute slices.
  - **Pass 2:** Claude Haiku 5.5 reads that stored transcript for the summary, votes and sides (owner, 2026-12-10:
    Claude, not Gemini, for Pass 2, on the discounted Claude credit). Sonnet 5.5 re-runs only the meetings Haiku fails.
  - Every Gemini transcript is checked against **comparison transcripts**: YouTube captions, and Open Publica where
    available. The same accuracy gates decide what reaches a map.
- **Every topic has at least one place to map** (a locations layer, such as data center sites for data centers or
  camera locations for Flock), and **each place is linked to the meetings that mention it** (section 4b).
- **People and leaders are linked when they are mentioned, not only when they speak** (section 4b).
- **The four types of local legislation are cross-referenced** to topics, sub-questions, meetings, places, people and
  the laws they change (section 4d). This covers people
  in a public role only.

**What the words mean here:**

- **Sentiment** means *side*: for, against, asked a question, no side, or unclear. A side is read on one sub-question
  (a proposition with a fixed direction), never on a whole topic. It is never tone.
- **Diarization** means knowing who spoke each turn, and whether that person was an official, staff or a member of the
  public.
- **Body** means the governing body that held the meeting, such as a city council, county commission, planning
  commission or school board. It must belong to the confirmed jurisdiction.
- **Confirmed jurisdiction** means we have evidence that a recording belongs to the government it is filed under.
- **Stance and outcome stay separate.** What speakers argued is one reading. What the body decided is another. We
  never infer one from the other.

Every number below has a date and a source:

- "SQL, 12-10" means it was counted in the local warehouse for this page.
- "Reported" means an earlier session, issue or doc measured it, and nobody re-ran it for this page.
- "Unverified" means nobody has checked it.

## 1. What exists today

### Reading sides (three paths on main, one on branches)

| Path | What it reads | State on 2026-12-10 |
| --- | --- | --- |
| A. Keyword cues | Comment segments → `stance_shape` → `topic_place_comment` | On main and live on topic maps. Gives a clear side for about 15% of real public comments (#2990, reported). |
| B. Per-speaker Jev side | `bronze.bronze_speaker_topic_stance_jev` → `meeting_speaker_topic_side` → `topic_place_ranking` | On main. 12,849 rows over 4,977 meetings and 14 topics (SQL, 12-10). Gated on 950 hand-labelled items, with 88% served precision at the 0.8 floor (reported). |
| C. Meeting-level v4 propositions | `bronze.bronze_transcript_proposition_jev` → `proposition_meeting_reading` → `proposition_area_summary` | On main. 724,856 readings over 34,383 meetings (SQL, 12-10). 52 propositions on 15 topics have fixture scores (SQL, 12-10). Only 99 of 494 national rows can be published (reported). |
| D. Alabama passage units | `bronze_meeting_reading_unit` / `_meeting` → `bronze_meeting_unit_reading_jev` → `data_center_*` / `topic_*_reading` | **Not on main.** Draft PRs #3016 (data centers) and #3029 (six topics) are on hold. #3039 (#3036, date window) is stacked on #3029. There are 5,207 unit readings (SQL, 12-10). |

### Speakers

- **No voice diarization has been run.** `bronze.bronze_gpu_run` has 0 rows (SQL, 12-10). WhisperX and pyannote code
  exists in `packages/llm/src/llm/gpu/`, but no run is recorded.
- **Every speaker label we serve comes from text.** `gold.meeting_speaker_turn` holds 248,950 turns in 13,304 videos
  (SQL, 12-10):
  - 167,388 are found by the `>>` caption mark alone;
  - 47,245 by self-introduction;
  - 34,313 by the chair calling the next speaker;
  - only 4 are matched to an official on a roster.
- **`>>` marks are common in auto-captions and rare in LocalView.** They appear in 69% of `youtube_transcript_api`
  transcripts and in 1.8% of LocalView transcripts. LocalView is 246,447 of 301,807 transcripts (1-in-20 sample,
  12-10).
- **Open Publica diarizer turns are not used.**
  - 7,637 of 62,811 ok transcripts carry a `speaker_names` map (SQL, 12-10).
  - Speaker numbers appear only in transcripts Open Publica made from about October 2026. Two samples found them in
    12% and 24% of transcripts, which suggests roughly 8k to 15k meetings. That is a loose estimate. The full count is
    part of #2968.
  - The `speaker_names` map is inferred by Open Publica's AI (status `inferred` or `possible`). Its `evidence_quote`
    can hold a resident's street address (reported).
  - No dbt model reads either the speaker numbers or the name map.
- **The "public comment" flag is mostly wrong, but the evidence is thin.** There is one sample of 190 unnamed
  comments, in `data/cache/eval/2967/labels.jsonl`. #2990 used 184 of them. A Sonnet agent labelled them, and a person
  checked 16, all of which agreed (#2967 comment, 12-09, reported; the file has no labeller field). On that sample,
  35 to 36% of flagged segments were members of the public. This is one model scored against another model's labels.
  It is not a hand-labelled set.
- **Many public comments have no name.** 61.6% are unnamed (70,858 of 115,022, SQL 12-10). #2967 reported 52.3% on
  12-09, so the table has changed since then.

### Bodies and jurisdictions

- **There are two body tables, and they cover different meetings.**
  - `gold.meeting_body_type` has one row per recording (341,886), with `body_type`, `body_name` and `body_source`.
    - About 41,900 rows (12%) come from a structured source: Open Publica 39,699, event_meeting 1,973, catalog 243.
    - 76,816 are guessed from titles.
    - 209,859 come from LocalView, where nobody has checked how the body was set.
    - 13,296 are blank.
    - (SQL, 12-10.)
  - `gold.meeting_body` links 162,179 YouTube videos to `governing_body` by foreign key. That is about 68% of YouTube
    videos. 161,632 of its 168,253 rows are matched on the YouTube title (SQL, 12-10). Open Publica is not a source.
- **Most places have no body to link to.** In Alabama, `gold.governing_body` has rows for 62 of 594 cities, 20 of 67
  counties, 7 of 141 school districts and 0 of 390 towns (SQL, 12-10). The national gap is #2536 (reported: county 6%,
  city 4%, town 0.1%).
- **Rosters are mostly empty.** Only 23 places have three or more seated members on their primary body. Mobile,
  Scottsboro, Homewood, Montgomery and Fairhope have no roster (`governing-bodies.md`, #1472).
- **No table says whether a meeting's jurisdiction is confirmed.** Known wrong filings:
  - 22 recordings of other governments are filed under Alabama places (#3008). Coffee County's are from Tennessee,
    Jackson County's from Michigan, and TVA board recordings sit under Scottsboro.
  - Webinars of a Washington group are served as meetings of Arab, Alabama (#1771).
  - 87 channels are filed under governments their titles do not name. 59 pairs are left (#526, reported).
  - A rebuild put 1,820 rows back under the wrong government on 12-04 (memory note, reported).
  - 1,996 of 65,231 Open Publica meetings have no `jurisdiction_id` (SQL, 12-10).
- **Two places check today, and neither writes a confirmed flag.**
  - The Open Publica Jev screen asks `right_meeting`: is this the body and place Open Publica names? It has screened
    1,506 meetings (`bronze.bronze_openpublica_screen_jev`, SQL 12-10).
  - The Alabama unit path holds recordings back as `other_state`, `school_board`, `not_a_meeting` or `duplicate`. In
    `bronze.bronze_meeting_reading_meeting` it read 1,991 distinct Alabama recordings and held back 179 as
    `other_state` (SQL, 12-10; the table has 2,571 and 236 rows, because there is one row per recording and topic).
- **179 is eight times #3008's 22.** By topic, the `other_state` recordings are: health care 72, jobs 68,
  homelessness 34, traffic 33, data centers 21, short-term rentals 8. The cause of the gap is not known. Finding it is
  part of issue 9.

### Accuracy evidence we actually have

- **Speaker side (path B):** 950 hand-labelled items. This is the only stance figure that rests on human labels of real
  meeting text.
- **Propositions (path C):** scored against written fixtures, which are invented passages. With the current wording,
  taking the latest score per proposition and axis, officials pass 51 of 52 and public presence passes 50 of 52 (SQL,
  12-10). The failures are `budget.p2-amendment` on both axes (0.944) and **`data-centers.p3-mitigation` on public
  presence (0.883)**. That second one is a sub-question of our first slice. No labels from real meetings exist.
- **Alabama unit gates (path D):** scored against labels Sonnet made, which nobody has reviewed (#3026). On sides:
  short-term rentals 12/12, plate readers 16/18, traffic safety 8/9. Homelessness 10/12 and health care 4/5 fail. Jobs
  had nothing to compare (reported).
- **Official vs staff vs public:** no measured accuracy beyond the one Sonnet-labelled sample above.

## 2. What we tried, and what each attempt taught us

1. **v1 topic lean (Nov 26).** Jev read for or against a whole topic. But people take sides on specific proposals, and
   v1 used one label for disagreement, neutrality and missing evidence. *Lesson: read a proposition with a fixed
   direction.*
2. **v4 propositions after three outside reviews (adopted Dec 4, epic #1788).**
   - The public took a side in only 3 to 7% of meetings read.
   - Officials came back `unclear` on 75% of readings. Outcome came back `no_item` on 84%. `public_balance` is
     `about_even` on 88% (SQL, 12-10).
   - *Lesson: most meetings we read carry no side. The design specified a free pre-filter (section 1.9) to cut wasted
     reads, and it was never built.*
3. **Topic anchoring (#2089, #2113).** Without the topic in its wording, Jev read leaf-pickup votes as shelter votes.
   *Lesson: every proposition names its topic.*
4. **Meeting-kind gate (N=300 in Alabama, N=1,000 across states).** It agreed 98% in Alabama. Across states, the upper
   bound of wrong skips was 2.42%, which missed the 2% bar, so the gate stays opt-in. *Lesson: the answer key was Jev
   itself, not a person.*
5. **Two-phrase rule for jobs and health care (#2447).** Before it, 68% and 65% of those meetings rested on one passing
   phrase. *Lesson: this is our existing version of "drop single passing mentions".*
6. **Per-speaker side with a hand-labelled gate (Nov 28).** Jev never swapped for and against on clear cases. Its
   errors came from picking a side on off-topic passages. *Lesson: keep the 0.8 floor, gate each topic on at least 8
   clear items, and never count unclear as a side.*
7. **Haiku vs Jev on "is this a member of the public" (12-09).** On the 184/190 Sonnet-labelled segments (16 checked
   by a person), the rule scored 36%, Haiku 92% (precision 91%) and Jev 93% (precision 92%). Jev cost $0.0083 for 190
   items and Haiku $0.033 (reported).
   - *Lesson: model reading looks far better than the rule.*
   - *Lesson: the comparison is between two models graded by a third model. It is a reason to try Jev first. It is not
     proof that Jev is good enough.*
8. **Alabama unit readings (#3006, #3025).**
   - Data centers: 497 units read for $0.025. Six more topics: 4,710 units for $0.171 (reported).
   - Data centers came up at 46 of 74 meetings read, with 101 public comments: 72 against, 3 for, 6 asked a question
     and 20 with no clear side (reported).
   - Health care, homelessness and jobs have too few public comments in Alabama for a side map: 2, 7 and 4.
   - We hold only 2 of the 10 meetings on the owner's 79-comment reference list (#3006).
   - *Lesson: units, plus a 0.8 floor, plus gates, is the first path built to the owner's bar. Its gate labels still
     need a person, and Alabama alone has almost no "for" comments to test against.*
9. **Data loss three times:** the bronze drop on Nov 30, the marts wipe on Dec 5, and the stance table on Dec 10.
   *Lesson: back up the Jev tables before any rebuild, build named models only, and key paid readings on stable ids
   (#3015).*
10. **Unattended paid runs.** The nightly Haiku light scan spent about $70 on Nov 28-29 and about $19 on Dec 9-10. It
    then failed on "credit balance too low". Of 22,319 Haiku calls since Dec 9, 3,360 succeeded (SQL, 12-10). Another
    time, a reply of "sure" was taken as approval for a $25 Jev read (reported). *Lesson: no paid stage runs without a
    budget cap (#3031), the stated amount, and the owner's explicit yes for that run.*
11. **Gemini.** The keys are billed, not free tier. Five of seven were out of credit on the Dec 4 probe. The owner
    said "I definitely DO NOT want gemini" on 12-07, about an expensive text rerun on 3.5-flash-lite. *Lesson then:
    plan without Gemini.* **Reversed 12-10:** three weeks of text-only routes did not give usable speakers or sides,
    so Gemini audio comes back. All seven keys can see `gemini-3.1-flash-lite` (free `models.get` lookup, 12-10).
    Their credit is not known until a paid call or AI Studio shows it.

## 3. Principles this plan follows

- **Audio first for speakers, text for checks (owner, 12-10).** Gemini audio is the main source for who spoke, their
  role and their side (Stage 3). dbt rules, Open Publica turns, captions and rosters cost nothing and are used to
  check it, to fill gaps and to confirm names. Jev is a classifier at $0.042 per million input tokens (the repo's cached
  `prices.yaml` figure, not a live check), and is used for cheap rereads of stored text.
- **Pay once per meeting (owner, 12-10).** Any paid or slow step whose answer does not depend on the topic runs on the
  whole meeting, never only on the passages of the topics in scope today. That covers role per turn (Stage 4), speaker
  naming (Stage 3), the jurisdiction and body check (Stage 1) and any audio pilot (Stage 8). Its output is kept in bronze
  in full. The pre-filter (Stage 7) screens against every curated topic in `curated_topics.csv`, not only Tier 1, so a
  meeting skipped today is not skipped because of today's topic list. Side per sub-question is the only per-topic paid
  step. A sub-question shared by two topics is read once and shown on both. Before any run that widens the meeting set,
  its issue gives the cost of the wider set beside the Tier-1-only set.
- **Gates before scale.** No stage widens beyond Alabama data centers until it passes the gates in section 5, on labels
  a person has confirmed.
- **Every paid run has a cap and a yes.** That covers every Gemini run (Stage 3), every Jev run (Stages 1, 4, 5, 6 and 7), any other generative call and
  any GPU run. Each one:
  - states its cap in its issue;
  - waits for the owner's explicit yes for that run, in the session that starts it;
  - records its measured cost in the issue afterwards.
  The #3031 guard defaults to $0.
- **Correct beats complete.** Unknown is shown as unknown. A region with no gate-passing side gets no colour (AGENTS.md
  "No colour without data").
- **Maps and charts follow the site rules.**
  - Each is drawn in `ChartFrame`, with a takeaway title and a legend.
  - The headline uses plain words. The measure, numbers, source and coverage gaps sit behind the `HowCalculated` ⓘ.
  - Colours follow the direction in `propositionColor.ts` (against data centers is red, per `map-colour-rule.md`).
  - The caption names the body kinds that are not covered.
- **Say how current it is.** `meeting_attribution` and `proposition_place_side` carry `last_updated_at`, and each has a
  freshness target in its `schema.yml`.
- **Trends and comparisons are shares.**
  - Maps may show counts for a period.
  - Any rise or fall, and any ranking or comparison of places, uses meetings or speakers ÷ `recorded_meetings`. It
    needs at least 20 recorded meetings and 3 topic meetings per place and period (CLAUDE.md, `trend-measures.md`).
  - Places are never ranked on `speakers_for` counts.
- **Privacy.**
  - Full names stay in bronze. Served residents are "First L.".
  - Minors, students and residents at school-board meetings are never named, quoted or tagged. Their turns are never
    sent to Jev, and they get no side row. This is the rule `speaker_stance.py` already follows.
  - No sensitive trait is tagged.
    - For health care, homelessness and jobs, every unit and turn first goes through the individual-case pre-screen
      that the proposition path uses (`episodes.split_episodes(sensitive=True)` in `screen_propositions.py`).
    - A speaker who describes their own illness is dropped before the read.
  - No resident is linked across meetings. No voice profile of the public is kept (#1251 condition).
  - The Open Publica `evidence_quote` and `evidence_segment_ids` stay in bronze.
  - Jurisdiction evidence taken from captions stores a place name and an offset, never the speech itself.
  - Fix #3003 and #1281 before serving more names.
- **Engineering rules.**
  - Transforms are in dbt, including the JSONB extraction from Open Publica `raw`.
  - New Python goes in `packages/` as `python -m` CLIs, never in `scripts/`.
  - Every served model declares a primary key, foreign keys, `state_code` and `state`. Run
    `python -m models.odcs --write` after a served schema change.
- **Rebuild safety.** Every dbt rebuild in this plan follows the Stage 0 checklist. That applies to the
  `meeting_speaker_turn` key change, the `meeting_body` and `int_meeting_body__matched` extensions, and the new marts.
  Until #3015 lands, nobody rebuilds `meeting_speaker_intro` or `int_meeting_comment__turns`.
- **GPU.** GPU work runs only on the owner's Colab, with an explicit yes per run. Before and after each run, read the
  usage (`gpu_run` rows and the Colab units). Record the cost in the issue. Check the Colab balance with the owner
  first, because the units are shared with health-transformation-lab-nlp.

## 4. What happens to the pasted plan

| Pasted plan item | Decision | Why |
| --- | --- | --- |
| Stage 1: Jev triage on captions | **Kept, changed** | Jev already reads captions. Build the free pre-filter the design specifies (design 1.9: no comment cue, no vote words and no decision means cheap questions only) instead of a new gate. Add the "3 chunks or 120 s" signal only if a calibration shows it beats phrase hits. "Jev confidence ≥ 0.70 for topic presence" does not exist today. |
| "Top 6 + Next 30" (36 topics) | **Changed** | The repo has no such list. It has 7 active topics (`topic_activation.csv`), a 14-topic speaker pilot, and 15 topics with fixture-scored propositions. Together these make 23 distinct topics. One seed, `topic_plan`, records the owner's 30 (D1). |
| Stage 2: Gemini 3.1 Flash-Lite audio | **Kept, changed (owner reversed D3 on 12-10)** | It becomes Stage 3 (section 4c). It reads the whole meeting (pay once), not only meetings that pass a topic gate. It returns verbatim turns, so later topics are reread from stored text, never from audio again. Side is read per sub-question with no "neutral". Names are said only when heard, never guessed from a roster. Residents' full names stay in bronze. The audio price is corrected below. Gemini reads the public YouTube URL itself, so we download and store no audio. |
| Turns with `s` (name), `role`, `sent` incl. "neutral" | **Changed** | Role is kept. Side is read per sub-question, never per turn. Below 0.8 it is unclear, and it is never "neutral". Residents are served as "First L.", and minors are never named. |
| Decisions / outcome block | **Kept** as the existing v4 outcome axis | Outcome sits in its own table, apart from side. It is checked against minutes (#1793). |
| Public vs official side kept separate | **Kept** | This matches the v4 public and officials axes. An official's own side is read only for roster-confirmed officials (#1460), from a roster of the confirmed jurisdiction. |
| Missed-items audit | **Changed** | It feeds the existing descriptive-only theme list and the topic seed. No new model call. |
| Stage 3: Haiku reconcile + news web search | **Deferred** | Speakers are reconciled in dbt from turns and rosters. News waits for a separate decision (D9). |
| Stage 4: Sonnet deep dives, divergence score | **Dropped for now** | The unit path does not read officials' sides yet. Any divergence claim needs shares and floors. |
| 2-hour slices for long meetings | **Not needed** for text | Text paths have no slice problem. An audio pilot would also have to reconcile speaker labels across slices. |
| 20-meeting calibration, timestamp drift check | **Kept** for the audio route (Stage 8) | This was the right instinct. It now runs against labels a person has confirmed. |
| Body and jurisdiction (owner addition) | **Added as Stage 1** | The pasted plan does not cover it. A wrong place gives a wrong roster, a wrong body and a wrong map. |

**Price check of the pasted plan.** Checked against official pages read on 2026-12-10, and against the claude-api
skill for Anthropic prices:

| Claim | Status |
| --- | --- |
| Haiku 5.5 at $0.10 in / $0.50 out per million tokens up to 100k tokens, batch at half | Correct |
| Sonnet 5.5 at $2 / $10 per million tokens | Correct |
| Web search at $10 per 1,000 searches | Correct |
| Gemini audio at 32 tokens per second | Correct |
| 65,536 maximum output tokens | Correct |
| `content_layers` exists | Correct, but it sits inside a `processing` object, not at the top level |
| Gemini audio at $0.0144 per hour | **Wrong.** Batch audio input is $0.25 per million tokens. One hour is 115,200 tokens, so input alone is $0.0288 per hour. |
| "Sonnet 1.05M context" | **Mixed up.** 1,048,576 tokens is Gemini's input limit. |
| 21k output tokens per hour | **Unmeasured** |

## 4a. Sub-questions for health care and jobs (owner, 2026-12-10)

Health care and jobs had no sub-questions, so their maps could show presence only. The owner approved four each. Each
is one action with a fixed direction ("for" means for the verb phrase), in the v4 registry format
(`packages/llm/src/llm/typesafe/propositions.py`).

Two of them already exist on other topics, so we reuse those readings rather than pay to read the same thing twice:

- Fluoride is `water-fluoridation.p1-fluoridate` ("fluoridate community drinking water").
- Incentives are `local-taxation`'s abatement sub-question ("approve the named local tax abatement or tax incentive").

Showing them on the health-care and jobs maps needs a small registry change: a curated topic can list a sub-question
owned by another topic (issue 27).

**Access to health care** (scope: medical, dental and oral health, mental health, addiction)

| Short name | "For" means for… | Kind | New or reused |
| --- | --- | --- | --- |
| treatment-siting | allow an addiction treatment, methadone or recovery facility at the proposed location | siting | New |
| fluoride | fluoridate community drinking water | policy | Reused: `water-fluoridation.p1-fluoridate` |
| crisis-response | send mental health clinicians to crisis calls, instead of or alongside police | policy, pilot outcome allowed | New |
| harm-reduction | allow or fund syringe services, naloxone distribution or other harm-reduction programs | policy | New |

- **Leave out:** city staff health-insurance renewals, routine health-department reports, and personal stories with no
  proposal.
- **Privacy:** a speaker who describes their own illness or addiction is dropped by the individual-case pre-screen
  before the read. The condition is never tagged.
- **Worked example:** "We need treatment, just not next to the school" is against treatment-siting.

**Jobs and workforce** (scope: job training, AI reskilling, data center jobs, chambers of commerce)

| Short name | "For" means for… | Kind | New or reused |
| --- | --- | --- | --- |
| incentive | approve the named local tax abatement or tax incentive | policy | Reused: `local-taxation` abatement |
| clawbacks | require job, wage or local-hire targets, with clawbacks, in incentive deals | policy | New |
| labor-standards | require prevailing wage, local hiring or a project labor agreement on public or subsidized projects | policy | New |
| job-training | fund a local job training, apprenticeship or reskilling program, including AI reskilling | policy | New |

- **Leave out:** city job vacancies ("we're hiring officers"), staff pay raises, the unemployment rate in passing, and
  job fairs that are only announced.
- **Worked example:** "Approve it, but only with clawbacks" is for incentive and for clawbacks.

**Incentive deals are linked to the topic (owner, 2026-12-12, #3347).** The topic's keywords covered training, job
fairs and job counts, but three of its four questions are about incentive deals, the ones residents come to oppose. So
an abatement or incentive meeting was rarely linked to Jobs and workforce and never read for those questions. In
Alabama, 40 of 68 read jobs meetings had public speakers, but only 3 had a public side on a jobs question. The keywords
now add tax abatement(s), abatement agreement, tax incentive(s), incentive agreement, incentive package, economic
development agreement, economic development incentive, megasite, prevailing wage, project labor agreement, clawback and
payment in lieu of taxes. The two-phrase rule stays. On the 12 Dec warehouse, Alabama 2026 jobs transcripts go from
88 to 138, and all 2026 from 4,926 to 6,849. "Industrial park" (landscaping and drainage bids) and "industrial
development board" (board appointments) were tried and left out as mostly noise.

**How often they come up.** Stored transcripts whose text has each sub-question's key words anywhere (SQL, 12-10, on
`gold.event_documents`). There are 356,702 transcripts: 68,842 since 2025-12-01 and 11,049 from Alabama. These are
upper limits, not meetings with an item:

| Sub-question | All | Since Dec 2025 | Alabama |
| --- | --- | --- | --- |
| treatment-siting (methadone, detox, addiction treatment facility) | 10,014 | 2,127 | 120 |
| fluoride (fluoride, fluoridation) | 1,365 | 296 | 32 |
| crisis-response (mobile crisis clinician, crisis responder) | 22,201 | 5,979 | 287 |
| harm-reduction (syringe, naloxone, Narcan, harm reduction) | 5,737 | 1,349 | 72 |
| incentive (abatement; "abatement" also matches nuisance abatement, so far too high) | 61,831 | 14,038 | 2,044 |
| clawbacks (clawback) | 1,696 | 512 | 41 |
| labor-standards (prevailing wage, project labor agreement) | 24,776 | 6,111 | 172 |
| job-training (apprenticeship, reskilling, workforce development) | 38,954 | 10,492 | 694 |

- **Fluoride and clawbacks are thin**, especially in Alabama (a few dozen transcripts at most).
- They are still added. Reading a side is the cheap step, and the map shows sides only where a sub-question passes G7
  and the floors: 20 recorded meetings and 3 topic meetings per place and period.
- Below the floors, the map shows the plain count or says there aren't enough meetings to compare. Fluoride may show
  sides only nationally or in a few states.
- G7 needs 8 clear "for" and 8 clear "against" items per sub-question. Thin sub-questions take those from all states.

## 4b. A place to map for every topic, and mentions linked to meetings (owner, 2026-12-10)

**Locations layers.** Every Tier 1 topic gets at least one locations layer. A layer is dots the reader picks with
`?layer=`, one layer at a time (AGENTS.md "One thing at a time"; `web_app/src/components/stance/mapLayer.ts`). Five
topics have one today. Two do not:

| Topic | Locations layer | Source table (rows, SQL 12-10) | Linked to meetings today |
| --- | --- | --- | --- |
| data-centers | Data center sites | `gold.data_center_site` (2,379) | **Yes.** `data_center_meeting_mention` has 39,844 passages, 4,724 of them linked to a site. `data_center_project_mention` has 229. |
| license-plate-readers | Flock and other ALPR cameras | `gold.alpr_camera` (148,125) | No |
| homelessness-and-shelters | Shelters and homeless resources | `gold.homeless_resource` (191,100, health centers included) | **Yes.** `place_meeting_mention` (2,910), with `place_kind` = `homeless_resource` |
| access-to-health-care | HRSA health centers | `homeless_resource` where `resource_type` = `health_center` | Not separated from the shelter mentions |
| jobs-and-workforce | American Job Centers | `gold.job_resource` (2,130) | No |
| short-term-rentals | **None yet** | Proposed: city short-term rental permit or registration lists, where the city publishes them as public record | No |
| traffic-safety | **None yet** | Proposed: NHTSA FARS fatal crash locations (federal, public domain). Add speed and red-light camera sites if a public source is found. | No |

- **Never scrape listing sites** (Airbnb, Vrbo) for the short-term rental layer. Their terms forbid it, so we use
  government permit lists only (AGENTS.md "Scraping"). Which Alabama cities publish such a list is not checked.
- A topic with no layer yet keeps Comments as its only layer. Nothing is invented to fill the gap.

**Places mentioned in meetings.** Extend `place_meeting_mention` to every layer, with a new `place_kind` for each:
`data_center_site`, `alpr_camera`, `health_center`, `job_center`, `str_permit` and `crash_site`.

- The method stays as it is today: deterministic, no AI, a distinctive name matched as a whole phrase, in a meeting of
  the place's own city or county.
- Cameras and crash sites rarely have names. They match on the street or intersection plus the vendor or topic words
  (for example "Flock" near a street name). That match is weaker, so it is shown as "mentioned near" and scored in
  G11 before it is served.
- **Pay once:** the match is SQL over every stored transcript, whatever the topic, so it costs nothing to widen.
- Only meetings with `check_status` = `confirmed` can link to a place. A wrong town would otherwise link to the wrong
  site.
- A site page lists the meetings that mention it, each with a jump link to the time. A meeting page lists the sites it
  mentions.

**People and leaders mentioned.** Add `person_meeting_mention` for people named in a meeting, not only those who speak.
Examples: "Commissioner Smith's motion", "the mayor's plan", "Senator Jones wrote to the council".

- **Who can be linked:** people in a public role only. That means officials and staff acting in their role, from the
  roster of the confirmed jurisdiction (`body_membership`, `contact_official`, `person_government`), plus state and
  federal officials we already hold.
- **Organizations** are already linked by `business_mention` and `topic_company_mention`. They stay as they are.
- **Never linked:** private residents mentioned by name, minors and students. A mention of a resident is not stored
  in any served table (AGENTS.md "Privacy and data ethics").
- **Method:** deterministic first. A title plus surname ("Mayor Jones", "Commissioner Smith") or the full name of a
  roster member is matched as a whole phrase in a meeting of their own jurisdiction. Surnames alone never match.
- **Depends on rosters** (#1472), which are thin in Alabama, so local coverage grows as rosters are filled. Its share is
  reported per state, never shown as complete.
- **Pay once:** SQL over every stored transcript. No model call. A Jev check is an option only for ambiguous matches,
  with a cap and the owner's yes.

**Gate G11 (mentions).** Of served place and person mentions, the share a person confirms as right. Set: 50 per
`place_kind` and 50 person mentions, from Alabama first. Bar: at least 90% for named places and people. "Mentioned near"
matches are scored separately and served only at 85% or more.

## 4c. The Gemini pass: two passes, checked against comparison transcripts (owner, 2026-12-10)

This section was rewritten after the one-meeting smoke test on 2026-12-10 (#3042). The meeting was Athens AL City
Council, 2026-04-27 (`eNWbpVhnGDk`, 124 minutes). It cost about $0.23 in total, inside the owner's $0.50 cap. Full
results are in the #3042 comment.

### What the test proved

| Finding | Evidence (12-10) | Design rule |
| --- | --- | --- |
| The audio-only layer on a YouTube URL invents the transcript | `content_layers: ["audio"]` was billed as video at 25 tokens/s, but returned "the word of God…" and "the world of space…" where the captions have the roll call | **Never send `content_layers` for YouTube.** A bigger model won't fix this: it is the ingestion, not the model. |
| One frame every 20 seconds works and is cheap | `fps` 0.05: about 29 tokens/s (default 1 fps: 91). The roll call matched the captions word for word, within 1 s. | Send `processing: {type: static, fps: 0.05}`. On-screen nameplates may also be read; **unverified**. |
| Long synchronous calls get cut off | A 92-minute synchronous request dropped after about 45 s | Use `background: true` and poll. Each 30-minute slice took 10 to 40 s. |
| One reply asking for everything truncates and contradicts itself | 1,551 words (11% of the captions' 13,638), ending before the public hearing. It had 4 invented "for" speakers, and a summary saying "approved" while its items said "no_vote". | **Two passes** (below). A bigger model doesn't fix truncation either. |
| Transcript-only slices are complete | 30-minute slices with `max_output_tokens` 65,536 gave 12,399 words (91%), 1,043 turns (158 public) and residents named from their own introductions, for $0.10 interactive. 339 of 408 substantive lines match a caption line. | Pass 1 asks only for verbatim turns |
| The model can't add slice offsets reliably | Median offset from the captions was 0 to 6 s in some parts and +578 to −882 s in others | Ask for **slice-relative** `MM:SS` (00:00 to 30:00), add `slice_offset_sec` in code, and snap to caption cues where they exist |

### Pass 0: comparison transcripts (owner, 2026-12-10)

For every meeting we read, first collect every transcript we can get for the same recording, from our primary source
and from Open Publica where available. Keep each in bronze, untouched:

- **YouTube captions** (`bronze_event_youtube_transcript`): stored for 301,936 videos (SQL, 12-10). Fetch any that are
  missing under the existing caption rules (cookies before a proxy, VPN rules, one home-line retry; memory notes).
- **Open Publica transcript and speaker numbers** (`bronze_openpublica_transcript`): 62,811 transcripts.
  - Only 1,178 Open Publica meetings share a YouTube `video_id` with ours (SQL, 12-10). Most Open Publica video is on
    archive.org (55,343 of 65,231 meetings), so for most meetings the two sources are different recordings.
  - Gemini reads an archive.org video only through the Files API, which means downloading and uploading the public
    file. That is a separate decision (D16).
- **Minutes or agenda text** where we hold them (#1793), for outcomes.

The comparison transcripts are used to:

1. **Snap timestamps.** Each Gemini turn is aligned to the caption cue with the best word overlap within ±15 minutes,
   and takes its start time.
2. **Gate completeness.** Gemini's word count must be at least 80% of the caption words on the same recording, or the
   slice is re-run once and then flagged.
3. **Catch invented text.** At least 70% of substantive Gemini lines (6+ content words) must match a caption or Open
   Publica line, or the meeting is held back.
4. **Check speakers.** Where Open Publica speaker numbers exist for the same recording, turn changes are compared (G4).
5. **Fall back.** A meeting Gemini can't read still has its captions and Open Publica turns for the text routes.

### Pass 1: diarized transcript (Gemini, once per meeting, whole meeting)

- **Model:** `gemini-3.1-flash-lite`, the public YouTube URL, `fps` 0.05, 30-minute slices
  (`processing.start_offset` / `end_offset`), background mode, `generation_config.max_output_tokens` 32,768 a
  30-minute slice (changed from 65,536 on 12-10, #3080 review). The 199 slices saved by the pilot, Athens and Alabama
  runs wrote at most 12,619 output tokens (median 8,506) and no thinking tokens, so 32,768 is 2.6 times the largest.
- **The cap holds in the worst case.** Before each slice is sent, its worst case (the video at the audio rate and the
  full output cap, about $0.076 for 30 minutes) is added to what is already committed: real spend on disk, this run's
  slices, and any request that may have been billed without a reply (a dropped POST that was retried, a timed-out
  poll), each at its worst case. If the sum would pass the cap, the run stops before sending, keeps the slices already
  paid for and writes the partial transcript; a rerun reuses them. A batch stops at that meeting.
- **OpenPublica recordings (#3217, 2026-12-11).** A meeting OpenPublica holds with no YouTube copy (`video_id`
  `openpublica:<meeting_id>`) is read from its archive.org copy (`bronze_openpublica_meeting.video_url`). Its batch
  entry is `{"video_id": "openpublica:<id>", "media_url", "place", "state", "date", "minutes"}`, plus `fallback_url`
  (the government's Granicus or CivicClerk page) read only when archive.org has no copy.
  `llm.gemini.openpublica_audio` downloads only the audio, politely: the item's smallest MP3 derivative from the
  archive.org metadata API, under the `open-navigator` name, one request at a time; a 403, or a second 429, stops
  the whole batch. A file ffmpeg reads remotely is checked first (same 403/429 rule; an HTML page or JSON is refused). A
  download archive.org drops part way resumes from its last byte (HTTP Range, at most 3 times, with waits), ffmpeg
  reconnects the same stream, and audio shorter than 95% of archive.org's listed length (or 80% of the meeting's listed
  minutes) fails the meeting as `download incomplete` rather than passing a partial meeting as whole (#3231).
  **Server errors, video files and disk space (#3552, 2026-12-14).** A 500, 502, 503 or 504 from archive.org or a
  government host is tried again after 30, 90 and 180 seconds (longer if the host's Retry-After asks), still one
  request at a time; after that the meeting fails with class `media` and the batch goes on to the next meeting. The
  error body is read before it is raised, so the batch's failure handler never crashes on it (one archive.org 502 on
  2026-12-14 ended a batch with 311 meetings unread). A disk error fails only that meeting too. A 403 or a second 429
  still stops the batch, and the exit codes for a used free quota or a missing key are unchanged. An archive.org item
  with no audio derivative, and any media link that names a file (`.mp4`, `.m4v`, `.mov`, `.webm`, `.mkv`, `.mpg`,
  `.mp3`, `.m4a` and similar), is downloaded whole with Range resume, its audio is extracted locally, and the video is
  deleted at once: a 1.2 GB recording took about 10 minutes to download and 38 seconds to extract, against 25 to 50
  minutes streamed through ffmpeg. ffmpeg reads a recording remotely only for a stream (HLS `.m3u8`) or a page that
  gives no file. No download starts, or goes on once the host announces its size, if it would leave less than 20 GB
  free on the disk that holds the meeting's work folder.
  ffmpeg cuts it into the same 30-minute slices (mono 16 kHz MP3), each slice is uploaded through the Gemini Files
  API and sent as an `audio` input with the same prompt, output cap and cost accounting, and the upload and the local
  audio are deleted when the run ends (an upload whose request is still unresolved is kept; it expires in 48 hours).
  If the connection drops or times out, Pass 1 logs and retries the free upload after one second, then after two
  seconds (#3273). It stops on an HTTP refusal. These retries never repeat the paid transcription request.
  The audio is billed at 32 tokens a second, so a slice's worst case uses that
  rate (`AUDIO_TOKENS_PER_SECOND`), not the 29 a second of a YouTube video. The YouTube path is unchanged.
  A simple duplicate guard reads a meeting once, until #3218's `meeting_key` matching replaces it. OpenPublica's
  dates are often wrong, so `python -m llm.gemini.openpublica_audio meetings --scores <side_vote_score.jsonl>
  --topic-id <id> --out <file>` looks for a read YouTube meeting (a `passed`/`failed_checks` row in a progress file)
  of the same place within 3 days of any date the meeting carries (its listed date, OpenPublica's, the spoken date,
  the date in its title), then compares the spoken lines: the share of the shorter transcript's 6-word runs found in
  the other (OpenPublica's transcript against the YouTube copy's Pass 1 transcript). At 0.15 or more the meeting is
  `duplicate` and the batch skips it as `skipped_duplicate`; at 0.03 or less against every copy in the window it is
  `unique`; anything else, or no text to compare, is `unclear` and is read last, so only when the cap allows. A date
  alone never skips a meeting. On the 22 Alabama data-center meetings (12-11) the copies scored 0.68 to 0.75 and
  every other pair under 0.01. One same-date YouTube meeting was a different meeting (overlap 0) while the real copy
  was dated a day later, and one copy was missed by the exact date (the YouTube copy is dated March 4, OpenPublica
  March 3). `load_pass2` loads them under `openpublica:<id>`;
  `meeting_reading` places them on the government `meeting_openpublica` lists and gives the recording URL as
  `video_url`, and the map's quote and vote links open `/meetings/openpublica/:id`, not the YouTube player.
- **Reservations live on disk (12-10, #3080 review).** Each request is written to a `transcribe-…-pending.json` file
  before it is sent and settled once its reply or final state is saved, or the API refuses it. Real spend on disk
  counts what is left at its worst case, so a timed-out poll, a dropped POST, a crash or a reboot still counts on the
  next run. A slice that ends without completing has its final state saved as `…-ended.json` and is priced from its
  usage (one did: an `incomplete` slice wrote 65,532 tokens under the old 65,536 cap, $0.12, and before this fix was on disk only in a poll
  trace, which real spend on disk now also reads). A standalone `transcribe` counts the video's earlier spend against
  `--cap-usd`, and `smoke` cuts the video at `--minutes` with `end_offset`, as its worst case assumes.
- **A dropped request stays counted (12-10, #3080 review round 4).** The pending file lists only the interaction ids
  not yet settled, and settling a reply removes its id. A POST that dropped and was retried (sent twice, one id)
  therefore leaves the dropped request at its worst case on disk after the retry's reply is saved, for good: nothing
  can prove it wasn't billed. A slice whose real cost is over its reserved worst case (more than 29 video tokens a
  second) stops the run after that slice is saved (exit 4, `over_worst_case_slice_second`; a batch marks the meeting
  `stopped_over_worst_case` and stops), because every later reservation would be too low. A standalone `analyze`
  counts the video's spend on disk against `--cap-usd`, as `transcribe` does; a batch hands it the whole cap and the
  batch's spend.
- **Cost-cap edges (12-10, #3084).** A slice that ends incomplete (`InteractionEnded`) is held to the same stop: its
  real cost over its worst case ends the run with exit 4 too. Every run's pending, poll and ended files carry a
  per-run suffix (process id and random), so a rerun in the same second never overwrites a crashed run's pending file.
  `smoke` counts the video's spend on disk against `--cap-usd`, as `transcribe` does. `stopped_over_worst_case` does
  **not** hold across a rerun: a batch rerun runs that meeting again with the same per-second assumption, so fix
  `VIDEO_TOKENS_PER_SECOND` before rerunning it.
- **Claude calls are held on disk too (12-10, #3080 review).** Each Pass 2 call writes a `pass2-…-<model>-pending.json`
  at its worst case (the prompt plus the 16,000-token output cap) before it goes out, settles it with its cost when the
  call ends, and drops it once the report is saved. A kill during the Sonnet re-run therefore leaves the paid Haiku
  call and the Sonnet worst case counted for the next run. The client sends with `max_retries=0`: only a request the
  API refused with an error status before any output (429 or 5xx) is retried, which costs nothing. A call that fails
  with no usage is counted at its worst case, and that includes an error event in the middle of a streamed reply,
  which the SDK raises as a status error on the 200 response.
- **Pricing.** Rates come from `llm/usage/prices.yaml` only. The Interactions API reports a YouTube URL's input as one
  `video` count (frames and soundtrack together; no `audio` count in any of the 199 saved replies), and at `fps` 0.05
  it is nearly all soundtrack, so `video` tokens are priced at the audio rate ($0.50 per million interactive), the
  upper bound. Text tokens are priced at the text rate ($0.25).
- **Prompt:** place, date, the roster of a confirmed jurisdiction (only to spell names that are heard), and Jev's
  flagged topics as hints. It asks only for verbatim turns, one per line: slice-relative `MM:SS` | speaker label |
  role (`official`, `staff`, `public` or `unknown`) | name only if heard, with how | text. It asks for no analysis.
- **Code adds:** `slice_offset_sec`, the caption-snapped `t0_sec`, and a stable `turn_id`. Speaker labels are joined
  across slices by heard name and role. Where they can't be joined, they stay slice-local and are marked so.
- **Stored whole in bronze.** Full names and verbatim text stay there. Before anything is served, residents become
  "First L.", and street addresses, phone numbers and emails are stripped from text (G10). Possible minors and
  individual cases are flagged and suppressed downstream.
- **Cost:** measured $0.10 interactive for 124 minutes (210,587 in / 33,970 out) at the video rate; $0.15 with input
  at the audio rate (12-10 correction). Batch would be about half. Whether
  the Batch API accepts YouTube input with `processing.fps` is **unverified**: check it on the pilot's first batch.
  The code is built (#3098): `python -m llm.gemini.audio_extract submit --meetings <file> --cap-usd <x>` and
  `collect --job <id>` (`llm.gemini.audio_batch`) send the same 30-minute slices and prompt as `transcribe` through the
  Batch API, in the `generateContent` shape (`file_data` URI plus `video_metadata` with `fps` and offsets). Each slice's
  worst case at the batch rate is reserved on disk before the job exists, a collected reply is saved as
  `transcribe-<stamp>-<start>-raw.json` with `api_mode: batch` (`spent_on_disk` prices it at the batch rate), and a job
  that ends without results keeps its reservations. On the 199 slices of the 60 measured meetings, Pass 1 cost $6.76
  interactive, so $3.38 at the batch rate (both rates in `prices.yaml`). **Verification run: waiting on the owner's
  yes.** It sends the first 30-minute slice of two meetings longer than 30 minutes (`minutes: 30` in the list, cap $0.20), so the
  reported input shows whether `start_offset` and `end_offset` are honoured (about 1,800 seconds of tokens, not the whole video), because the 29 video tokens a second behind every
  worst case was measured on the Interactions API, not on the batch path. `--cap-usd` holds when the real batch usage is
  at or under that reservation; `collect` exits 5 if a slice cost more or read more input tokens than reserved, and
  `submit` then refuses until `VIDEO_TOKENS_PER_SECOND` in `audio_extract` reaches the highest rate the job observed (stored
  as `observed_rate`, printed in the refusal). A reply or empty response that came back with no usage keeps its worst case
  and `collect` exits 6. A slice still held by an unsettled job is not sent again. A meeting listed twice is sent once. A slice billed for more output plus thinking tokens than its `max_output_tokens` is
  `blocked_output_overrun` (#3146): `collect` exits 5 and `submit` stays refused whatever `VIDEO_TOKENS_PER_SECOND` is,
  because a rate raise doesn't fix an output overrun. Once the operator has checked such a slice, or a kept reservation
  (`failed_no_usage`, `saved_no_usage`, a slice missing from a partial result, a job that ended without results), in the
  Google console, `python -m llm.gemini.audio_extract release --job <id> [--key <video_id>:<start>] [--dry-run]` lists
  what the job holds and, without `--dry-run`, settles each reservation, clears each overrun and logs it in the manifest's
  `release_log`. It refuses a job that isn't collected (exit 3: its requests may still be billed) and exits 2 for an
  unknown job or slice. `submit` writes the manifest with every reservation and no job name before it creates the job, so
  a crash in between leaves a job that `collect` names as lost (exit 3) and `release` can settle after a console check. The run records here whether YouTube URL input is accepted in batch and what it
  is billed. If accepted, `batch` switches to submit and collect by default; if not, this section says so and the code
  stays interactive.

### Pass 2: analysis from the stored transcript (text only, no video)

- **Input:** the stitched Pass 1 transcript, about 34k tokens for 124 minutes (measured Pass 1 output), plus the Tier 1
  sub-questions.
- **Output** (`response_schema`):
  - `items` / `votes`: `t0_sec`, citation, mover, seconder, tally and outcome;
  - `sides`: per speaker and sub-question, `for`, `against`, `asked_question`, `no_side` or `unclear` (no "neutral"),
    each with a **required verbatim quote and its `turn_id`**. A side whose quote is not found in the stored turn is
    dropped in code.
  - `summary`: title and 2 to 3 sentences.
  - `missed_items_audit` and `newsworthy_queries`.
- **The summary can't contradict the votes.** The `outcome` shown with a summary is derived in code from the `votes`
  array, not taken from the model's prose. A summary that states an outcome different from the derived one fails G13
  and is regenerated once.
- **The outcome follows the tally (12-10, #3080 review).** When a vote has a tally, passed or failed comes from it
  (more ayes than nays passes, a tie fails). A stated passed or failed that the tally contradicts is a contradiction:
  the answer is re-run on Sonnet, and if Sonnet still disagrees the meeting fails the checks and goes to review. A
  supermajority vote or a chair's tie-break is therefore reviewed, never kept on the model's word. Tabled, continued
  and withdrawn stand as stated. A vote on an item the answer doesn't list is also a problem. Re-checked offline on the
  60 saved answers (pilot, Athens, Alabama): none contradicts its tally, so no stored result changes.
- **Votes of the wrong shape and disagreeing votes on one item (12-10, #3080 review round 4; #3083).** `votes` that
  isn't a list (a dict keyed by item), a vote that isn't an object, and two votes on one item whose outcomes differ
  (`I<n>: <k> votes disagree (<outcomes>)`) are each a problem that escalates to Sonnet, and if Sonnet answers the same
  way, to the review queue; the item with disagreeing votes is served as `unclear`, never one of the two picked, until a
  person or a motion-level schema settles it. Real meetings can have two true outcomes on one agenda item (an amendment
  fails and then the main motion passes, or a motion to table is followed by a later vote); the review page
  (`llm.gemini.pass2_review`) shows the disagreement note beside the `unclear` stamp so the reviewer sees why it was
  flagged.
  - **Decision on motion-level outcomes (#3083):** keep one derived outcome per agenda item for now rather than adding a
    separate motion-level schema. Re-checked offline on the 72 saved answers, only one meeting tripped the check
    (`lyDaKVSvZD8`, item I8: `unclear` and `passed`), so the extra prompt and table complexity is not yet warranted. If
    disagreeing-vote items grow to a meaningful share of reviews, open a dedicated schema issue to model one outcome per
    motion.
  - **Waiting on the owner (paid rerun):** `lyDaKVSvZD8` item I8 is listed here as waiting on the owner's yes for a paid
    Sonnet rerun, never rerun by an agent on its own.
- **Review page names.** In quotes from anyone but officials and staff, a self-introduced full name ("my name is Jane
  Doe", "I'm Jane Doe", "Good evening, Jane Doe from ...", "Mr. Chairman, Jane Doe, ...", "Jane Doe, 123 ...", "Jane
  Doe speaking"), a full name that opens the quote before a comma, full stop or colon ("Jane Doe, I'm against this.",
  heard name or not), a name the speaker gives someone else ("my neighbor Jane Doe"), and the turn's heard name become
  "First L." A one-word heard name is a first name: "Jane" heard makes "Jane Doe" "Jane D.", not "J. Doe". A child's full name and a spelled-out name are removed, and so are 7-digit phone numbers and "I live at
  1234 Elm". It is a pattern rule (`shorten_names` lists the patterns), so an unusual introduction can still get
  through. Topic chips use the names in `curated_topics.csv`.
- **Model: Claude Haiku 5.5 (owner, 2026-12-10).** Pass 2 is reading and quoting from text we already hold, which
  Haiku does well and cheaply. A meeting goes to Sonnet 5.5 only when Haiku's answer fails a check made in code: a side
  quote not found in its turn (G7), a summary that contradicts the votes (G13), or JSON that doesn't parse. The pilot
  reports how many meetings needed Sonnet; if it is more than 1 in 5, we look again. Costs at about 34k in / 4k out
  per meeting (verified prices, 12-10):

  | Pass 2 model | Interactive | Batch | Use |
  | --- | --- | --- | --- |
  | `claude-haiku-5-5` | $0.0054 | $0.0027 | Every meeting |
  | `claude-sonnet-5-5` | $0.108 | $0.054 | Only meetings Haiku fails |

  Gemini 3.8 Flash was considered and dropped: about 7 times Haiku's cost, and its rates double on 2027-01-01. Gemini
  3.1 Flash-Lite contradicted itself in the one-shot test. If the Claude credit runs out, Pass 2 waits for it: the
  stored Pass 1 transcript is not paid for again.
- **Pay once:** a new topic or sub-question later re-runs only Pass 2 on stored text.

### Pass 2 cost levers (12-10, #3097)

Over the 60 meetings read so far, Pass 2 cost $2.14 in Claude: 17 Sonnet re-reads cost $1.753 (82%), 60 Haiku reads
$0.390. What the code now does about it:

- **Retry before escalating.** A dropped connection, a timeout, an empty reply or a reply with no JSON in it is
  repeated once on the same model. Only a reply that parsed and failed a content check (quote, speaker, outcome from the
  votes, an orphan vote, the summary) goes to Sonnet. A second failure of the same kind stops the meeting for the
  operator instead of escalating. Each retry is counted at its worst case under `--cap-usd`: the up-front worst case is
  now Haiku and one retry plus Sonnet and one retry. Of the 17 Sonnet re-reads, **5 (29%) were for the call failing, not
  the reading** (4 dropped streams, 1 reply with no JSON), $0.437 of the $1.753. Those become one more Haiku call
  (about $0.006) each.
- **Cached prefix.** The instructions and the 26 sub-questions are one system block marked `cache_control`; the
  transcript, which never repeats, is not cached. It is small: about 1,700 tokens, 4.6% of a 38,000-token prompt, so a
  read saves about $0.00016 a Haiku call. It is kept because it is free, but **the saving is negligible**; the
  transcript is the cost. `cost_usd` prices cache reads and writes separately from `prices.yaml`
  (`cache_write_usd_per_1m` is new: 1.25 times the input rate).
- **Message Batches.** `analyze-batch --videos <file> --cap-usd <x>` sends Pass 2 for many stored transcripts as one
  batch at half price, `collect-analyze-batch --batch-id <id>` checks the replies, writes the reports and submits
  retries and escalations as the next batch. Each request's worst case (batch prices) is on disk before the batch
  exists and counts in `spent_on_disk`; a follow-up whose worst case would pass the cap is not sent and its meeting is
  finished with `stopped_at_cap`. A collect that dies partway through can be run again (#3124): each manifest item
  in `data/cache/claude_batches/<batch_id>.json` records its own progress (`collected` once its result is settled,
  `finished` and `report_file` before its report is written), so a rerun settles nothing twice and writes no second
  report. A follow-up `create` that fails without a refusal (a dropped connection) may still have queued the batch,
  so its reservation is kept and listed on the item as `unconfirmed_pending_files`; the meeting's report carries it
  as `unconfirmed_batch_usd`, which `spent_on_disk` counts.
- **Reasons are always recorded.** A Sonnet attempt's `escalation_reasons` is why it ran (the failed checks of the
  attempt before it); 13 of the 17 had none (the Sonnet attempt's own checks passed). `attempts[]` also carries `kind`
  (first, retry, escalation), `problems`, `retry_reason`, `cache_read_tokens` and `cache_write_tokens`.

Estimated Claude cost per meeting, replayed on the 60 saved reports (output tokens derived from each reported cost; the
retried meetings counted at one more Haiku call plus the measured chance, 22%, that a Haiku reply fails a content
check):

| Case | Per meeting | 292 Alabama meetings |
| --- | --- | --- |
| Before (reported, interactive) | $0.0357 | $10.43 |
| New rule, interactive | $0.0311 | $9.08 |
| New rule, batch | $0.0156 | $4.54 |

The batch is the large lever (half price); the retry rule saves 13%; caching is about 0%. **The next lever is the
content failures:** 12 of the 55 parsed Haiku replies (22%) failed a check and cost a Sonnet read each ($0.05 to $0.19).
Most are `quoted sides failed the quote check (100%)`; a looser quote match, or asking Haiku again with the failed quotes
listed, is cheaper than Sonnet and is not part of #3097.

**Looser quote match (#3110).** `quote_in_turn` still tries the exact words first. A quote that fails is tried again
without spoken fillers (um, uh) and with a stuttered word said once, then piece by piece around an ellipsis, where
every piece must be in the same turn and in order. `same_speaker` ignores letter case (`s5` for `S5`). No invented word
passes. Measured with `recheck`-style replays of the saved Haiku first replies (551 replies, today's checks and
sub-question list): 43 failed any check before, 41 after; of those, about 10 failed the quote or speaker check. The
rest are vote and summary checks (`summary says I4 'passed', votes give 'no_vote'`), which this change leaves alone.
The 22% in #3097 came from the first 60 replies under the older checks and sub-question list, so that exact set cannot
be replayed; on the 551 the share reaching Sonnet is 7.5%.

### Cost per meeting and runs

**Measured base (12-10):** Pass 1 on the 124-minute Athens meeting used 210,587 input and 33,970 output tokens, for
$0.1036 interactive. That is about $0.00084 a minute.

**Re-priced from the saved replies (12-10, no new calls):** the pilot, Athens and the 39 Alabama data-center
meetings (60 meetings, 87.6 hours by their listed lengths, 199 Gemini slices) cost $4.56 in Gemini at the video rate,
or $6.76 with the video tokens at the audio rate, plus $0.12 for one slice that ended `incomplete` and was saved only in
a poll trace, plus $2.14 in Claude: **$9.03 in all, about $0.10 per video hour** ($0.079 Gemini, $0.024 Claude),
against $6.70 ($0.0765 per hour) at the old pricing. The per-meeting and run estimates
below were made at the video rate; Gemini's share is about 1.5 times what they show.

**Per meeting** of average length (73.8 minutes, the mean of the 7,666 YouTube meetings since 2025-12-01 that have a
known length, SQL 12-10):

| Part | Interactive | Batch (unverified for YouTube input) |
| --- | --- | --- |
| Pass 0 comparison transcripts (stored captions and Open Publica) | $0 | $0 |
| Pass 1 Gemini transcript | about $0.062 | about $0.031 |
| Pass 2 with Haiku 5.5 (about 20k in / 4k out) | about $0.004 | about $0.002 |
| Sonnet 5.5 re-runs, if 1 in 10 meetings fails Haiku's checks (about $0.08 / $0.04 each) | about $0.008 | about $0.004 |
| **Total** | **about $0.066 to $0.074** | **about $0.033 to $0.037** |

Jurisdiction and body checks, mention links, legislation links and locations layers are SQL rules, at $0 in model cost.

| Run | Meetings | Estimate |
| --- | --- | --- |
| Athens re-run (Pass 1 + Pass 2, interactive) | 1 | about $0.11 to $0.15 (owner-approved 12-10) |
| Pilot: the original calibration mix (10 Tier 1 hits led by Alabama data centers, 5 other-topic hits, 5 passing-mention false positives) | 20 | about $1.50 to $2 interactive, cap $3 (owner-approved 12-10) |
| All Alabama data-center meetings | about 112 | about $4 to $10 |
| YouTube meetings published since 2025-12-01 | 11,286 (SQL, 12-10) | about $370 to $420 batch, or $745 to $835 interactive; needs its own yes |

Every figure is re-priced from the pilot's measured tokens before the next run.

### How we know it works

The pilot is scored against labels a person has confirmed and against the comparison transcripts:

- completeness (≥ 80% of caption words);
- invented-text check (≥ 70% of lines matched);
- G4 turns, with drift after snapping at 10, 40 and 75 minutes;
- G5 role;
- G1 and G3 place and body heard;
- G7 sides, with every side quote found in its turn;
- **G13 summary:** every served meeting has one. A person checks 50 Alabama summaries against the recording. At least
  90% must have no wrong fact, no invented side, no private resident's name, and no outcome that differs from the one
  derived from the votes.

A gate that neither Gemini nor the text routes pass stays off the map.

### Code

`python -m llm.gemini.audio_extract` (#3042). As built, 2026-12-10:

- `smoke`: one interactive request for one meeting, refused when the estimate is over `--cap-usd`.
- `transcribe` (Pass 1): verbatim turns for the whole meeting in 30-minute slices, with slice-relative times.
- `restitch`: rebuilds a transcript from one run's saved slice replies, at no cost.
- `compare` (Pass 0 checks): snaps a stored transcript to captions and reports recall and match rate.
- `analyze` (Pass 2, `llm.claude.meeting_pass2`): summary, items, votes and quoted sides from the stored transcript on
  Claude Haiku 5.5, with code checks (quote verbatim and in the same speaker's turn, outcome derived from the votes)
  and one Sonnet 5.5 re-run when a check fails. It reads the 26 Tier 1 sub-questions from `tier1_subquestions()`.
- `recheck`: re-runs the Pass 2 checks on saved Claude replies, sending nothing.
- `analyze-batch` / `collect-analyze-batch` (#3097): Pass 2 for many stored transcripts through the Message Batches API
  (see "Pass 2 cost levers" below).
- `batch`: transcribe, compare and analyze a list of meetings under one cost cap. A rerun skips finished meetings and
  reuses saved slices, and the cap counts real spend already on disk.
  An entry with `media_url` is an OpenPublica recording (#3217, see Pass 1 above).
- `python -m llm.gemini.pass2_review` writes a review page of meeting moments with video links.

Runs so far: the 20-meeting pilot ($2.84), Athens ($0.23) and 39 Alabama 2026 data-center meetings (39 passed, $3.63).
Every reply stays under `data/cache/gemini_audio/<video_id>/`. Loading the Pass 2 reports into bronze and dbt moved to
#3076, and the home maps reading them to #3077. The Gemini batch `submit`, `collect` and the
`bronze_meeting_audio_extract_gemini` load were not built: Pass 2 reads the stored transcript, so the bronze grain is
the Pass 2 report (#3076).

## 4d. Cross-referencing the four types of local legislation (owner, 2026-12-10)

**The four types.** `gold.local_legislation` holds one row per item per government (#2827,
`legislative-item-model.md`). Its `item_subtype` has four values (SQL, 12-10):

| Type | Items | Alabama | With a jurisdiction | Passed or enacted |
| --- | --- | --- | --- | --- |
| Resolution | 15,487 | 1,199 | 14,828 | 14,581 |
| Ordinance | 7,789 | 289 | 7,522 | 5,709 |
| Ordinance amendment | 920 | 17 | 907 | 764 |
| Rezoning | 401 | 38 | 389 | 296 |

**Already linked:** the meetings that acted on an item. `gold.local_legislation_action` has 20,343 actions from Open
Publica vote items (17,983 items) and 7,314 from our own meeting analysis, `event_bill` (6,636 items) (SQL, 12-10).

**Not yet linked**, and added by this plan:

1. **Topic and sub-question.** Which Tier 1 topic and which sub-question an item is about.
   - First, a deterministic match of the topic keywords and the sub-question's item words on the item's title and
     action text.
   - Second, the Gemini pass (section 4c): when a meeting's `items` entry carries a citation that normalizes to the same
     number in the same confirmed jurisdiction, the item takes the topic and sub-question Gemini tied it to.
   - The titles are often Open Publica's AI-written labels, so G12 checks the links before they are served.
   - A title-only keyword count today, as a rough starting size (SQL, 12-10):

   | Topic | Ordinance | Amendment | Rezoning | Resolution | Alabama |
   | --- | --- | --- | --- | --- | --- |
   | data-centers | 27 | 2 | 1 | 20 | 2 |
   | license-plate-readers | 3 | 0 | 0 | 15 | 0 |
   | short-term-rentals | 33 | 1 | 0 | 5 | 5 |
   | homelessness-and-shelters | 28 | 6 | 0 | 39 | 5 |
   | traffic-safety | 58 | 5 | 0 | 55 | 23 |
   | access-to-health-care | 24 | 0 | 0 | 58 | 7 |
   | jobs-and-workforce | 41 | 3 | 0 | 129 | 40 |

2. **Every meeting that mentions it, not only the vote.** Residents often speak about "Ordinance 2026-14" meetings
   before it is voted on.
   - Apply the number rule from `int_local_legislation__mention` to every stored transcript and every Gemini turn, in
     meetings of the same confirmed jurisdiction.
   - A meeting page lists the items it mentions. An item page lists every meeting that mentions it, with a jump link to
     the time and the sides heard there.
   - **Pay once:** SQL over stored text, at no model cost.
3. **Outcome checked two ways.** Gemini's item outcome is compared with the recorded action (Open Publica vote or
   `event_bill`). A conflict is flagged and kept off the map until checked. This gives G8 a second known answer
   besides minutes.
4. **By type:**
   - **Rezoning → the place.** Link the rezoning to the parcel or site it covers, including `data_center_site` when the
     project name, address or parcel matches. Rezonings are often how a data center site is approved.
     `decision_nearby_data_center_site` already links decisions to nearby sites. Link to the government's official
     zoning map where one is published.
   - **Ordinance amendment → the law it changes.** `int_local_legislation__mention` drops the number of the law being
     amended today. Keep it as `amends_identifier` and link it to that item when we hold it. Link it to the codified
     code section too, under AGENTS.md "Public laws": politely, only the chapters a feature needs, the law's text and not
     the publisher's additions, with the source URL and date, and never for model training.
   - **Ordinance → the code chapter** it creates, under the same rule.
   - **Resolution → the company or grant** it approves, through `business_mention` and `topic_company_mention`. Many
     incentive deals (the jobs `incentive` sub-question) are resolutions.
5. **People.** The mover, seconder and votes from the Gemini `items` link to `person_meeting_mention` and to
   roster-confirmed officials (section 4b). Public-role people only.

**Gate G12 (legislation links).** Of served legislation links (topic, sub-question, meeting mention, place, amended law),
the share a person confirms as right. Set: 50 per type, Alabama first, pooled across states for rezonings and
amendments, which are rare in Alabama. Bar: at least 90%.

## 5. Accuracy gates, set before any scale-up

**The eval set.**

- Labels live in `bronze.bronze_eval_label` (section 7).
- The AI may draft labels. A label counts toward a gate only when a person has confirmed or corrected it
  (`label_status` = `person_confirmed` or `person_corrected`).
- **Anchoring check.** The owner labels a blind 20% of each gate set with no AI draft shown. The scorer reports
  agreement between the blind labels and the confirmed drafts. If agreement is below the gate's own bar, the confirmed
  drafts do not count.
- Each gate is reported with its n, per topic, and for sides per sub-question.
- **Where the items come from.**
  - Place and body gates (G1 to G3) use Alabama recordings.
  - Side and role gates (G5, G7) need both sides present. Alabama data centers have only 3 "for" comments, so G5 and
    G7 use a pooled set: data-center units from all states, plus Alabama traffic safety, short-term rentals and plate
    readers. A sub-question needs **at least 8 clear "for" and 8 clear "against" items** before its precision and swap
    test count.
  - The owner's 79-comment list is not an eval set. We hold 2 of its 10 meetings. It is used only in G9.

| Gate | What is measured | Set size (minimum) | Bar to pass |
| --- | --- | --- | --- |
| G1 Jurisdiction | Of recordings marked `confirmed`, the share filed under the right government | 100 Alabama recordings, plus a negative set: the 22 from #3008 and a stratified sample of 50 of the 179 `other_state` recordings | ≥ 97 of 100 correct. No negative-set recording is `confirmed` under the Alabama place it was filed under. (Moved with `override` evidence, or held back as `other_state`, both pass.) |
| G2 Body type | `body_type` correct | 50 Alabama recordings, stratified by `body_evidence` | ≥ 90% overall. Report title-guessed and LocalView rows separately. |
| G3 Body name | `governing_body_id` names the right body, and that body belongs to the confirmed jurisdiction | The same 50 | ≥ 85%, and 0 bodies of another jurisdiction (the TVA board under Scottsboro must fail) |
| G4 Turns | Open Publica speaker number or caption turn boundary matches the person's reading | 50 turns per source | ≥ 95% for Open Publica diarizer turns (#2968). Report `>>` turns separately, with no publish bar until measured. |
| G5 Role | Precision of `public` (official, staff and procedure are not public) | ≥ 100 turns per topic group, pooled | ≥ 90% precision. Report recall. The rule scored 36% on a Sonnet-labelled sample. |
| G6 On topic | The unit is about the topic | ≥ 20 speech units or 10 windows per topic | ≥ 85% (existing unit gate) |
| G7 Side per sub-question | Side at P ≥ 0.8 matches the person | ≥ 8 clear "for" and 8 clear "against" per sub-question, pooled | ≥ 85% precision and zero for/against swaps (existing stance gate). The proposition must also pass its fixture bar: `data-centers.p3-mitigation` fails today. |
| G8 Outcome | Outcome label matches the minutes | Conditional on #1793. Count the Alabama data-center meetings with minutes on disk first. Target 30 per topic, pooled across states if Alabama has fewer. | ≥ 85% |
| G9 Coverage check | Comments on the owner's 79-comment list that we hold and read with the right side | Every listed comment in meetings we hold | Report the number. There is no bar, but the map caption must not claim more coverage than this shows. |
| G10 Privacy | Served rows follow the privacy rules, checked by tests | Every served row | 100%: residents "First L."; minors and students not named; removal requests applied; no side row for a suppressed speaker; no `evidence_quote` from Open Publica outside bronze; caption evidence is a place name only; no served health care, homelessness or jobs quote flagged as an individual case |

**When a gate fails:**

- A topic or sub-question that fails G6 or G7 shows presence only (meeting and comment counts). "Side not measured"
  goes behind the ⓘ.
- A recording that fails G1, or has no confirmed jurisdiction, is left out of place maps and counted as unconfirmed.
- The `public_balance` axis colours nothing until it is checked against labels. 88% `about_even` is suspect.

## 6. Staged rollout

Costs use only verified prices or measured past runs. Each stage waits for the stage before it to pass its gates. Every
Jev, generative or GPU line needs its cap, the owner's yes for that run, and its cost recorded afterwards (section 3).

| Stage | Scope | Work | Model cost basis |
| --- | --- | --- | --- |
| 0. Safety | Whole repo | Budget guard defaulting to $0 (#3031). Check the Jev prepaid balance. Stable ids for paid speaker readings (#3015). Back up the Jev bronze tables, with row counts recorded. Privacy fixes #3003 and #1281. The **rebuild checklist**, used before every rebuild in Stages 1, 3 and 5: merge `origin/main`; compare bronze and gold counts; select named models only, never `+`; back up the Jev and gold tables involved; run the no-shrink guard; `pgrep dbt` so no other build is running. | $0 |
| 1. Body and jurisdiction | Alabama, all topics | `meeting_jurisdiction_check` rules in dbt. Evidence: override seeds, Open Publica government id, `right_meeting_p`, title, description, channel map, and the place named in the caption opening. Cover the 1,996 Open Publica meetings with no place. Find why `other_state` is 179 and #3008 is 22. Land #3008, #526 and #1771 through override seeds that survive a rebuild. Fill `governing_body` for Alabama places with recordings (#2536). Add Open Publica bodies to `meeting_body`. Add `meeting_attribution`, with body precedence and the `body_not_of_jurisdiction` check. The owner checks G1 to G3. | $0 for rules. An optional Jev check of recordings still unconfirmed costs $0.042 per million input tokens (repo cached rate). Its size depends on how many remain. Cap and yes per run. |
| 2. Eval set | Alabama places; pooled side sets | `bronze_eval_label` and its loader and scorer. A person reviews the existing AI labels (#3026), including the 184/190 Sonnet-labelled segments. Blind 20% subsets. New labels for G1 to G5 and G7. | $0 in API calls. Use the existing AI drafts for 7 topics × 60 units. Any new AI drafting is generative spend: it needs a token cap and the owner's yes, or it is skipped. |
| 3. Gemini audio pass, with free checks | Smoke test on 1 meeting, then 20 Alabama data-center meetings, then all Alabama data-center meetings, then wider | Gemini 3.1 Flash-Lite batch on the whole meeting (section 4c). The free routes run alongside as checks: Open Publica speaker numbers and name map in dbt (#2968), YouTube naming from chair calls and `>>` (#2967, PR #3017), and the roll-call rule (#1472 fills Alabama rosters). Pass G4 and G5, and compare Gemini with the text routes. | Verified prices: about $0.055 a meeting at an unmeasured 21k output tokens an hour. The smoke test measures it. Cap and yes per run. |
| 4. Role | Pooled set, then Alabama data centers | Jev role for every turn of each meeting read, the whole meeting and not only topic units (pay once). Amend #2990 to try Jev first. Pass G5 on labels a person has confirmed. | Measured: Jev at $0.0083 for 190 items (reported). Cap and yes per run. |
| 5. Side per sub-question | Alabama data centers (3 propositions), with the pooled set for gates | Fix or hold `data-centers.p3-mitigation`. The unit reader asks for a side per proposition, into a new bronze table. Minors, students, school-board residents and individual cases are never sent. Build `speaker_proposition_side`, then the map from gated, confirmed rows only. Check against the 79-comment list (G9). Merge #3016 after G6, G7 and G10 pass. | The data-center unit run cost $0.025 (reported). A rerun per proposition should be of the same order, but must be measured. Cap and yes per run. |
| 6. Widen within Alabama | Tier 1 topics in `topic_plan` that have propositions | Rerun Stages 4 and 5 per topic. Health care and jobs stay `presence_only` until their propositions pass fixtures. Merge #3029, then #3039. One count per screen (#3030, #3013, #3018). | The six-topic run cost $0.171 for 4,710 units (reported). Cap and yes per run. |
| 7. Widen across states | Tier 1, then Tier 2 topics | Build the free pre-filter (design 1.9) first. Then go state by state. Each state batch runs `meeting_jurisdiction_check` and passes G1 on a 50-recording state sample before its sides are read. | The v4 design estimates about $52 to read every linked meeting once (reported, design 1.9). Measure again after the pre-filter. Cap and yes per batch. |
| 8. WhisperX fallback (conditional, D4) | Only if Gemini fails G4 or G5 | Run WhisperX on Colab for the same 20 meetings, from the Drive audio within the existing download exception. Score it the same way. Read `gpu_run` and the Colab units before and after. | The Colab rates are community-reported and **unverified**. The owner's yes per run, after checking the shared balance. |
| 9. Paid generative fallback (conditional) | Only units Jev leaves unclear on a topic that passes its gates | Haiku 5.5 in batch, after #874 lands | Verified: $0.05 in / $0.25 out per million tokens in batch, up to 100k tokens. Measured: the Haiku light scan cost $0.00434 per meeting, interactive. Cap and yes per run. |

**Budget.**

- **Claude.** The owner's 12-10 budget rules give an $80 a month Team credit across 4 seats. This cycle's grant is
  used up: the Console showed $40.11 of $40 (reported, 12-10). The next reset is about Dec 29 (reported). Until then
  Stage 9 has no money, and so does any Claude drafting in Stage 2.
- **Gemini.** Billed per key, separate from the Claude credit. Credit is unknown until a paid call or AI Studio shows
  it. On 12-04, keys 1, 3, 4, 6 and 7 were out of credit (reported). All seven can see `gemini-3.1-flash-lite` (12-10).
- **Azure.** The credit is for Databricks and storage only.
- **Jev.** Jev is billed on a separate TypeSafe prepaid balance. It once ran out of a $25 funded credit in the middle of
  a run (reported). Stage 0 checks the balance, and each Jev run's cap must fit inside it.
- **Which stages pay.** Stage 3 uses Gemini, billed to the Gemini keys. Stages 1 (optional), 4, 5, 6 and 7 use Jev.
  Stage 2 drafting (if approved) and Stage 9 use Claude. Every one needs a cap and a yes per run.

## 7. Data contract

All new models use `video_id` as the recording key. For Open Publica it is `openpublica:<id>`, as
`proposition_meeting_reading` already does. `source` is derived from the `video_id` prefix: `gold.meeting_speaker_turn`
has no `source` column.

### Seeds (new)

**`topic_plan.csv`** (the owner's 30)

- **Primary key:** `query_id`, also a foreign key to `curated_topics.query_id`.
- **Columns:**
  - `plan_tier` smallint (1 or 2);
  - `ordinal` smallint;
  - `sentiment_mode`: `sides` or `presence_only`. Health care and jobs start as `presence_only`;
  - `decided_on` date;
  - `note`.

**`proposition.csv`** (exported from `llm.typesafe.propositions.PROPOSITIONS` by a package CLI)

- **Primary key:** `proposition_slug`.
- **Foreign key:** `query_id` to `curated_topics.query_id`.
- **Columns:** `topic_id` integer, `statement` (the "for" direction), `colour_direction`, `question_version`,
  `fixture_passed` boolean.

### Bronze

**`bronze.bronze_meeting_audio_extract_gemini`** (new, Pass 1, written by `python -m llm.gemini.audio_extract load`)

- **Grain:** one row per recording, slice and prompt version.
- **Primary key:** (`video_id`, `slice_start_seconds`, `prompt_version`, `model`).
- **Columns:**
  - `slice_end_seconds`;
  - `response` jsonb (the raw reply);
  - `turns_text` (the verbatim turns, with slice-relative times);
  - `input_tokens`, `output_tokens`, `cost_usd`, `batch_job`, `status`, `extracted_at`.
- Full names, addresses and verbatim text stay here in bronze. Served models apply "First L.", strip addresses, phones
  and emails, and apply the minor and individual-case suppression.

**`bronze.bronze_meeting_transcript_analysis`** (new, Pass 2, written by `python -m llm.gemini.audio_extract analyze`)

- **Grain:** one row per recording, analysis prompt version and model.
- **Primary key:** (`video_id`, `analysis_version`, `model`).
- **Columns:**
  - `response` jsonb (items and votes, sides with quotes and `turn_id`, summary, missed items, news queries);
  - `summary_title` and `summary_text`, both `not_null` (the summary is required);
  - `derived_outcome` (computed in code from the votes);
  - `input_tokens`, `output_tokens`, `cost_usd`, `analyzed_at`.

**`bronze.bronze_meeting_transcript_compare`** (new, written by `python -m llm.gemini.audio_extract compare`)

- **Grain:** one row per (recording, comparison source, Pass 1 run).
- **Primary key:** (`video_id`, `compare_source`, `prompt_version`).
- **Columns:**
  - `compare_source`: `youtube_captions`, `openpublica` or `minutes`;
  - `source_words`, `gemini_words`, `word_recall` numeric;
  - `lines_checked`, `lines_matched`, `match_rate` numeric;
  - `median_offset_seconds_before_snap`, `median_offset_seconds_after_snap`;
  - `speaker_change_agreement` numeric (Open Publica only);
  - `passed` boolean, `compared_at`.

**`bronze.bronze_eval_label`** (new, written by `python -m llm.eval.labels load`)

- **Primary key:** (`eval_set`, `item_kind`, `item_key`, `field`, `labeller`).
- **Columns:**
  - `eval_set` text.
  - `item_kind` text: `recording`, `turn` or `unit`.
  - `item_key` text: `video_id`, `meeting_speaker_turn_id` or `reading_unit_id`.
  - `field` text: `jurisdiction_id`, `body_type`, `governing_body_id`, `turn_boundary`, `role`, `on_topic`,
    `side:<proposition_slug>` or `outcome:<proposition_slug>`.
  - `label` text.
  - `labeller` text: `owner` or `ai:<model>`.
  - `label_status` text: `ai_unreviewed`, `person_confirmed`, `person_corrected` or `person_blind`.
  - `note` text, `labelled_at` timestamptz.
- **Privacy:** no transcript text is copied in. The text stays in its source tables.

**`bronze.bronze_meeting_jurisdiction_check_jev`** (new, optional; only for recordings the rules leave unconfirmed)

- **Primary key:** (`video_id`, `question_version`).
- **Columns:**
  - `attributed_jurisdiction_id`;
  - `label`: `names_attributed_place`, `names_other_place` or `no_place_named`;
  - `label_p` numeric, `probabilities` jsonb;
  - `passage_sha256`, `model`, `screened_at`.

**`bronze.bronze_meeting_unit_proposition_jev`** (new)

- Per-proposition reads go in this new table, so the 5,207 paid rows in `bronze_meeting_unit_reading_jev` stay as they
  are.
- **Primary key:** (`reading_unit_id`, `proposition_slug`, `question_version`).
- **Columns:** `side`, `side_p` numeric, `probabilities` jsonb, `input_tokens`, `model`, `screened_at`.
- Units flagged as a possible minor, student, school-board resident or individual case are never written here.

**Existing tables, kept as they are:**

- `bronze_openpublica_transcript`. Speaker numbers sit in `raw->'segments'`.
- `bronze_openpublica_screen_jev`, including `right_meeting_p`.
- `bronze_meeting_reading_unit`, `bronze_meeting_reading_meeting` and `bronze_meeting_unit_reading_jev` (PR #3016).

### dbt models

**`stg_openpublica__speaker_segment`** (new, staging)

- **Grain:** one row per Open Publica segment.
- **Primary key:** (`video_id`, `segment_index`).
- **Columns:** `start_seconds` numeric, `end_seconds` numeric, `speaker_number` integer (null when absent),
  `segment_text`.

**`stg_openpublica__speaker_name`** (new, staging)

- **Grain:** one row per (recording, speaker number).
- **Primary key:** (`video_id`, `speaker_number`).
- **Columns:** `name_raw`, `basis`, `status` (`inferred` or `possible`).
- `evidence_quote` and `evidence_segment_ids` are **not** selected. They stay in bronze.
- Downstream, only the shortened name (for residents), `basis` and `status` reach gold.

**`meeting_jurisdiction_check`** (new, gold)

- **Grain:** one row per recording.
- **Primary key:** `video_id`.
- **Foreign keys:** `attributed_jurisdiction_id` to `jurisdictions`. `suggested_jurisdiction_id` to `jurisdictions`
  (nullable).
- **Columns:**
  - `source`, `state_code`, `state`.
  - `check_status`: `confirmed`, `conflict`, `other_state`, `unconfirmed` or `not_a_meeting`.
  - `evidence_kind`: `override`, `openpublica_government`, `openpublica_right_meeting`, `title_place`,
    `description_place`, `caption_place`, `channel_map` or `jev_opening`.
  - `evidence_text`: at most 200 characters, and only from the title, description or agenda.
  - `evidence_place_name`, `evidence_offset_seconds`: these are the only fields set for `caption_place` and
    `jev_opening`. A test checks that `evidence_place_name` matches a jurisdiction name and nothing else.
  - `rule_version`, `last_updated_at`.

**`meeting_body`** (existing, extended)

- `int_meeting_body__matched` gains the source `openpublica`, from `meeting_openpublica.body_name`.
- The foreign key to `governing_body` is unchanged.
- YouTube videos without a body are filled in two ways:
  - new `governing_body_pattern` rows for body names seen in Alabama titles;
  - the `governing_body` rows added under #2536.
- The rebuild checklist applies.

**`meeting_attribution`** (new, gold, with a `public` view)

- **Grain:** one row per recording.
- **Primary key:** `video_id`.
- **Foreign keys:** `jurisdiction_id` to `jurisdictions`. `governing_body_id` to `governing_body` (nullable).
- **Columns:**
  - `source`, `state_code`, `state`, `meeting_date` date.
  - `jurisdiction_check_status`.
  - `body_type`, `body_name`.
  - `body_evidence`: `structured`, `title_pattern`, `localview_type` or `none`.
  - `body_status`: `matched`, `body_not_of_jurisdiction`, `type_only` or `none`.
  - `is_school_board` boolean.
  - `last_updated_at`.
- **Body precedence.** Use the first that applies:
  1. a structured `meeting_body_type` source (Open Publica, event_meeting, catalog);
  2. a `meeting_body` match;
  3. a title-guessed `meeting_body_type`;
  4. LocalView type;
  5. none.
  A body is used only if `governing_body.jurisdiction_id` equals the confirmed jurisdiction. Otherwise
  `body_status` = `body_not_of_jurisdiction` and `governing_body_id` is null.

**`meeting_speaker_turn`** (existing, extended, same grain)

- **Primary key:** `meeting_speaker_turn_id`, made stable as md5(source from the `video_id` prefix, `video_id`,
  `start_seconds`, text hash) (#3015).
- **New `attribution_method` value:** `openpublica_diarizer`.
- **New columns:**
  - `local_speaker_label` text.
  - `role`: `official`, `staff`, `public` or `unknown`.
  - `role_p` numeric.
  - `role_method`: `roster`, `roll_call`, `openpublica_role`, `jev_unit` or `rule`. `roster` and `roll_call` are
    allowed only when `jurisdiction_check_status` is `confirmed`.

**`meeting_speaker`** (new, or extended from the speaker-intro model; gold)

- **Grain:** one row per (recording, local speaker).
- **Primary key:** `meeting_speaker_id` (stable).
- **Foreign keys:** `video_id` to `meeting_attribution`. `person_id` to `person_government` (roster-confirmed officials
  only, nullable).
- **Columns:**
  - `role`.
  - `served_name`: "First L." for residents; full name and title for roster-confirmed officials; null when
    suppressed.
  - `name_basis`.
  - `is_suppressed` boolean.
  - `suppress_reason`: `possible_minor`, `student`, `school_board_resident` or `removal_request`.
- Residents are never linked across meetings.

**`speaker_proposition_side`** (new, gold)

- **Grain:** one row per (speaker, proposition, question version).
- **Primary key:** `speaker_proposition_side_id` = md5(`meeting_speaker_id`, `proposition_slug`,
  `question_version`).
- **Foreign keys:** `meeting_speaker_id` to `meeting_speaker`. `proposition_slug` to `proposition`. `video_id` to
  `meeting_attribution`.
- **Columns:**
  - `state_code`, `state`, `role`.
  - `side`: `for`, `against`, `asked_question`, `no_side` or `unclear`.
  - `side_p` numeric.
  - `evidence_unit_ids` text[].
  - `first_evidence_seconds` numeric.
  - `gate_passed` boolean, `model`.
- No row exists for a suppressed speaker (G10 test).

**`proposition_meeting_outcome`** (new, gold, kept apart from sides)

- **Grain:** one row per (recording, proposition).
- **Primary key:** (`video_id`, `proposition_slug`).
- **Foreign keys:** `video_id` to `meeting_attribution`. `proposition_slug` to `proposition`.
- **Columns:**
  - `outcome` (the v4 outcome labels);
  - `outcome_source`: `jev`, `minutes` or `openpublica_vote`;
  - `outcome_p`, `gate_passed`.

**`proposition_place_side`** (new, gold, with a `public` view)

- **Grain:** one row per (jurisdiction, proposition, period).
- **Primary key:** (`jurisdiction_id`, `proposition_slug`, `period_start`).
- **Foreign keys:** `jurisdiction_id` to `jurisdictions`. `proposition_slug` to `proposition`.
- **Columns:**
  - `state_code`, `state`, `period_start` date.
  - `speakers_for`, `speakers_against`, `speakers_asked_question`, `speakers_unclear`, `meetings_read`. These count
    only recordings with `check_status` = `confirmed` and gate-passed side rows. The filter runs before aggregation.
  - `unconfirmed_meetings`: recordings left out because their place is not confirmed.
  - `recorded_meetings`: the share denominator.
  - `meets_floor` (20 recorded and 3 topic meetings), `gate_passed`, `last_updated_at`.
- The public view keeps only rows where `gate_passed` is true. Rankings and comparisons use shares, never
  `speakers_for`.

**`place_meeting_mention`** (existing, extended)

- The grain and primary key are unchanged: one row per (`place_kind`, `place_id`, `video_id`, `passage_index`), with
  key md5 of those four.
- New `place_kind` values: `data_center_site`, `alpr_camera`, `health_center`, `job_center`, `str_permit`,
  `crash_site`.
- **New columns:**
  - `match_kind`: `name` or `near_street`;
  - `evidence_seconds` numeric;
  - `jurisdiction_check_status`.
- Served only where `check_status` = `confirmed` and the `place_kind` passes G11.

**`person_meeting_mention`** (new, gold, with a `public` view)

- **Grain:** one row per (person, recording, passage).
- **Primary key:** `person_meeting_mention_id` = md5(`person_id`, `video_id`, `passage_index`).
- **Foreign keys:** `person_id` to `person_government`. `video_id` to `meeting_attribution`.
- **Columns:**
  - `state_code`, `state`;
  - `mention_form` (`title_surname` or `full_name`);
  - `role_at_mention`, `evidence_seconds`, `rule_version`, `last_updated_at`.
- Public-role people only. No row for a private resident, a minor or a student (G10 test).

**`legislation_topic_link`** (new, gold, with a `public` view)

- **Grain:** one row per (legislation item, topic, sub-question).
- **Primary key:** `legislation_topic_link_id` = md5(`local_legislation_id`, `query_id`, `proposition_slug`).
- **Foreign keys:** `local_legislation_id` to `local_legislation`. `query_id` to `curated_topics`. `proposition_slug`
  to `proposition` (nullable).
- **Columns:** `state_code`, `state`, `link_method` (`keyword` or `gemini_item`), `gate_passed`, `last_updated_at`.

**`legislation_meeting_mention`** (new, gold, with a `public` view)

- **Grain:** one row per (legislation item, recording, passage).
- **Primary key:** md5(`local_legislation_id`, `video_id`, `passage_index`).
- **Foreign keys:** `local_legislation_id` to `local_legislation`. `video_id` to `meeting_attribution`.
- **Columns:**
  - `state_code`, `state`;
  - `mention_kind`: `vote`, `discussion` or `public_comment`;
  - `evidence_seconds`, `jurisdiction_check_status`, `last_updated_at`.
- Only meetings with `check_status` = `confirmed`.

**`legislation_place_link`** (new, gold)

- **Grain:** one row per (legislation item, place).
- **Primary key:** md5(`local_legislation_id`, `place_kind`, `place_id`).
- **Foreign keys:** `local_legislation_id` to `local_legislation`.
- **Columns:** `place_kind` (`data_center_site`, `parcel` or `zoning_district`), `place_id`, `match_kind`,
  `gate_passed`.

**`local_legislation`** (existing, extended): `amends_identifier` text, `amends_local_legislation_id` (a nullable
self foreign key), `code_section_url` and `code_fetched_at`.

**New layer sources (bronze):** `bronze_str_permit`, loaded only from government-published permit lists, and
`bronze_fars_crash` (NHTSA FARS). Each has a loader in `packages/ingestion` (`python -m ingestion.<source>.load`) and a
staging model that casts the year to integer.

## 8. Issues to open, in order (one issue, one PR)

Each paid issue's Done when includes "cap stated, owner's yes for the run, measured cost recorded". Each issue that
rebuilds a mart includes "Stage 0 rebuild checklist run and recorded".

1. **New** docs(web_docs): adopt this plan. *Done when* the page is merged with the owner's answers to D1 to D16
   written in it.
2. **#3031** (existing) feat(usage): budget cap defaulting to $0. *Done when* a paid run with no cap refuses to start.
3. **New** chore(ops): Stage 0 rebuild checklist, Jev balance check and Jev table backups. *Done when* the checklist
   page exists under `web_docs/docs/development/`, the backups exist with row counts, and the Jev balance is recorded.
4. **#3015** (existing) fix(jev): stable speaker ids. *Done when* a rebuild of the turn models keeps every paid speaker
   reading joined (checklist run).
5. **#3003, #1281** (existing) privacy fixes. *Done when* no served `speaker_id` holds a resident's full name, and
   removal requests suppress self-introduction names.
6. **#3008** (existing) fix(youtube): the 22 wrong-state Alabama recordings. *Done when* they are moved or held back
   through override seeds and stay that way after a rebuild (test).
7. **#526** (existing) the remaining channel pairs filed under the wrong government. *Done when* Alabama pairs are in
   the override seed and a test shows they survive a rebuild.
8. **#1771** (existing) Arab, Alabama webinars. *Done when* they are no longer served as Arab meetings.
9. **New** feat(dbt): `meeting_jurisdiction_check` with evidence per recording. *Done when* G1 passes on 100 Alabama
   recordings plus the negative set, the 179-vs-22 gap is explained in the issue, and the Alabama share of the 1,996
   unplaced Open Publica meetings is placed or marked `unconfirmed`. The optional Jev part needs its cap and yes.
10. **#2536** (existing, Alabama first) governing bodies for places with recordings. *Done when* every Alabama place
    with at least one recording has a primary `governing_body` row or a written reason it has none.
11. **#1472** (existing, Alabama first) rosters. *Done when* the five Alabama places with the most meetings have
    current rosters or a written reason they don't.
12. **New** feat(dbt): Open Publica meetings get a governing body in `meeting_body`. *Done when* Alabama Open Publica
    meetings with a `body_name` have a `governing_body_id` of the same jurisdiction (checklist run).
13. **New** feat(dbt): `meeting_attribution` with body precedence and `body_not_of_jurisdiction`. *Done when* G2 and
    G3 pass on 50 Alabama recordings, the served view carries both statuses, and its freshness test exists (checklist
    run).
14. **New** chore(eval): `bronze_eval_label` and the `python -m llm.eval.labels` loader and scorer. *Done when* the
    scorer prints every gate in section 5 with its n, from person-confirmed labels, plus the blind-subset agreement.
15. **#3026** (existing) a person reviews the AI labels behind the gates. *Done when* the Alabama data-center labels,
    the six-topic labels and the 184/190 `#2967` segments carry `person_confirmed` or `person_corrected`, with a blind
    20%.
16. **New** chore(topics): the `topic_plan` seed (the 30) and the `proposition` seed export. *Done when* both seeds
    load and their foreign keys pass.
17. **New** fix(jev): `data-centers.p3-mitigation` fails its public-presence fixture (0.883). *Done when* it passes on
    current wording, or is marked presence-only in `proposition`.
18. **#2968** (existing) Open Publica diarized turns and name map. *Done when* there is a full count of meetings with
    speaker numbers, G4 passes on 50 turns, and a G10 test shows no `evidence_quote` outside bronze.
19. **#2967 / PR #3017** (existing) name YouTube speakers from chair calls and `>>`. *Done when* the named share is
    reported before and after, a 50-turn check is done, and G10 passes. Merge after #3015.
20. **#2990** (existing; add a dated line: try Jev first) role per turn. *Done when* G5 passes on the pooled,
    person-confirmed set (paid: cap and yes).
21. **New** feat(jev): the unit reader asks for a side per proposition, into `bronze_meeting_unit_proposition_jev`.
    *Done when* G7 passes per data-center sub-question on the pooled set, possible minors, students, school-board
    residents and individual cases are never sent (test), and the 5,207 existing rows are unchanged (paid: cap and
    yes).
22. **New** feat(dbt): `speaker_proposition_side`, `proposition_meeting_outcome` and `proposition_place_side`. *Done
    when* the Alabama data-center map reads only gated, confirmed rows, G9 is reported, and G10 passes (checklist run).
23. **#3006 / PR #3016** (existing) merge Alabama data centers. Its branch already carries #3017's commits. *Done
    when* G6, G7 and G10 pass on person-confirmed labels, after #3015 and #3017.
24. **#3030, #3013, #3018** (existing) one count per screen. *Done when* the headline, overview and map agree for
    Alabama data centers.
25. **#3025 / PR #3029** (existing) six more Alabama topics. *Done when* each topic shows sides only where G7 passes,
    and health care and jobs show presence only (paid reruns: cap and yes).
26. **#3036 / PR #3039** (existing, stacked on #3029) maps default to the past three months. *Done when* merged after
    #3029, with the window named in each map caption.
27. **New** feat(jev): the six new sub-questions in section 4a, plus fixtures, with the individual-case pre-screen.
    Health care and jobs list the reused `water-fluoridation.p1-fluoridate` and `local-taxation` abatement
    sub-questions, without a second read. Add "fluoride" and "fluoridation" to the health-care keywords only if the
    reuse can't carry them. *Done when* the six pass the fixture bars, the reused two show on both topics from one
    reading (test), and the G10 health care test passes. Move this ahead of issue 25 if the owner wants health care and
    jobs sides in the first Alabama widening.
28. **New** feat(jev): the free pre-filter from design 1.9. *Done when* a sample shows fewer `no_item` and `unclear`
    reads with no loss on G7.
29. **New** fix(jev): check `public_balance` against labels. *Done when* the axis passes a gate or is removed from map
    colouring.
30. **New** chore(eval): count the Alabama data-center meetings with minutes or agendas on disk. *Done when* the count
    is in #1793 and G8's set size is set from it.
31. **#1793** (existing) minutes as known answers. *Done when* G8 is reported for data centers.
32. **New** per-state widening issues, one per state batch. *Done when* the batch passes G1 on a 50-recording state
    sample, and records its cap, the owner's yes and its measured cost.
33. **#2970** (existing; narrowed to the WhisperX fallback, only if D4 is yes). *Done when* WhisperX and Gemini are
    scored side by side on the same 20 meetings, and `gpu_run`, Colab units and cost are recorded before and after.
34. **New** docs(web_docs): archive or update `meeting-sentiment-design.md`, which still says nothing was run. *Done
    when* the page is fixed or moved to `archive/`.
35. **New** feat(dbt): extend `place_meeting_mention` to every locations layer, starting with `data_center_site`
    (folding in `data_center_meeting_mention`'s site links), `alpr_camera`, `health_center` and `job_center`. *Done
    when* each `place_kind` passes G11 on 50 Alabama mentions, and site and meeting pages show the links in both
    directions.
36. **New** feat(dbt): `person_meeting_mention` for public-role people named in meetings. *Done when* G11 passes on 50
    Alabama mentions, a G10 test shows no resident, minor or student rows, and the per-state roster coverage share is
    reported.
37. **New** feat(ingestion): traffic-safety locations layer from NHTSA FARS fatal crashes. *Done when* the layer draws
    on the traffic-safety map with its source in the ⓘ, and `crash_site` mentions are scored in G11.
38. **New** feat(ingestion): short-term rental layer from government permit lists. *Done when* the cities that publish
    a list are counted (Alabama first), at least one is loaded, and no listing site is scraped.
39. **New** feat(llm): `python -m llm.gemini.audio_extract` (smoke, submit, collect, load) into
    `bronze.bronze_meeting_audio_extract_gemini`, with dbt staging into turns, place and body evidence, outcomes and
    sides. **Do this first after the Stage 0 budget guard.** *Done when* every reply carries the required `summary` (a
    schema test fails a reply without one), G13 passes, the smoke test records real output tokens and
    the request shape, the 20-meeting pilot is scored on G1, G3, G4, G5 and G7 against person-confirmed labels beside
    the text routes, and each run's cap, the owner's yes and the measured cost are in the issue.
40. **New** feat(dbt): `legislation_topic_link` for the four types, by keyword and then by Gemini item citation.
    *Done when* G12 passes on 50 items per type, and each Tier 1 topic page lists its ordinances, amendments, rezonings
    and resolutions.
41. **New** feat(dbt): `legislation_meeting_mention` for every meeting that mentions an item, not only votes. *Done
    when* G12 passes on 50 Alabama mentions, and item and meeting pages link both ways.
42. **New** feat(dbt): `amends_identifier` and `legislation_place_link`, linking amendments to the law they change and
    rezonings to their site or parcel, including `data_center_site`. *Done when* G12 passes on the pooled rezoning and
    amendment set.
43. **New** feat(ingestion): codified code sections for Tier 1 ordinances and amendments, under AGENTS.md "Public
    laws". *Done when* each linked section stores its source URL and date fetched, only the needed chapters are
    fetched, and nothing is fetched past a bot check.

## 9. Decisions for the owner

| # | Decision | Recommendation |
| --- | --- | --- |
| D1 | Which topics are "the 30" | **Decided 12-10 for Tier 1** (owner: "start with 7"). The pay-once rule keeps wider scope cheap later. **Tier 1:** the 7 active topics, with data centers first: data-centers, license-plate-readers, short-term-rentals, homelessness-and-shelters, traffic-safety, access-to-health-care, jobs-and-workforce. Health care and jobs start `presence_only` until their section 4a sub-questions pass. **Tier 2 candidates (16):** the other 10 speaker-pilot topics (affordable-housing, alcohol-licensing, battery-storage, guns, immigration-and-sanctuary, pickleball, police-staffing, renewable-energy, surveillance-cameras, water-fluoridation), plus the 6 other topics with fixture-scored propositions (bike-lanes, budget, local-taxation, parks-funding, water-sewer-stormwater, zoning-regulations). That makes 23. The owner names the last 7, or accepts 23 for now. **Next topics, decided 12-10 (owner, [#3130](https://github.com/getcommunityone/open-navigator/issues/3130)):** entertainment soon, then education. Public libraries (`public-libraries`, 100142) belong under both: free streaming, e-books and books with a library card. These are real public resources that people already pay for and mostly leave unused. If an environment topic is added, it leads with trash and recycling (`waste-management`, 100134). Entertainment, education and environment are not curated topics yet, and a topic can't sit under two today; the grouping, and a real source for what each library offers, are [#3131](https://github.com/getcommunityone/open-navigator/issues/3131). Under the pay-once rule, meetings already read in Pass 1 are reread for these topics from stored turns, not from video again. Nothing is switched on until the owner says so. |
| D2 | Who confirms the eval labels. The v4 design says "no staff time for manual hand-coding", but the gates need a person. | The owner reviews AI drafts, plus a blind 20%. **Smallest set for Alabama data centers alone:** G1 100 + 72 negative; G2/G3 50; G4 100; G5 100; G7 about 150 labelled to reach 16 clear per sub-question × 3; the existing 60 data-center units. That is about 630 items, plus G8 once #1793 exists. **The full Tier 1 set** adds about 360 units (6 × 60) and about 100 role turns per extra topic group, so roughly 1,000 to 1,100 items. Time per item is not measured. Time the first 50 and project from that before committing. No volunteers. |
| D3 | Gemini audio | **Decided 12-10: bring it back** as the main extraction path (section 4c). The smoke test and the 20-meeting pilot have run. **Owner yes, 12-10, for the next runs**, each with its own cap stated in its issue and held inside the monthly per-model limits of D10. |
| D4 | WhisperX on Colab | **Decided 12-10: fallback only, and a last resort.** Owner: Colab has been very unstable, so the hope is never to use it. If Gemini fails G4 or G5 on the pilot, first look for a fix inside the Gemini path or another non-Colab option, and bring Colab back to the owner only if none works. |
| D5 | Role classifier for #2990 | **Decided 12-10: Jev, if it works well** (owner). Try Jev first. It matched Haiku at about a quarter of the cost, but only on Sonnet-made labels. Keep it only if it passes G5 on person-confirmed labels. Use Haiku only if Jev fails G5 and the Claude credit allows. |
| D6 | When the held PRs merge | Follow the stack: #3015 → #3017 (G10 and its 50-turn check) → #3016 (G6, G7, G10) → #3029 (G7 per topic) → #3039. |
| D7 | Officials' side per sub-question | **Decided 12-10: yes** (owner). Use votes and outcome first. Read a per-official side only for roster-confirmed officials of a confirmed jurisdiction (#1460). |
| D8 | Names and per-speaker sides | **Decided 12-10 (owner):** bronze keeps real names as the source gives them. Gold and everything served show officials (public-role people) by full name and everyone else as "First L.". Place totals and quotes are served. **Cross-meeting, decided 12-10 (owner):** we may link and follow one resident across comments and meetings, in bronze and other non-served layers. What gold serves and the site displays stays privacy-safe: "First L." only, no public page or search that gathers a private resident's comments, and no enrichment beyond the record (AGENTS.md "Privacy and data ethics"). |
| D9 | News links and Sonnet rollups | **Decided 12-10 (owner):** the news links and how many exist matter more than summaries. First, free: GDELT links for all 7 active topics, counted and listed per place and topic and per meeting ([#3094](https://github.com/getcommunityone/open-navigator/issues/3094)). Then, once those are live, about $10 a month of web search ($10 per 1,000 searches) to find local news GDELT misses, for the meetings on the map. Summaries and Sonnet rollups wait. |
| D10 | Spend caps | **Decided 12-10 (owner): $200 a month for most months, broken down by model:** `gemini-3.1-flash-lite` $100 (Pass 1, about 1,270 video hours), `claude-haiku-5-5` $45 (Pass 2 and text passes), `claude-sonnet-5-5` $25 (failed checks only), `jev-*` $20, web search $10 (D9; lowered Gemini from $110 on 12-10). Haiku, Sonnet and web search (all billed by Claude) together come to $80, the whole Claude credit. A cap per run is still stated in each issue. The guard is built in [#3031](https://github.com/getcommunityone/open-navigator/issues/3031). Jev only through Stage 7. |
| D11 | Time window | Readings cover 12 months. Once #3036 (PR #3039, stacked on #3029) lands, maps default to the past three months. Any trend is a share with the 20/3 floors. |
| D12 | Which kinds of body get covered first | **Reframed 12-10 (owner):** city, county and town are jurisdictions, not bodies. Bodies are classified by kind ([#3092](https://github.com/getcommunityone/open-navigator/issues/3092)): (1) governing and legislative: city or town council, board of county commissioners or supervisors, town meeting; (2) committees: standing or special, and advisory; (3) boards and commissions: planning commissions, zoning boards or boards of adjustment, and regulatory or oversight bodies (historic preservation, ethics, police review, conservation, library trustees); (4) special-purpose and district: school boards, and special district boards and authorities (water and sewer, fire, transit, parks, industrial development). **Order, decided 12-10 (owner):** (1) governing and legislative bodies, with **town meetings the top priority**, then councils and county commissions; (2) planning commissions and zoning boards (where data center, short-term rental and housing decisions are heard); (3) committees, other boards and special districts. **School boards come later.** Kinds not yet covered are named in the map caption. |
| D13 | Locations layers for short-term rentals and traffic safety | **Decided 12-10 (owner):** traffic safety shows FARS fatal crashes (federal, public domain, national). Short-term rentals get a **rules layer** that shades each place by its rule (banned, allowed with a permit, allowed in some zones, owner-occupied only, capped, no rule found), read from the place's own enacted law under AGENTS.md "Public laws" ([#3102](https://github.com/getcommunityone/open-navigator/issues/3102)); permit-list dots follow city by city where a city publishes one. One layer at a time, picked by the reader. |
| D14 | People mentioned | Public-role people only, matched without a model, local coverage growing with rosters. |
| D15 | Codified code fetching for legislation links | **Decided 12-10 (owner): for now,** only the chapters that Tier 1 features touch, from the government's own site first, then a code publisher, under AGENTS.md "Public laws". **Stored so it can grow:** a code is a tree of sections with text versions, and rules for any topic are rows in one table ([Codified law storage](./codified-law-storage.md), [#3104](https://github.com/getcommunityone/open-navigator/issues/3104)). |
| D16 | Open Publica meetings in the Gemini pass | **Decided 12-10 (owner): diarize them, consistent with YouTube.** Mirrors of YouTube videos run the standard YouTube-URL pass; archive.org-only meetings run the same Gemini pass on archive.org's MP3 copy; meetings with no video use Open Publica's own text, reported apart. Plan: [Diarization rollout](./diarization-rollout.md) ([#3118](https://github.com/getcommunityone/open-navigator/issues/3118)). |

## Appendix A. The pasted plan, as received

The owner pasted this external draft on 2026-12-10. Its claims were not verified when it was pasted. The checked
prices are in section 4.

- **Architecture.** Jev pre-filter on captions and metadata → Gemini 3.1 Flash-Lite batch, audio-only YouTube
  ingestion (`content_layers: ["audio"]`), diarized transcripts and structured output → Claude for post-processing,
  news and deep dives. Window: the last 12 months.
- **Stage 1, triage (Jev, $0).**
  - Filter to "Top 6" (Tier 1) and "Next 30" (Tier 2) topics, dropping single passing mentions.
  - A video passes on at least 2 of these: (a) 3 or more caption chunks or 120 s or more on the topic; (b) 2 or more
    `>>` changes in the topic window; (c) motion, vote or hearing words within 2 chunks, or Jev confidence of at least
    0.70.
- **Stage 2, audio (Gemini 3.1 Flash-Lite batch; claimed about $22-31 per 1,000 candidate hours).**
  - Claimed 32 tokens per second and $0.0144 per hour of audio input.
  - A prompt of about 500 tokens with place, date, council roster, 36 topic definitions and propositions.
  - About 21,000 output tokens per hour, with thinking budget 0.
  - Five output blocks:
    - turns: speaker, role, timestamps, sentiment (support/oppose/mixed/neutral), topics, verbatim text;
    - decisions: motion, second, vote tally, outcome;
    - answers per topic question, with public and official sentiment kept separate;
    - a missed-items audit;
    - news search strings.
  - Meetings over 2.5 h split into 2-hour slices (65,536 output-token ceiling).
- **Stage 3 (Haiku 5.5 batch plus web search; claimed about $8-12).** Reconcile speaker names, check that every answer
  is backed by quotes, aggregate missed items, and look up news from the meeting date to 7 days after ($10 per 1,000
  searches).
- **Stage 4 (Sonnet 5.5; claimed about $15-25).** Rollups across meetings for the Top-6 topics ("up to 1.05M
  context"), a public-vs-official divergence score, and timelines with links.
- **Checklist.**
  - A 20-meeting calibration: 10 Top-6, 5 Next-30, 5 false positives.
  - A Gemini timestamp drift check at 10, 40 and 75 minutes.
  - Status flags `ready_for_haiku` → `ready_for_news` → `ready_for_sonnet_brief`.

## Appendix B. Still unverified

These items came from earlier sessions, issues or memory notes, or could not be checked, and nobody re-checked them for this page:

- The Claude credit state ($40.11 of $40; reset about Dec 29) and the $25 Jev credit running out (session history,
  reported).
- #2536 national coverage figures, #526 "59 pairs left", the 1,820 rows on 12-04 (memory).
- Open Publica evidence_quote holding addresses (research finding).
- The PR #3016 body text and the draft states of #3029/#3039, because gh was not available. The stacking itself was
  verified with git.
- Whether the 1,170 Drive audio files include 20 Alabama data-center meetings.
- The number of Alabama data-center meetings with minutes on disk.
- Colab GPU rates.
- The 21k output tokens per hour.
- All figures marked "reported", including the $52 v4 estimate, 88% path-B precision, 99/494 publishable rows,
  #3006/#3025 run costs and comment splits, and the Haiku light-scan cost per meeting.
- The Tier 1 + Tier 2 item total in D2 is arithmetic on the planned set sizes, not a measured workload.
