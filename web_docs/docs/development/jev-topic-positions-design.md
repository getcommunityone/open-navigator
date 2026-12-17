---
title: "jev topic positions: design v4"
description: Proposition-based design for reading public and official positions in meeting transcripts across all 107 topics, revised after three outside reviews.
---

# Jev topic positions: design v4

:::warning Changed 2026-12-10 (#3043)
The screen no longer asks the `public_presence` or `public_balance` questions; `question_version` is unchanged. Who spoke and which side the public took come from the full-meeting Gemini + Claude pass (#3042). Jev reads captions with no speaker names, so it can't tell a resident from an official. See [Jev: what it is trusted for](./jev-what-it-is-trusted-for.md). Readings already stored stay in bronze; whether they're served is [#3044](https://github.com/getcommunityone/open-navigator/issues/3044).
:::

**Status:** adopted 2026-12-04 by the owner, after three outside reviews. Build tracked in epic [#1788](https://github.com/getcommunityone/open-navigator/issues/1788). Nothing has been run or billed yet. It replaces the v1 per-topic reading described in [topic meeting lean](./topic-meeting-lean.md).

## Reviewer brief (kept for the record)

We run a classifier over city and county meeting transcripts. For each meeting where a topic came up, it reads three
things:

- how the members of the public who spoke leaned;
- how the elected officials leaned;
- what the body did.

The site uses these readings to color maps and to write lines such as "In 12 of 24 meetings with enough evidence,
public comment supporting the proposed crosswalk was heard, and none against."

**History.**
- **v1** asked "for or against the topic". The first review showed that people take positions on **specific
  proposals**, and that v1 used one label for disagreement, neutrality and missing evidence.
- **v2** redesigned around **propositions**.
- **v3** answers the second review:
  - it uses presence-based headlines, because captions repeat and merge speakers;
  - it adds a rule against counting staff summaries of public input as public comment;
  - it reads through long hearings to the vote, and splits meetings into item episodes at vote boundaries;
  - it fixes double-barreled propositions;
  - it sets validation bars per axis;
  - it adds a minimum-meeting floor.
- **v4** answers the third review and adds one source:
  - it uses the **paid full-meeting analysis** where we have it (1.8);
  - it gives precise presence breakdowns instead of "was heard";
  - it expands the episode cues;
  - it adds a stricter gate for public-comment headlines;
  - it discloses validation coverage on every page.

**Constraint since v2:** there is **no staff time for manual hand-coding**. Validation uses only known answers (section
3).

The appendix maps every review point to what we did.

Please review v4 for:

1. **The design** (sections 1–3). Will it produce readings a resident, a reporter and a council member would all
   accept as accurate?
2. **The per-topic propositions** (Parts A–D). Is each proposition one clear, neutral question with a fixed direction?
   Is anything common missing?
3. **The limits we accepted** (section 2). Is there a feasible way around one?
4. **Validation with no manual coding** (section 3). Is it enough to trust a published headline?

Mark each point **must fix**, **should fix** or **optional**, and give a concrete example comment where you can.

## The classifier and its limits

- **Jev is a classifier, not a chat model.** It takes a question and a fixed set of answer labels, and returns a
  probability for each label. It cannot write text, extract item names or count. It is cheap (about $0.04 per million
  input tokens), so asking more questions per passage, or reading more passages, is affordable.
- **Transcripts have no speaker names.** About 70% of our transcripts (from the LocalView archive) have **no
  speaker-change marks at all**. Of transcripts we fetched from YouTube ourselves, about 75% carry the captioner's `>>`
  mark at each detected speaker change, averaging about 240 marks per meeting. Neither source says *who* is talking.
- **We send passages, not whole meetings.** A transcript is cut into chunks of a few thousand characters (several
  minutes of speech). Passages are chosen around topic keywords (1.4).
- **Agendas and minutes** are on disk for only about 3,500 meetings, out of roughly 140,000 with transcripts.
- **Speaker names** in served data are already shortened to "First L.". No reading is ever tied to a person.

---

# 1. Reading design

## 1.1 The unit is a proposition, not a topic

Each topic defines **one to four propositions**. A proposition is a single policy action with a **fixed direction**,
always written as a verb phrase. One example is "fund or add **new** shelter capacity". Another is "adopt or tighten
rules on public camping".

Each proposition gets its **own question**, so a meeting can support one and oppose another. "Fund the shelter and
adopt a camping rule" reads as *for* on both.

- **Siting** is its own proposition wherever it recurs: "approve the proposed location for \{item\}". Objecting to a site
  never counts as opposing the policy.
- **Continuing and expanding** are separate propositions wherever speakers split on them. "Renew the soup kitchen
  grant, but don't add beds" is for continuing and against expanding.
- **Polarity is fixed per proposition.** "For" always means for the verb phrase. Where the pending item runs the other
  way (a closure, a repeal), the proposition names it: "close the pool", "repeal the camping rule". Headlines are
  generated from the proposition's own verb (1.7). That way "for" on a closure never renders as "supported the pool".

## 1.2 Labels per proposition: the public

| Label | Meaning |
|---|---|
| `for_only` | Public comment that took a side on **this proposition** was for it, and none against was heard |
| `against_only` | Public comment that took a side was against it, and none for was heard |
| `both_heard` | Public comment for and against this same proposition was heard |
| `no_stance` | The public spoke on the topic but took no side on this proposition (questions, facts, descriptions of conditions, complaints that ask for nothing) |
| `did_not_speak` | No member of the public spoke on the topic in these passages |
| `unclear` | The passage is cut off or garbled, or it can't be told who is speaking or what they ask for |

**Why presence and not "most".** Without speaker names, one resident who talks for four minutes across two chunks, or
comes back during general comment, looks like more comment than three neighbors who each say "I support the
crosswalk". A "most" reading would weigh chunk volume, not people. So by default the public reading records **which
sides were heard**, not which side won.

**Every card and aggregate names its regime.** It shows either "sides heard (speaker turns not separable in this
transcript)" or "balance of speaker turns". Readers then know which method produced the reading.

Where we *can* separate turns, a balance question is added (turn splitting is in 1.4). Those are meetings with minutes that list speakers
by position, or with `>>` marks plus chair cues such as "next speaker" or "name and address for the record". The
balance question has labels `mostly_for`, `mostly_against` and `about_even`. "Most public comment that took a side"
appears in a headline **only** for meetings that have it.

Rules written into every public question:

- **Reasons are not positions.** "The cost is high", "I'm worried about privacy" or "cars fly past my house" is
  `no_stance` unless the speaker asks for or against the proposition.
- **Reports of what residents said are not public comment.** "We heard from neighbors who want a stop sign", "the
  emails we received", "residents told staff…" are staff or official summaries. They count as `did_not_speak`, unless
  first-person testimony from the public also appears.
- **A rhetorical question with a clear ask counts; a question to staff does not.** "How are seniors supposed to cross
  four lanes in 12 seconds? Please add the signal" is for the signal. A council member asking staff the same question
  is not public comment.
- **Alternatives count against this proposition only.** "Put it on Pine instead of Main" is against the Main proposal,
  and for Pine if Pine is a proposal.
- **Conditional support is support.** "Approve it if the hours are shorter" is for it. The condition shows up in the
  outcome.
- **The public** means members of the public in open or item comment: residents, local business owners, advocacy
  groups, and professionals speaking as residents. It excludes elected officials, staff, police or department heads
  presenting, consultants, and an applicant, vendor or company presenting **its own** item. A local business owner in
  public comment counts, even when agreeing with the applicant.
- **Role inference is tiered.**
  1. Explicit cues decide: "name and address for the record", "I live on…", the chair calling public comment, or
     "council member…", "staff report…".
  2. In transcripts with `>>` speaker marks, a speaker inside a public-comment or public-hearing block is treated as
     public. That applies unless the speaker is the chair, staff introducing the item, or the applicant presenting.
  3. Otherwise the comment is left out.

## 1.3 Labels per proposition: officials, and the vote

The official reading uses `for_only`, `against_only` and `both_heard`, plus:

- `no_stance`: officials discussed it but took no side. **A question is not a stance.** A council member asking about
  cost has taken none.
- `consent_vote`: the item passed on a consent agenda or by unanimous vote **with no discussion of it**.
  Officials are not shown as having argued for it.
- `procedural_only`: the only action was a vote to continue, table or refer.

Where the passages contain a roll call or a stated tally ("motion carries 5 to 2"), the vote count is recorded from the
**outcome** question. It is not inferred from discussion.

## 1.4 Passages: item episodes, reading through to the vote

Keyword hits locate the discussion, but "I move approval of item 4B" rarely repeats the keyword. Passage selection
works like this:

1. **Split each meeting into item episodes at vote boundaries.** Boundaries are:
   - vote language: "motion", "second", "all in favor", "roll call", "aye", "nay", "carries", "fails", "call the
     question";
   - chair transitions: "next item", "next we have…", "moving on to item…", "that completes item…", "the chair
     recognizes…", "public hearing is now open/closed", "is there any further public comment", "we'll take that under
     advisement", "point of order".

   **Any explicit item number** ("4B", "item 12", "number seven on the agenda") is a hard boundary, even in soft
   language. "Next we have the variance for the same property" starts a new episode. A topic keyword in episode 1 and
   again in episode 4 means **two separate item episodes**, each read on its own. The first re-read logs how often
   episodes merge, split wrongly, or are cut by the 12-chunk rule.
2. **Read the whole episode, up to 12 chunks** (roughly 40 to 60 minutes of speech). Long public hearings between the
   staff introduction and the vote are therefore read in full. An episode longer than 12 chunks is read in full only if
   it is a public hearing; otherwise its first 4 chunks and the 4 chunks before the vote are read.
3. **Split into speaker turns** where `>>` marks or chair cues exist, so the balance question (1.2) can weigh turns, not
   chunk volume.
4. **Add the agenda or minutes** text for the item where it is on disk.
5. **Read the opening agenda.** The first two chunks are checked for an agenda read-aloud, and for whether the meeting
   is a single-topic special session or a regular docket. This sets how items are split.
6. **Coverage gate.** An episode is `unclear` if:
   - the captions cover less than 80% of the video's length;
   - the episode falls at a caption gap;
   - the episode begins or ends mid-sentence or mid-vote. Then it can't claim `no_item`, `did_not_speak` or `discussed_no_action`.

**Several proposals inside one episode.** An episode also gets an `items` question: `one_proposal`,
`several_different_proposals` or `no_specific_proposal`. Readings are stored, but **no directional headline** is
published, only when one unseparated block covers several materially different proposals. Examples are an omnibus
consent vote, or one public hearing on three parcels. Separate items with separate votes are read separately, not
suppressed.

## 1.5 Outcome labels per proposition

Each proposition uses the subset that fits it.

| Label | Meaning |
|---|---|
| `adopted` | Approved, adopted, funded or authorized as proposed |
| `adopted_with_changes` | Approved with material conditions, amendments, or less than proposed |
| `pilot_approved` | A time-limited pilot or trial was approved |
| `rejected` | Denied, voted down or dropped |
| `repealed_or_removed` | An existing rule, program, facility or authorization was repealed, ended or removed |
| `referred_or_studied` | Sent to staff, a committee or a study. Nothing is decided yet |
| `placed_on_ballot` | Referred to voters |
| `continued` | Tabled, continued or postponed to a later meeting |
| `discussed_no_action` | Discussed with no vote or action (only with enough coverage) |
| `no_item` | No item on this proposition came up (only with enough coverage) |
| `unclear` | A decision was made, but the passages don't show which |

A consent approval gives outcome `adopted`, officials `consent_vote`, and public `did_not_speak`. Several outcomes can
be true in one meeting, because each proposition and each episode has its own outcome question.

## 1.6 Privacy at excerpt selection, not just display

- For **youth crime, school safety, domestic violence, healthcare and legal matters**, chunks are screened before they
  reach the classifier. A chunk that describes an individual case is dropped: a named minor or student, an individual
  victim, a patient history, a case number, or a home address. Only policy discussion is read.
- No label may ask for, and no prompt may invite, any inference about a speaker's housing status, health, immigration
  status, race, religion or other sensitive trait.
- **Displayed quotes are reviewed separately** from readings, by the existing excerpt redaction (#1468). An aggregate
  label does not make a displayed quotation safe.

## 1.7 Headlines

Headlines are built from templates that use the proposition's verb phrase and the reading. The model writes no free
text.

- Public, presence only, always as the full breakdown: "Of \{m\} meetings with enough evidence, public comment was only
  for \{verb phrase\} in \{n\}, for and against in \{k\}, and only against in \{j\}", followed by the regime ("speaker turns
  not separable in \{x\} of \{m\}"). A bare "for and against was heard" is never shown.
- Public, balance, only where turns are separable: "In \{n\} of \{m\} meetings, most public comment that took a side was
  for \{verb phrase\}".
- Officials and outcome: "\{body\} \{outcome verb\} \{verb phrase\} in \{n\} meetings" (adopted, rejected, continued, placed on
  the ballot).
- Never "most residents", and never a sentence whose verb doesn't match the proposition's direction.

## 1.8 Using the paid full-meeting analysis where we have it

About **4,230 meetings** already have a paid full-meeting analysis from a large language model (Gemini).
**2,268** of them are among our topic-linked meetings. For each meeting it lists the **decisions**. Each decision has:
- a headline and decision statement ("Approve rezoning of 400 Elm St from R-1 to R-2");
- an outcome (approved, denied, tabled, approved with conditions…);
- a vote tally (for example yes 6, no 0);
- the competing views argued, with quotes.

Where it exists, it **informs** the reading. It is not the answer key:

| Use | How |
|---|---|
| **Name the item** | Jev can't extract item names. The decision statement becomes the proposition's named item for that episode ("approve the rezoning of 400 Elm St"), so the question asks about the actual item. |
| **Find and split items** | Each listed decision marks an item episode. It is used together with the vote and chair cues in 1.4. |
| **Cross-check the outcome** | Jev's outcome from the transcript is compared with the analysis outcome and vote tally. If they **disagree**, the episode's outcome is `unclear` and not published. If they agree, the reading stands. |
| **Vote tally** | Shown as "vote reported in the meeting analysis: 6–0", labeled as an AI reading of the meeting. It is never presented as an official record. |
| **Not used for public stance** | Its "competing views" are not tagged by who held them (public, officials or staff), so they are **not** used as evidence of public comment. |
| **Not used as validation** | It is another model's output. Our rule is to check against known answers, not by asking another model. Agreement with it is a **consistency** signal (section 3.4), never a pass mark. |

Topic-linked meetings without this analysis are read the same way, without the named item or the cross-check.

## 1.9 Cost: each passage is read once, for every topic at once

Jev bills by **input tokens per call**, and one call can carry many named questions about the same passage. So a
passage is sent **once**, with every question that applies to it: all propositions of every topic the meeting is
linked to, and every axis. It is never re-sent per topic, which is what v1 did.

Measured on 2026-12-04:
- 67,516 meetings are linked to curated topics, about 1.25 billion tokens of transcript.
- At Jev's $0.042 per million input tokens, reading **every linked meeting in full, once,** costs about **$52**.
- The v1 per-topic reads cost $7.48 for about 17,500 meeting-topic reads.

How the cost stays low:

| Rule | Effect |
|---|---|
| **One read per passage.** Questions for every topic and axis ride on the same call | No meeting text is sent twice. Meetings average about 2 linked topics, so this halves cost compared with per-topic reads |
| **Only topic item episodes are sent** (1.4), not whole meetings | Expected to cut the full-read cost by more than half |
| **Shared rules sent once per call** as a short preamble. Each question carries only its verb phrase and labels | Keeps question text from rivalling the passage when a meeting has many propositions |
| **Cheap pre-filter** (built December 15, 2026, #1982). Every episode first gets only the cheap `items` and reduced `outcome` (`no_item` / `unclear` / `item_present`) questions, and the full set only for the propositions that came up (3.2) | Passing mentions cost little: in the pilot, 3,624 of 4,403 outcome readings were `no_item` |
| **Hard budget.** Every run has `--max-input-tokens`, and a test run that sends nothing gives the exact token count and price first | No run exceeds the approved amount |
| **Already-paid work is reused.** C1 themes reuse curated readings. C4 themes and the six-topic re-read share calls with the new topics. Item names and outcomes come from the paid meeting analysis where it exists | No extra calls for them |

**Expected total for all curated topics: about $20–30**, with the full-read ceiling at about $52. The exact figure
comes from the dry run. The pilot is capped at an amount the owner approves.

---

# 2. What we changed, adapted, or could not do

| Point | Now |
|---|---|
| Stance per proposal (review 1) | Per proposition (1.1), and per **item episode** split at vote boundaries (1.4). Suppressed only within a single unseparated block. |
| Disagreement, neutrality, silence, missing evidence (review 1) | `both_heard`, `no_stance`, `did_not_speak`, `unclear` (1.2). |
| Speaker repetition inflates "most" (review 2) | Default is **presence**: which sides were heard. "Most" only where turns are separable (minutes, or `>>` marks plus chair cues) (1.2). |
| Count distinct speakers (review 1) | **Still not feasible** for about 70% of transcripts (no speaker marks). Partly feasible where `>>` marks exist; these give turn-level balance, not counts. |
| Staff summaries read as public (review 2) | New rule: third-person reports of resident input are not public comment (1.2). |
| Read to the disposition (reviews 1 and 2) | Whole episode up to 12 chunks, full public hearings, the vote included (1.4). |
| Consent votes (review 2) | `consent_vote` label for officials (1.3). |
| Double-barreled propositions (review 2) | Continue and expand split; fixed polarity; verbs on every proposition (1.1, Parts A–D). |
| Role attribution (review 1) | Tiered role inference; a comment whose role can't be inferred is excluded. A question is not a stance (1.2, 1.3). |
| Privacy at selection (review 1) | 1.6. |
| Per-axis validation, sample size, minimum floor, calibration (review 2) | Section 3, adapted to **no manual coding**. |
| Speaker counting in the ~70% of transcripts with no speaker marks (review 3) | **Accepted as not feasible.** Presence is the default, and the regime is shown on every card (1.2). |
| Paid full-meeting analysis | Informs item names, item splits and outcome cross-checks where it exists. It is never used as an answer key or for public stance (1.8). |

---

# 3. Validation and publish rules

**Nothing is published until it passes. There is no staff time for manual coding.** Validation uses only answers
that already exist in public records, or that are known because we wrote them. Our rule is to check against known
answers, never by asking another model whether a result looks right.

**Each axis is validated and published separately:** public presence, public balance, officials, and outcome. A topic
can publish its outcomes and official votes while holding back its public-comment headline.

1. **Written test passages: known by construction.** For each proposition, at least **25 passages with a directional
   answer and 20 negatives**. The negatives are `no_stance`, `did_not_speak`, and staff summaries of public input.
   They include:
   - each reviewer counterexample;
   - the same reason in both directions ("too costly, so cut it" vs "too costly not to do it");
   - amendment requests;
   - support for an alternative site;
   - a long single opponent followed by several short supporters;
   - a rhetorical question with an ask;
   - a council member's question to staff;
   - a consent vote;
   - a procedural continuance;
   - staff and council paraphrases of public input: "we've heard from a lot of neighbors that…", "the emails say…",
     "as the previous speaker mentioned…", "residents have told us…", "I've received a number of calls supporting…";
   - topic-specific independence cases:
     - homelessness: "I support clearing the camp at X but oppose a citywide ban" must be for A1 P4 and against A1 P3;
     - immigration: a pure "welcoming" resolution must be `no_stance`, and a 287(g) agreement must be read as B2 P2;
     - bike lanes: "keep the existing lane" must be against A4 P2 and not for P1;
     - drugs: "more treatment" alone must not be read against B1 P3;
     - data centers: "approve it only with water mitigation" must be for P1 and for P3.

   They are versioned in git with the question wording and re-run whenever wording changes. The negatives are where a
   wrong headline would come from, so they get the strictest bar.
2. **Outcomes against the official record.** For meetings with minutes on disk (about 3,500), the recorded action
   ("approved 5-2", "denied", "continued to January 12") is the known answer for the outcome reading from the
   transcript.
3. **Public stance against the record.** Where minutes list speakers "in support" and "in opposition", or give
   comment-card tallies, that is the known answer for public presence and balance on that item. Minutes that are silent
   are not used for scoring.
4. **Consistency checks,** with no known answer needed:
   - re-running the same passage gives the same label;
   - shuffling label order doesn't change the answer;
   - an equivalent paraphrase of the question doesn't change it;
   - a passage from an unrelated topic comes back `no_item` or `did_not_speak`.
5. **Pass bar,** per proposition and per axis:

   | Check | Bar |
   |---|---|
   | Written passages | At least 90% correct overall, and **at most 1 directional label among the 20 or more negatives** |
   | Recorded outcomes | At least 85% agreement, on at least 30 meetings |
   | Recorded public tallies | At least 80% agreement, on at least 20 meetings. With fewer, the balance axis is not published, and presence is published only if it passes the written test |
   | Consistency | Stable in at least 95% of passages |

   **Public-comment headlines need one more check.** For a topic's public axis, the written-passage bar is required, plus
   one of:
   - at least 15 meetings with usable public tallies in minutes, agreeing at least 80% of the time;
   - the owner's 20-reading spot check (item 11).

   If neither is available, the topic publishes outcomes and officials only.

   A proposition and axis that miss the bar are not published. The page shows quotes and counts only.
6. **Thresholds are calibrated, not assumed.** Classifier probabilities are often poorly calibrated, so 0.7 is only a
   starting value. Per topic and axis, the threshold is chosen to maximize precision on directional labels against the
   written passages and records, while keeping at least 60% of true directional cases.
7. **Minimum floor.** Aggregate sentences ("in \{n\} of \{m\} meetings…") and map colors need at least **5 meetings with
   enough evidence** in that place. Below that, the page shows individual meeting cards with quotes, not a summary
   or a color.
8. **The denominator is always shown, as a precise breakdown,** never a bare "for and against was heard". For example:
   "36 meetings tagged · 24 with enough evidence · public comment only for the crosswalk in 11, for and against in 4,
   only against in 2 · speaker turns not separable in 19 of 24".
   - **Validation coverage is disclosed** on every topic page: "outcomes checked against minutes in N meetings; public
     comment checked against minutes in M meetings". No page implies that every meeting was checked against a record.
   - A short **methods note** explains the difference between known answers and AI readings. Minutes are the body's own
     contemporaneous record, so they are used as known answers. The paid meeting analysis is another AI reading, so it
     is used only as a consistency check.
9. **Every headline traces back** to a defined proposition, the meetings with enough evidence, and the quoted passages.
10. **Corrections become known answers.** Each reading has a "this reading looks wrong" link. Each report is checked
    against the meeting record, and confirmed corrections join the test set. **Any proposition with 3 or more confirmed
    corrections is automatically re-validated and re-run.** Readings are marked "AI reading of the transcript".
11. **Optional owner spot check:** a one-page sheet of 20 readings with their quotes, to agree or disagree in seconds.
    It helps, but nothing waits on it.
12. **The six existing readings are re-read** under this design before new readings are published beside them (Part D).

## 3.1 Where the readings are stored, and which publish bars are live (#1794)

v4 readings are per video, episode, proposition and axis, so they do not fit `bronze_transcript_topic_lean_jev`.

| Layer | Name | Grain | Keys |
|---|---|---|---|
| bronze | `bronze.bronze_transcript_proposition_jev` (`llm.typesafe.proposition_store`) | video_id, episode_no, proposition_slug, question_version, axis | PK is the grain. `topic_id` is carried as an extra column (outside the key) so staging needs no registry lookup. Billed: protected in the [bronze rebuild plan](bronze-rebuild-plan-2026-11-30.md) |
| staging | `stg_jev__transcript_proposition` (view) | same; `is_current_question_version` per proposition | none |
| gold, `public` | `proposition_meeting_reading` | video_id, episode_no, proposition_slug, axis (current question version) | PK `proposition_meeting_reading_id` = md5 of the grain. FK (topic_id, video_id) to `topic_transcript_link`, FK topic_id to `civicsearch_topic`, FK jurisdiction_id to `jurisdictions` |
| gold, `public` | `proposition_place_summary` | jurisdiction_id, proposition_slug, axis | PK `proposition_place_summary_id` = md5 of the grain. FKs topic_id, jurisdiction_id |

The model keeps only readings whose (topic_id, video_id) is in `topic_transcript_link`. That pair is not a declared foreign key: `topic_transcript_link` has no unique key on it, and the protected table isn't rebuilt to add one (found on the first build, December 5, 2026).

`proposition_place_summary` carries the denominators of 3.8 (`meetings_tagged`, `meetings_read`,
`meetings_enough_evidence`), per-side meeting counts, the regime split and `label_counts`. `publishable` is
`meets_floor and validation_passed`:

| Bar | State |
|---|---|
| 3.7 floor: at least 5 meetings with enough evidence in the place | **Live** in SQL (`meets_floor`) |
| 3.8 denominators and regime split | **Live** (counts) |
| 3.5 written passages (at least 90%, at most 1 directional label among 20 or more negatives) and consistency (at least 95%) | **Live** once the #1792 harness has run: `python -m llm.typesafe.proposition_validation_store` loads its results files into `bronze.bronze_proposition_validation`, and `stg_jev__proposition_validation` feeds `validation_passed` (#1985) |
| 3.5 recorded outcomes (at least 85% on at least 30 meetings), recorded public tallies (at least 80% on at least 20 meetings), and the extra check for the public axes | Not included yet (#1793, minutes) |

With no result for a proposition and axis, or a result for older wording, `validation_passed` is false, so
`publishable` is false. The thresholds live in the harness (`llm.typesafe.validate_propositions`); no threshold is
invented in SQL.

### Area roll-ups: county, state, nation (December 5, 2026, #1988)

`proposition_area_summary` (gold, `public`) adds the readings up to the areas the story maps draw.

- **Grain:** `area_level` (`county`, `state`, `nation`), `area_id` (5-digit county geoid, state code, or `US`), `proposition_slug`, `axis`.
- **Keys:** PK `proposition_area_summary_id` = md5 of the grain. FK `topic_id` to `civicsearch_topic`. `area_id` is not an FK because it mixes geoids and codes.
- **Columns:** `area_name`, `state_code`, `state` (both null for the nation), and the same denominators, per-side counts, regime split and `label_counts` as `proposition_place_summary`. `meets_floor` needs 5 meetings with enough evidence **in the area**; `validation_passed` is false until the harness (#1986); `publishable` is both.
- **Counting:** meetings are distinct by `video_id` at every level.
- **County placement:** a county government is placed by its own geoid; a city or town by `jurisdiction_county_crosswalk`. School districts and places the crosswalk lacks are left out of county rows (never guessed) but count in the state and nation rows (#1918 tracks a full link). To list the unplaced meetings per state, run this read-only query:

```sql
select j.state_code, count(distinct r.video_id) as unplaced_meetings
from public.proposition_meeting_reading r
join public.jurisdictions j using (jurisdiction_id)
left join public.jurisdiction_county_crosswalk x on x.geoid = j.geoid and j.jurisdiction_type in ('city', 'town')
where j.jurisdiction_type <> 'county' and x.geoid is null
group by 1 order by 2 desc;
```

- **Balance gating (#1983):** a `public_balance` reading counts only where the same video, episode and proposition has `public_presence` of `for_only`, `against_only` or `both_heard`. `proposition_place_summary` needs the same gate (follow-up after #1986).

Dated December 5, 2026: model name, grain, keys and columns fixed as above.

## 3.2 Running the v4 screen (December 5, 2026, #1951)

`python -m llm.typesafe.screen_propositions --topic <topic-slug>[,<topic-slug>...] [--limit N] [--dry-run] [--max-usd X]`

- **Meetings:** captioned meetings linked to the topic in `public.topic_transcript_link`, newest first, `--limit` per topic, read only when they are LocalView meetings (unless the channel is junk) or come from a channel classified as a government's and not junk. Everything else is reported by reason: junk, no channel on record, channel undecided, channel not a government's. A protest video filed under a town was in the first sample, which is why. The transcript is read DB-first, as v1 does.
- **Speaker turns (#1995):** about 77% of captions carry no `>>` speaker marks, so a resident's words can run straight on from the chair's call. `build_state` passes the passage through `propositions.mark_turns`, which adds `>>` after a floor hand-over ("next speaker", "name and address for the record", "you may begin", "go ahead when you're ready") and before "my name is", unless a mark is already there. Nothing else in the text changes. `PASSAGE_FORMAT` ("turns-v1") is part of `question_version`, so readings made before it are re-read, and the known-answer fixtures carry the new versions. The harness sends passages through the same `build_state`, so it tests what the screen sends.
- **One passage, one call:** a passage that hits several requested topics is sent once with every question that applies (1.9). The per-topic rows of the dry-run table are each topic alone, so they can add up to more than the total.
- **Skip:** a (video, episode, proposition, question version) already in `bronze.bronze_transcript_proposition_jev` is not read again. A missing table counts as nothing screened.
- **`--dry-run`:** counts meetings, episodes, requests and estimated input tokens, prices them at Jev's listed rate (`llm/usage/prices.yaml`) and prints a table. It sends nothing and writes nothing (no DDL).
- **Paid run:** needs `--max-usd`, refuses when the estimate is over it, reads Jev usage before and after, stops at the first 402 or 429 and keeps what is stored. It starts only on the owner's yes for that run (AGENTS.md).
- **Cheap first pass (December 15, 2026, [#1982](https://github.com/getcommunityone/open-navigator/issues/1982)):** each episode is first asked only `items` and the reduced `outcome` per proposition (`no_item` / `unclear` / `item_present`, `questions_for(full=False)`). The full questions follow only for propositions that answer `item_present` or `unclear`, or got no answer. Every prefilter answer goes into `bronze.bronze_transcript_proposition_prefilter_jev` (one row per video, episode, proposition and question version). A `no_item` there counts as screened, so a re-run doesn't ask again. `--no-prefilter` asks the full questions straight away.
- **Estimate:** the dry run prints the prefilter tokens, the full-question tokens for the same episodes (what a run cost before #1982) and the expected total. The expected total is the prefilter plus the full questions for 17.7% of propositions, the share of the pilot sample's outcome readings that weren't `no_item` (779 of 4,403). It also prints the expected saving and the ceiling if every proposition passes. A paid run is refused when the expected total is over `--max-usd`, and still stops when the real input tokens reach it.
- **Prefilter known answers:** the harness (3.13) also asks the prefilter question, as axis `prefilter`, on passages derived from each topic's officials-axis written passages by case. Item cases expect `item_present`; `wrong_topic` and `unrelated_sense` expect `no_item`; ambiguous cases are left out. More than one item passage read as `no_item` fails it, because a false `no_item` silently loses a reading.

**Changed 5 Dec 2026 ([#1983](https://github.com/getcommunityone/open-navigator/issues/1983)):** `proposition_place_summary` counts a `public_balance` reading only where the same item's `public_presence` reading says the public spoke (`for_only`, `against_only` or `both_heard`), as `proposition_area_summary` does (#1988). In the pilot readings, balance rows went from 833 places (922 meetings) to 72 places (73 meetings): the rest said "about even" where nobody spoke.

## 3.13 Running the known-answer harness

*Added 2026-12-05 (#1792).* The written passages of item 1 live in `packages/llm/tests/fixtures/propositions/<topic_slug>.yaml`, one file per topic.
Each item has `id`, `passage`, `proposition` (a registry slug), `axis`, `expected_label` and `case` (the section 3.1 case it covers).
Each file records the `question_version` of every proposition it covers, so rewording a question marks the fixtures stale.
The passages are fictional and written for this purpose. The first fixtures cover the public presence axis of the nine pilot topics of #1797. Balance fixtures are not needed (the axis is retired, #3043).

**Outcome fixtures (#1792, 2026-12-16).** `budget.yaml` carries the first `outcome` items: 53 per proposition (31 directional, 22 negatives), covering every section 3.1 case. Each passage ends with what the body did, and the case sets the known answer:

- a motion to adopt that carries (`plain_for`, `long_opponent_short_supporters`, a consent agenda that names the item, a members-only special meeting) is `adopted`; one that fails (`plain_against`, a council voting down what the public asked for) is `rejected`; split votes (`both_sides`, `rhetorical_ask`, `same_reason_both_ways`, `independence`) follow the tally;
- an amendment or condition written into the motion before it passes (`conditional_support`, `amendment_request`) is `adopted_with_changes`;
- a motion to send the item to a committee is `referred_or_studied`; a motion to continue it is `continued`;
- discussion, questions, a staff summary, a status update or a hearing with no action is `discussed_no_action`;
- an item on another subject, a passing reminder before a different item, and another sense of the word ("a tight budget for our trip") are `no_item`, which the wrong-topic check accepts.

**Pickleball (#1792, 2026-12-16).** `pickleball.yaml` carries the same 53 outcome cases per proposition, written for converting the Hollis Park tennis courts (`p1-build-courts`) and for limits on court hours and lights (`p2-operating-limits`), with the same case rules. `p1-build-courts` is a per-item proposition, so it adds two `alternative_site` passages: a resident asks for another site and the board approves the named one anyway (`adopted`), and a member sends the item back to study another site (`referred_or_studied`). Read against the named site, never against pickleball. Another sense of the topic's words ("the county courts are backed up", "the city limits sign") is `no_item`.

**Bike lanes (#1792, 2026-12-16).** `bike-lanes.yaml` carries the same 53 outcome cases for each of its three propositions: a protected lane on Alder Street (`p1-add-lane`), removing the Harlan Avenue lane (`p2-remove-lane`) and a Complete Streets and bicycle plan (`p3-bike-plan`). `p2-remove-lane` is a repeal proposition, so its outcome labels have no `adopted`: a removal that passes, as presented, as amended or on a consent agenda, is `repealed_or_removed`, and one that fails is `rejected`. Another sense of "lane" (the streetlight on Orchard Lane, the pool's lap lanes, an interstate lane closure) is `no_item`.

**Decision (cloud worker 2, 2026-12-16):** a removal passed with a change written in (keeping part of the lane) is still `repealed_or_removed`, because a repeal proposition has no "with changes" label.

**Water fluoridation (#1792, 2026-12-16).** `water-fluoridation.yaml` carries the same 53 outcome cases for each of its two propositions: adding fluoride to the city water supply (`p1-fluoridate`) and putting the fluoridation question on the November ballot (`p2-refer-to-voters`). A referral that passes is its own outcome, `placed_on_ballot`, never `adopted`. Another sense of the topic's words (flickering fluorescent lights, a splash pad with no water, a water main break) is `no_item`, and so is a ballot question on another subject (a library levy).

**Decision (cloud worker 1, 2026-12-16):** a referral passed with its ballot wording changed (for example, to state the yearly cost per household) is still `placed_on_ballot`, not `adopted_with_changes`: the voters are asked either way, and the label set keeps one answer for "it went to the ballot".

**License plate readers (#1792, 2026-12-16).** `license-plate-readers.yaml` carries the same 53 outcome cases for each of its three propositions: buying readers for the police department (`p1-procure`), limits on how long reader data is kept and who it is shared with (`p2-limits`), and removing the readers (`p3-remove`). `p3-remove` is a repeal proposition, as bike lanes' `p2-remove-lane` is: a removal that passes, as presented, as amended or on a consent agenda, is `repealed_or_removed`, never `adopted`. Another sense of the topic's words (a library e-reader kiosk, a dog license form, lunch plates, a speed limit sign, a data plan hotspot, a ride share pickup spot) is `no_item`.

**Decision (cloud worker 1, 2026-12-16):** a removal passed with some readers kept (the two at the highway entrances) is still `repealed_or_removed`, because a repeal proposition has no "with changes" label; and a vote for data limits with a longer retention period written in is `adopted_with_changes`, since the limits still pass.

The other 10 topics' outcome fixtures are still to write; a paid outcome run needs the owner's yes.

**Officials fixtures (#2039).** Every one of the 30 propositions of the 10 read topics also carries 54 to 56 `officials` items: 26 directional (`for_only`, `against_only`, `both_heard`) and 26 negatives (`no_stance`, `consent_vote`, `procedural_only`), plus a few `unclear`, so each meets the 25 and 20 bars (siting and per-item propositions add two `alternative_site` items). The passages are fictional meeting transcript text: a chair's procedural line first, then members named by title (Councilmember, Commissioner, Trustee), then the motion, second, roll call and tally. They are written per proposition, so direction follows that proposition's own statement: for `license-plate-readers.p3-remove` a vote to remove the readers is `for_only` and a vote to keep them is `against_only`. Cases and labels:

- a recorded vote for (unanimous with a stated reason) is `for_only`; a recorded vote against, or a motion failing unanimously, is `against_only`;
- a split vote with members on both sides, a long opponent followed by short supporters, and a divided discussion are `both_heard`;
- conditional support, a rhetorical question with a clear ask, the same reason argued both ways, officials in a work session with no public, a vote with no public comment, public for and officials against (and the reverse), and officials who back an alternative site are directional by what the officials say or vote;
- an amendment request, a reason without a position, a passing mention in a list, an unrelated sense of the keyword, a routine staff update, staff paraphrasing residents, and members only asking staff questions are `no_stance`;
- an item passed on a consent agenda, or unanimously with no discussion, is `consent_vote`;
- a motion only to continue, table, postpone or refer is `procedural_only`;
- an item on another subject (`wrong_topic`) is `no_stance`; the wrong-topic consistency check accepts `no_stance` or `unclear` on this axis, because it has no `did_not_speak` or `no_item` label;
- a public hearing with officials silent and no action (`public_only`) is `unclear`.

A free dry run lists no fixture problems for any topic. The paid officials run is about 6,500 requests and about $0.26 at the listed Jev price, and runs only on the owner's yes.

**Officials scoring: no-side labels merged (owner decision, 2026-12-06).** On the officials axis, `no_stance`, `consent_vote`, `procedural_only` and `unclear` all mean "no side taken". The harness scores them as one label, `no_side` (`OFFICIALS_NO_SIDE`, `SCORING = "officials-no-side-merged-v1"`, written into each results file). Direction labels (`for_only`, `against_only`, `both_heard`) must still match exactly. The map shows only direction, so the reason a member took no side doesn't change any color.

Results from the first run ($0.51):

| Axis | Scoring | Passed | Failure |
|---|---|---|---|
| Officials | Exact labels | 0 of 30 | Accuracy about 0.76, almost all from mixing up the no-side reasons |
| Officials | Merged | 29 of 30 | `homelessness.p1-continue-existing` fails the wrong-topic check (0.67) |
| Public presence | Re-scored the same run | 28 of 30 | `homelessness.p2` fails wrong-topic; `data-centers.p3-mitigation` written accuracy 0.88 < 0.90 |

Each results file also keeps the raw answer of every variant (`answers`), so a scoring change can be re-scored offline without a new paid run.

**Topic anchoring (#2089, 2026-12-06).** Every proposition's wording must name its topic. Three homelessness propositions said only "shelter, housing or services": `p1-continue-existing`, `p2-add-new-capacity` and `p5-site`. On that wording Jev read a leaf-pickup vote as "for continuing existing services" and "please fund the senior center roof" as "for new service capacity", which failed the wrong-topic check. All three now say "homeless shelter" or "for people experiencing homelessness", which changes their `question_version`. Their readings are re-read under the new wording, and the old readings stay current until the new ones are screened.

**Five more topics anchored (#2113, 2026-12-06).** `budget`, `local-taxation`, `zoning-regulations`, `affordable-housing` and `water-sewer-stormwater` had unanchored wording such as "approve the drainage project", "adopt the identified budget version" and "adopt the zoning code amendment". Their `verb_phrase` and `item` now name the topic (overrides in `_ANCHORED` in `propositions.py`, so the CivicSearch theme rows they copy from keep their own wording). Slugs are unchanged and `question_version` changes. Four propositions that exist only on the curated topic (`p3-density`, `p3-abatement`, `p4-special-assessment`, `p4-rental-assistance`) come from residents' public-comment wording (#2119) and are added through `_CURATED_EXTRA`. "Workforce housing" is already a keyword of the affordable-housing topic in `curated_topics.csv`. Known-answer fixtures for all five are in `packages/llm/tests/fixtures/propositions/`.

| Proposition | Wording (`verb_phrase`) | `item` |
| --- | --- | --- |
| `budget.p1-adopt-budget` | adopt the identified version of the government's annual budget | annual budget |
| `budget.p2-amendment` | approve the named amendment or reallocation of funds within the government's budget | government budget amendment |
| `local-taxation.p1-tax-change` | approve the named local tax change (property, sales, lodging, millage or other tax; raise, renew, reduce or repeal, as stated in the label) | local tax change |
| `local-taxation.p2-ballot` | place the named local tax change (property, sales, lodging, millage or levy) on the ballot for voters | local tax ballot referral |
| `local-taxation.p3-abatement` | approve the named local tax abatement or tax incentive | tax abatement |
| `local-taxation.p4-special-assessment` | approve the named special assessment on properties | special assessment |
| `zoning-regulations.p1-approve-item` | approve the identified rezoning request (a zoning map change) as proposed | rezoning |
| `zoning-regulations.p2-code-amendment` | adopt the amendment to the zoning code (the text of the zoning ordinance) | zoning code amendment |
| `zoning-regulations.p3-density` | allow higher-density housing in the named area | higher-density zoning |
| `affordable-housing.p1-funding` | fund affordable housing for low- and moderate-income households | affordable housing funding |
| `affordable-housing.p2-program-rules` | adopt the rules of a local affordable housing program (eligibility, income limits or set-asides) | affordable housing program rules |
| `affordable-housing.p3-site` | approve the proposed site for an affordable apartment building or housing development | affordable housing site |
| `affordable-housing.p4-rental-assistance` | fund rental assistance for low-income households | rental assistance |
| `water-sewer-stormwater.p1-rate-change` | approve the water utility rate change for drinking water customers (alone or as a combined water and sewer rate) | water utility rate change |
| `water-sewer-stormwater.p2-infrastructure` | approve the drinking water supply, treatment or distribution infrastructure project | drinking water project |
| `water-sewer-stormwater.p3-conservation-rule` | adopt the water conservation rule (limits on how residents may use water) | water conservation rule |
| `water-sewer-stormwater.p4-rate-charge` | approve the sewer utility rate or sewer connection charge (alone or as a combined water and sewer rate) | sewer rate |
| `water-sewer-stormwater.p5-extension` | approve the sewer line extension or wastewater treatment capacity project | sewer project |
| `water-sewer-stormwater.p6-connection-requirement` | adopt a requirement that properties connect to the public sewer system | sewer connection requirement |
| `water-sewer-stormwater.p7-fee` | adopt the stormwater utility fee or its design | stormwater fee |
| `water-sewer-stormwater.p8-drainage-project` | approve the stormwater drainage project | stormwater drainage project |
| `water-sewer-stormwater.p9-rule` | adopt the stormwater management rule for runoff and drainage | stormwater rule |

```bash
# free: check the fixtures, build the requests, print counts and the estimated cost; sends nothing
python -m llm.typesafe.validate_propositions --topic <topic-slug>[,<topic-slug>] --dry-run

# paid: needs the owner's yes for the run, and refuses above the cap
python -m llm.typesafe.validate_propositions --topic <topic-slug> --max-usd <cap>
```

A live run sends four requests per passage (the question, the same again, the label options reversed, the question reworded) and writes `data/cache/proposition_validation/<topic_slug>.json`.
The file holds, per proposition and axis, the accuracy and the number of directional labels among the negatives (the 3.5 bars), the four consistency rates, and `validation_passed`.
The publish rule reads that flag. The schema is in the module docstring of `llm.typesafe.validate_propositions`.

---

# 4. Scope: all 107 topics

:::note Scope decision, 2026-12-05
The owner narrowed for/against readings to **14 topics**:
- **Pilot (9):** homelessness and shelters, traffic safety, parks funding, bike lanes, guns, short-term rentals, pickleball, license plate readers, water fluoridation.
- **After a passing pilot (5):** budget, local taxation, zoning regulations, affordable housing, water/sewer/stormwater.

Every other topic shows meeting counts and quoted passages only, with no for/against reading. The propositions for the rest stay defined in `llm.typesafe.propositions` but aren't screened or published. Since 2026-12-05 the CivicSearch themes are merged into 64 curated topics ([#1850](https://github.com/getcommunityone/open-navigator/issues/1850), [#1851](https://github.com/getcommunityone/open-navigator/issues/1851)). The tables below describe the full design for reference.
:::

| Group | Topics | Treatment |
|---|---|---|
| Already read (v1 design) | 6 | Re-read under v4 (Part D) |
| **Part A**: big curated topics | 4 | Propositions in full |
| **Part B**: other curated topics | 22 | Propositions, compact |
| **Part C**: CivicSearch broad themes | 75 | Reuse, per-item template, own propositions, or descriptive only |

The 11 newest curated topics have no meetings linked yet; their link table is rebuilt first, and a sample is checked
before any reading.

---

# Part A: four big curated topics

### Which wording counts (December 6, 2026, #2111)

When a proposition is reworded, its readings under the old and new wording are never mixed. The served reading is the
wording with the **most meetings read**, the newest on a tie (`stg_jev__transcript_proposition.is_current_question_version`).
The new wording takes over only once its re-read covers as many meetings, so a sample under new wording can't shrink
the maps. Before #2111 the newest wording won, and a 179-meeting homelessness sample would have replaced 11,925 meetings.

The known-answer result is matched to the same wording: `stg_jev__proposition_validation` keeps one row per
(proposition, axis, wording), and both summaries join on the wording their readings were made under. A pass for new
wording does not validate readings made under old wording.

## A1. Homelessness and shelters (19,028 meetings)

| # | Proposition | Notes |
|---|---|---|
| P1 | Continue or renew **existing** shelter, housing or services for people experiencing homelessness (renewing a contract, grant or program at its current level) | "Renew the soup kitchen grant" is for P1. |
| P2 | Fund or add **new** shelter, housing or service capacity (new beds, a new shelter, warming center, navigation center, supportive housing or outreach) | "Renew the grant, but don't add overnight beds" is for P1 and against P2. "Please fund the warming center" is for P2. Silence about enforcement says nothing about P3 or P4. |
| P3 | Adopt or tighten rules on public camping or encampments | Wording: "supports stricter public-camping rules". Repealing or suspending a rule is its own item, read as "repeal the camping rule" (1.1). |
| P4 | Clear or close a specific encampment (an operational sweep or cleanup, often funded or directed without a new ordinance). The prompt says: **an operational sweep is not evidence of support for a camping ordinance, and the reverse** | "Close the camp at the school entrance after offering placements, but oppose a citywide ban" is for P4 and against P3. |
| P5 | Approve the proposed location for a shelter, service site or housing project | "Fund it, but use the vacant clinic" is for P2 and against P5. This proposition is never rolled into P2. |
| P6 | Fund or run a program that sends people experiencing homelessness **out of the jurisdiction** (bus tickets, relocation or reunification travel), or limit shelter or services to local residents. Short label: "homeless relocation program" (#2102, added 2026-12-15) | Wording: "supports sending homeless people elsewhere". Clearing a camp without moving people out of town is P4, not P6. A residency rule for shelter beds is for P6. "Help them get home" with no program or rule named is `no_stance`. Funding beds for anyone who shows up is P2, and says nothing about P6. |

- **Outcomes:** each proposition has its own question, so "funded a shelter and adopted a camping rule" is recorded
  as both.
- **Excludes:** passing mentions in lists of needs; budget lines read with no debate; police call summaries; routine
  point-in-time counts with no proposal (these are `no_stance`); warming centers announced only as a weather
  response; "homeless" pets; and "encampment" in scouting, history or military senses.
- **Privacy:** personal narratives of being homeless are never used to infer anything about the speaker.
- **P6 (#2102, 2026-12-15).** Added after P5, so P1 to P5 keep their slugs and `question_version`s and their readings stay
  current. Its 110 written passages (`homelessness-and-shelters.yaml`, the same case mix as P4) pass the fixture checks.
  Homeless encampments still reuses only P3, P4 and P5. On the maps, "for" P6 is drawn red (it moves people experiencing
  homelessness away), marked as proposed until the owner confirms it. Not done yet, because each step is paid and waits for
  the owner's yes: the Jev validation (`validate_propositions --topic homelessness-and-shelters`, about $0.10 for the whole
  topic by the free dry run), and the screen of past homelessness meetings (priced first with
  `screen_propositions --dry-run`, which needs the warehouse). P6 is not in the Gemini + Claude Pass 2 questions
  (`pass2_question.csv`).

## A2. Traffic safety (14,380 meetings)

| # | Proposition | Notes |
|---|---|---|
| P1 | Install a requested or proposed street safety measure: crosswalk, signal, stop sign, traffic calming, or a school zone | "Cars fly past my house" alone is `no_stance`. |
| P2 | Lower a speed limit | Separate from P1: "add the crossing but keep the speed limit" is for P1 and against P2. |
| P3 | Adopt a safety plan or program (Vision Zero, a safety action plan) | |
| P4 | Approve the proposed location or design of a safety measure | "Add the crosswalk, but at Oak not Elm" is for P1 and against P4. A design change the body adopts is `adopted_with_changes`. |

- **Outcomes:** `referred_or_studied` (a speed study), `pilot_approved`, `adopted`, `repealed_or_removed` and
  `rejected` are kept distinct.
- **Excludes:** automated cameras, speed bumps, road diets and roundabouts (each has its own topic). Also excluded:
  traffic volume, queuing or access debates about a development, unless a speaker takes a side on a concrete safety
  measure; parking; repaving; crash statistics with no proposal.
- **Keywords:** drop "drunk driving" and "reckless driving" as standalone selectors. Keep them only next to a policy,
  program or street-measure term.

## A3. Parks funding (12,127 meetings)

| # | Proposition | Notes |
|---|---|---|
| P1 | Approve the identified parks funding or financing (a budget line, contract, grant appropriation, bond, levy or impact fee) | |
| P2 | Refer a parks bond or levy to voters | Its own outcome, `placed_on_ballot`. It is not adoption and not deferral. |
| P3 | Approve the proposed location or design of a parks project | Siting or design objections ("put the splash pad at Riverside") count here only, never against P1. |

- **Outcomes:** a grant *application* is `referred_or_studied`. Acceptance or appropriation is `adopted`. Funding less
  than proposed is `adopted_with_changes`. Dropping funding is `rejected`. A delay is `continued`.
- **Excludes:** hours, scheduling, routine work orders, private facilities, and descriptions of existing parks with no
  spending decision. Also parking, RV, mobile-home, industrial or business parks, and pro-team stadium deals. Parkland
  dedication counts only when the body is deciding a land contribution or fee in lieu.

## A4. Bike lanes (10,221 meetings)

| # | Proposition | Notes |
|---|---|---|
| P1 | Add or extend the proposed bike lane or bicycle facility on the named street or route | "Put the protected lane on Pine instead of Main" is against Main, and for Pine if Pine is proposed. |
| P2 | Remove, narrow or pause an existing bike lane | Written explicitly so that "keep the lane" reads as **against** P2. |
| P3 | Adopt a bicycle or Complete Streets plan, where it substantively addresses bicycle facilities | |

- **Outcomes:** routine restriping is maintenance (`no_item`). A restriping plan that adds or removes a lane is a
  change. Pilots and alternative alignments are kept distinct. A pause or referral is procedural, unless it formally
  suspends an authorization.
- **Excludes:** a park loop with no transportation role; bike share or e-scooter contracts with no lane; bike racks;
  theft; motorcycles; and incidental references to existing lanes in resurfacing updates.

---

# Part B: the other 22 curated topics

## B1. Public-safety response topics

Propositions name **specific responses**. Each response gets its own question, so silence about enforcement never
counts against it, and "fund diversion instead of detention" reads as for diversion and against detention, not as
"both".

| Topic (meetings) | Propositions (each is its own for/against question) | Key excludes and privacy |
|---|---|---|
| Violent crime (5,626) | P1 more policing or enforcement capacity; P2 violence prevention or intervention programs; P3 victim services funding | "Tell us what happened" is `no_stance`. Statistics with no proposal are `no_stance`. Illustrative incidents and case details are excluded. |
| Theft and break-ins (4,454) | P1 enforcement or recovery programs; P2 physical or environmental prevention (lighting, locks, cameras on public property, design) | Lost-property notices, audit or embezzlement theft, and isolated case reports are excluded. |
| Youth crime (3,121) | P1 detention capacity or tougher juvenile penalties; P2 diversion or youth intervention programs; P3 youth curfew | **Case material is removed before classification.** Youth recreation and school discipline are excluded unless explicitly linked to juvenile justice. |
| Drugs and overdoses (8,345) | P1 naloxone or harm-reduction programs; P2 treatment and recovery funding; P3 increase drug enforcement or penalties (asking for decriminalization or less enforcement is against P3) | Individual medical histories and incidental mentions are excluded. Cannabis licensing goes to its own theme. |
| Opioid settlement (1,000) | P1 allocate settlement funds to the proposed uses; the uses are coded by **funded purpose**: treatment, prevention, harm reduction, enforcement, other proposed allocation | Naloxone for deputies is *harm reduction* (by purpose), not enforcement. Litigation updates and receipt reports are excluded. Outcomes: `adopted`, reserved for later (`continued`), reallocated (`adopted_with_changes`). |
| Domestic violence (4,572) | **Descriptive only.** It has no topic-level reading. A specific funding item ("renew the shelter grant") may be read as P1 approve the named grant or program | Protective-order details and identifiable disclosures are excluded from snippets and passages. Proclamations, reports and funding actions are labeled differently. |

## B2. Services

| Topic (meetings) | Propositions | Key excludes |
|---|---|---|
| Police staffing (4,096) | P1 add authorized police positions; P2 raise police pay or retention benefits; P3 approve the police budget or labor contract as proposed | Routine staffing updates, equipment covered by other topics, and individual discipline. "Maintain current staffing" counts as against P1. |
| Fire and EMS (5,386) | P1 increase fire or EMS service level (staff, units, response); P2 change the delivery model (provider switch, consolidation, contract vs department crews); P3 approve a station site | Incident summaries, mutual aid with no decision, inspections, burn bans. |
| School safety (4,888) | P1 keep or add school resource officers ("keep current SROs, don't add more" is for P1; removing them is against); P2 physical security measures; P3 threat-assessment or counseling programs | Student cases removed before classification. Discipline, drills with no debate, and traffic-only items are excluded. |
| Immigration and sanctuary (898) | Two propositions with opposite verbs; each meeting's item decides which applies: P1 limit local participation in federal immigration enforcement (decline detainers, end information sharing, a sanctuary policy); P2 adopt or expand local cooperation with federal immigration enforcement (a 287(g) agreement, honoring detainers). Headlines use the item's own verb, for example "supported local cooperation with federal immigration enforcement" | A "welcoming" resolution with no cooperation terms is `no_stance`. Personal histories are excluded, and status is never inferred. Outcomes separate a nonbinding resolution from a binding policy and from agreement renewal or termination. |
| Animal shelters (7,483) | P1 shelter capacity or funding; P2 trap-neuter-return; P3 change in shelter operator or contract; P4 ban retail pet-store sales or commercial breeding of dogs and cats | Adoption announcements, individual animal cases, wildlife, and backyard chickens. |

## B3. Newest curated topics (link rebuild and sample check first)

Each topic is anchored to **a named project, permit or rule**. Permit decisions and general rules are separate
propositions.

| Topic | P1 (permit or site) | P2 (general rule) | Notes |
|---|---|---|---|
| Duplexes and missing middle (100101) | approve the named duplex, ADU or project | allow the housing type more widely (zoning change) | ADUs are split out where they are a separate item. |
| Road diets (100102) | reallocate lanes on the named segment (permanent or pilot) | adopt a policy or plan with lane reallocations | "Lane reallocation" in label text. Work zones and routine restriping excluded. |
| Backyard chickens (100103) | approve an individual permit | allow keeping hens (limits on number, no roosters, conditions in outcomes) | "Allow four hens, no roosters" is for P2. |
| Speed and red-light cameras (100104) | P1 install, expand or renew speed cameras; P2 install, expand or renew red-light cameras | P3 end or suspend a camera program (fixed polarity for repeal items) | Neutral cues: "fine revenue" and "administrative process", never "revenue grab". Pilot, rollout, vendor renewal, repeal and suspension are kept distinct. |
| Speed bumps (100105) | install the named device (bump, hump, table, cushion) | remove an existing device | Cushions vs full humps is a design alternative, not opposition. |
| Roundabouts (100106) | build the roundabout at the named intersection | — | "Build it at Oak, signal at Pine" is read per intersection. |
| Gas stations and travel centers (100107) | approve the named station or travel center | — | Conditional approval ("no overnight truck parking") is `adopted_with_changes`. |
| Artificial turf (100108) | install or replace with synthetic turf at the named field | — | Replacing a worn synthetic field with a different infill is for P1. |
| Homeless encampments (100109) | **reuses A1 P3, P4 and P5** | — | Geographically limited rules and conditions are visible in outcomes. |
| Solar farms (100110) | approve the named utility-scale project | adopt or change a solar siting rule or moratorium | |
| Battery storage (100111) | approve the named facility | adopt or change a storage siting rule | Vehicle, device and small backup batteries are excluded. |

---

# Part C: the 75 CivicSearch broad themes

## C1. Reuse a curated reading (12 themes)

**Rule:** a broad theme shows a curated reading **only for meetings that the curated topic also matched, and only for
the matching proposition.** The page labels it "reading from \{curated topic\}: \{proposition\}", shows how many of the
theme's meetings are covered, and links to the curated page. Different curated readings are never pooled into one
color.

| Theme | Reuses |
|---|---|
| Homelessness issues | A1 (all six propositions, shown separately) |
| Gun violence | Guns, only where a gun measure is the item. "Fund violence interruption" goes to Violent crime P2, not Guns. |
| Drugs | B1 Drugs and overdoses. Cannabis licensing goes to the Cannabis theme. |
| Fire department; Emergency Medical Services | B2 Fire and EMS. Code actions stay descriptive. |
| Bicycle transportation | A4. Bike share stays descriptive. |
| Surveillance cameras | License plate readers, and Speed and red-light cameras, shown separately. Security and body cameras stay descriptive. |
| Parks and Recreation | A3. Hours and operations stay descriptive. |
| Animal issues | B2 Animal shelters. Leash and other rules stay descriptive. |
| Traffic management | A2. Signal timing and operations stay descriptive. |
| Turf and grass | Artificial turf. Grass maintenance stays descriptive. |
| Renewable energy | Solar farms and Battery storage, shown separately. Procurement stays descriptive. |

## C2. Per-item themes (16 themes)

One template: **P1 = approve the identified item as proposed.** Each item episode (1.4) is read on its own, with the
item named from the paid meeting analysis where it exists (1.8). Only when one unseparated block covers several
items is there no headline. Permit decisions and general rules are separate
propositions. Outcomes include `adopted_with_changes` and withdrawal.

| Theme | P1 item | P2 general rule (where it applies) | Must-handle case |
|---|---|---|---|
| Zoning regulations | the rezoning application | a zoning code amendment | Two rezonings with separate votes are read as two episodes. Two parcels in one hearing and one vote: no headline |
| Land use | the land-use approval (subdivision, site plan) | a plan or map amendment | |
| Development projects | the project (by phase if phased) | — | "Approve phase one only" is `adopted_with_changes` |
| Downtown development | the project | the plan; the incentive or subsidy (P3) | |
| Annexation process | the annexation | the service agreement (P2) | |
| Alcohol licensing | the license issue or renewal | hours or other restrictions | |
| Cannabis regulation | the business license or location | allowing the business type | |
| Business licensing | issue or renew the license | sanctions or fee relief | |
| Building setbacks | the variance | a code amendment | |
| Fencing issues | the fence permit or variance | a rule change | |
| Signage regulations | the sign permit | a sign rule (billboards, digital signs) | |
| Airport operations | the named expansion or capital project | operating restrictions | Keeping the airport open is not the question |
| Events and celebrations | the event permit | the street closure (P2) | |
| Public art | the appropriation | the selection of the work (P2) | |
| Sports facilities | the project | the financing (P2) | |
| Swimming pools | **the operative action, named as a verb phrase**: "open the pool", "renovate the pool" or "close the pool". Never a neutral "pool decision" | — | "Keep the pool open" when the item is closure counts against "close the pool". The headline uses the item's verb ("opposed closing the pool"), never "supported the pool" |

## C3. Themes with their own propositions (19 themes)

| Theme | Propositions |
|---|---|
| Budget discussions | P1 adopt the identified budget version; P2 the named amendment or reallocation |
| Local taxation | P1 the named tax change (raise, renew, reduce or repeal, stated in the label); P2 place it on the ballot |
| Municipal bonds | P1 authorize the named issuance; P2 refer it to voters (refunding stays descriptive) |
| Debt management | P1 take on **new** debt (refinancing without new principal stays descriptive) |
| Salary and compensation | P1 the named pay change **for the named group** (several groups are read separately) |
| Water management | P1 the rate change; P2 the infrastructure project; P3 the conservation rule |
| Sewer infrastructure | P1 the rate or connection charge; P2 the extension or capacity project; P3 a connection requirement |
| Stormwater management | P1 the fee (or its design); P2 the drainage project; P3 the rule |
| Waste management | P1 the contract award or renewal; P2 the rate change; P3 the service change |
| Affordable housing | P1 funding; P2 program rules; P3 the proposed site |
| Tenant issues | P1 the named protection (inspections, just-cause, rent limits: each read separately) |
| Public transit | P1 service expansion; P2 the route or stop change; P3 the fare change |
| Sidewalk infrastructure | P1 build the sidewalk; P2 the financing or assessment; P3 the alignment |
| Street lighting | P1 the named lighting change (add, upgrade, dim) |
| Tree management | P1 the tree ordinance change; P2 the named removal; P3 the planting program |
| Climate sustainability | P1 adopt the plan or goal; P2 the binding rule; P3 the funding |
| Parking issues | P1 fees or meters; P2 residential permits; P3 parking minimums; P4 enforcement. No topic-level reading |
| Public libraries | P1 increase or maintain library funding, hours or services (a cut is against P1); P2 the named collection or program access decision. Patron details excluded |
| Children, youth, childcare | P1 fund or continue the named program; P2 discontinue the named program |

## C4. Descriptive only (28 themes)

No directional reading. Each page shows counts, quoted passages and, where a concrete action is identifiable, that
action ("procurement approved", "hearing continued"). The theme is never shown as a side.

Local governance · Language matters · Insurance discussions · Data analysis · Food and dining · Grant funding ·
Equipment maintenance/replacement · Non-profit fundraising · Color references · Bidding process · Training and
certification · Financial audit · Property ownership · Roof, stairs, siding · Building construction · Contract
negotiations · Permit processes · Planning process · Vehicles and transportation · Safety and security · Police
matters · Boating and beaches

**Descriptive, with extra privacy screening of passages and snippets:**
- Job applications: no applicant material.
- Legal matters: no confidential or identifying case material.
- Education, schools, students: no student cases.
- Healthcare issues: no patient histories.
- **Racial issues** and **Religion, prayer, church:** no reading of any kind. A related action is described by what it
  is: "approve the language-access budget" is a budget action, and "the church's setback variance" is a land-use
  decision. Nobody's identity or faith is inferred.

---

# Part D: the six existing readings

These were read under the v1 design. **All six are re-read under v4, and their episode boundaries are logged,** before new readings are published next to them.

| Topic | Change under v4 |
|---|---|
| Guns | Split into propositions: the gun measure itself, and siting of ranges, shops or shows. Violence-interruption programs go to Violent crime. |
| Short-term rentals | Remove the automatic "neighbors against, owners for" cues. P1 the named permit; P2 tighter operating rules; P3 a moratorium or cap. A host presenting their own application is excluded from public comment. "The guests left trash" is `no_stance`. |
| Pickleball | P1 build or convert courts (named site); P2 operating limits (hours, lights). "Build them at the community center instead" is read against the site, not pickleball. |
| License plate readers | P1 procurement, renewal or expansion; P2 data retention or sharing limits; P3 removal. |
| Water fluoridation | Keep the five positions, but add **P2: refer the question to voters**. "Let the voters decide" no longer reads as support. |
| Data centers | Add P2, the siting proposition: "allow in the industrial district, deny this project" keeps both positions. Add P3: require water or power mitigation, or industrial utility rates, for the project (ratepayer impact is often the main debate). Conditional support ("only with water mitigation") is for P1 and for P3, under the conditional-support rule (1.2). |

---

# Questions for this review

1. **The paid full-meeting analysis (1.8).** Is using it for item names, item splits and outcome cross-checks, but not
   as an answer key or for public stance, the right line?
2. **The public-comment gate (3.5).** Is "written passages plus either 15 minutes tallies or a 20-reading owner spot
   check" strict enough, or too strict to ever publish public comment for small topics?
3. **Episode cues (1.4).** Any common boundary phrases still missing?
4. **Anything else** that would make a resident, a reporter or a council member dispute a published reading.

---

# Appendix: review points and what we did

## Serving the readings to the maps (#2016)

The topic story maps used to colour places only from `topic_meeting_lean` (the v1 reading, five topics). A topic with
any row in `proposition_meeting_reading` now reads the v4 readings instead; every other topic keeps the v1 path
unchanged. The rules live in one module, `api/topic_readings.py`, so the meeting list, the state map and the county map
agree. Endpoints: `GET /api/topics/{id}/meetings`, `/state-map` and `/places` take `side=public|council|all`
(default `public`; an unknown value is a 422).

**One proposition at a time.** A topic's propositions point in opposite directions (`bike-lanes.p1-add-lane` vs
`p2-remove-lane`: "for" the second is against bike lanes), so nothing is merged across them. Every stance, count and
gate is scoped to one `proposition_slug`. The three endpoints take `proposition=<full slug>`; the default is the topic's
lowest `pN` slug in `proposition_meeting_reading` (the registry's list when a topic has no rows yet). A slug that is not
one of the topic's propositions is a 422. `state-map` and `places` return `proposition` (the slug in use) and
`propositions` (`[{slug, label}]`, label = the registry's verb phrase, else the slug) for a picker.

**Label to stance, per meeting.** Over the episodes of that proposition read with `enough_evidence` (a reading without
it is ignored, as the publish floor does):

| Side | Axis | for / against / split | silent | not read (`null`) |
|---|---|---|---|---|
| public | `public_presence` | `for_only` = for, `against_only` = against, `both_heard` = split, or `for_only` and `against_only` both present = split | `did_not_speak`, `no_stance` | all `unclear` |
| council | `officials` | same three labels | `no_stance`, `consent_vote`, `procedural_only` | all `unclear` |
| all | both | split if the two disagree or either is split; else whichever has a position; else silent | either is silent | both not read |

The response keeps `public_stance` with `for | against | split | silent`. For a v4 topic the five-position reading and
the vote chip are `null` (the v4 readings carry no such field).

**Side choice.** Public is the public's position, Council is the officials' position, All is either. Counts for
state and places are meetings derived with the mapping above for the chosen side.

**Area colours.** `/places?state=` adds `state_area` and `by_county`, each an area rolled up from
`proposition_area_summary` with `area_level` (`county` | `state`), `area_id` (county geoid or state code), the axis it
was read on, the meeting counts (for, against, split, silent), `publishable` and `publish_reason`. `/state-map`
carries `area_level: "state"`, `publishable` and `publish_reason` per state. Each area row is the requested
proposition's own row, never a best-of across propositions. For side `all` an area has two rows (public_presence and
officials) for that proposition: it shows one, the publishable axis, else the one that meets the floor, else the one with
the most evidence (the `axis` field says which); county counts cannot be merged across axes without double counting.
`publishable` for `all` is true when either axis is.

**Gating.** Colour a place, county or state only where `publishable` is true (at least 5 meetings with enough
evidence AND validation passed) for the side's axis; for `all`, either axis. Where it is not, the real counts are still
returned with `publishable: false` and a reason:

| `publish_reason` | Meaning | Map label |
|---|---|---|
| `below_floor` | fewer than 5 meetings with enough evidence | "talked about it" (the silent shade) |
| `not_validated` | floor met, the known-answer check has not passed (today `officials`) | "not checked yet" |
| `no_reading` | no summary row for the area (or the summary is not served) | no colour |

`publishable` is `null` for a topic on the v1 reading (no gate). Nothing is estimated or invented.

**Which side a publishable area shows** (`readingFill` in `web_app/src/components/home/readingKey.ts`; the national, state and county maps share it):

| Meetings with a position (for + against + both sides) | Fill |
|---|---|
| 0 or 1 | plum: talked about it, no position heard |
| 2 to 4, **all** on one side | that side, **light** (`readingThin`): "Leans for" / "Leans against" in the key |
| 2 to 4, any opposition or both sides heard | plum |
| 5 or more, one side holding more than half | that side, full colour |
| 5 or more, no side holding more than half | plum |

*Added 2026-12-06 (#2070, owner).* The public takes a side in only 3–7% of the meetings read: guns 125 of 3,982, homelessness 393 of 10,631. So with only the 5-meeting rule most states were plum even where every position heard was on one side. The light tier needs every meeting with a position on the same side, so 2 for and 1 against stays plum. That was the Alabama homelessness case on 2026-12-05.

**Question picker (#2080, 2026-12-06).** Each topic map shows a **Question:** menu next to Compare, listing the topic's propositions (`propositions[].label` from `/state-map`), and sets `?proposition=`. The key's for/against entries name the question ("Against: clear or close a specific encampment"). Every map's subtitle starts with the question ("Teal = for, red = against: Clear or close a specific encampment"), and the title, caption and legend take their words from the shown question's label (`questionPositions`), the default first question included (owner, 2026-12-06: "it needs to be more obvious the question they are for or against in title or subtitle with conclusion on all maps"). The topic-wide strong verbs ("hates", "loves") are dropped, because red means against *that* question and a topic's questions point different ways: against a camping ban is not against shelter beds. Most opposition is on questions other than the first. For homelessness, the first question has 311 meetings for and 70 against. Camping rules have 101 for and 147 against, and clearing encampments 94 for and 138 against.

**Captions read the same counts (#2016).** `GET /api/topics/{topic}/caption-facts` and `/positions` take the same `side` and
`proposition` and, for a topic with v4 readings, count meetings per stance with the mapping above for that one
proposition (`reading: "v4"`; the caption fields keep their names: `public_for_meetings`, `public_against_meetings`,
`public_split_meetings`, `public_silent_meetings`, and `official_*` from the officials axis). In `/positions`, for maps to
`mostly_supportive`, split to `mixed`, against to `mostly_opposed`, silent to `did_not_speak`. Only readings with a
jurisdiction count, the same rule as the place and area summaries, so the caption, the state map and the area panel
agree. `lean_meetings` is meetings with a stance (enough evidence); the area summary's `meetings_read` also counts
unclear and thin readings. Data centers keep their own marts.

## The default question is the most contested one (#2101, 2026-12-06)

> 2026-12-08 (#2592): where every question of a topic has a colour direction, the default is now **All questions**
> (`proposition=all`, merged by colour); the most contested pick below applies only to the other topics. See
> [Map colour rule](./map-colour-rule.md#all-questions-merged-by-colour-2592-2026-12-08).

With no `?proposition=`, the v4 topic endpoints (meetings, state map, county map, divergence, caption facts) open on the
most contested proposition **for the scope of the request**, not on p1. Homelessness p1 ("keep existing shelters") is
supported nearly everywhere, so a p1 map is green everywhere and hides the fight.

- **Scope:** the nation (`area_level = 'nation'`) with no `state`; a state (`area_level = 'state'`, `area_id` = the state
  code) with `state`; a town (`proposition_place_summary`) with `state` and `city`; a county (`area_level = 'county'`).
  Both come from the `public` views `proposition_area_summary` and `proposition_place_summary`.
- **Only publishable rows** (`publishable` = floor met and validation passed) are candidates, so a map never opens on a
  question it would then gate blank.
- **Score**, on the `public_presence` axis: for = `for_only + both_heard`, against = `against_only + both_heard`; only
  propositions with for + against >= 5 positioned meetings; contested = `least(for, against) / (for + against)`. The max
  wins; ties go to more positioned meetings, then registry order (lowest pN).
- **Fallback:** no candidate, or the best has no for or no against side, gives p1 with `contested: false`. The map then
  says "Nothing contested here yet" beside the Question menu.
- **Unreadable summary:** p1 with `default_reason: unavailable`. This is not reported as "nothing contested".
- **One question per page:** a page asks `GET /api/topics/{id}/default-proposition?state=&city=` once for its own scope,
  then sends that slug as `proposition=` to its state map, divergence, county map, caption and meetings requests. Those
  requests are scoped differently (the state map is national, the county map is per state, the caption is per town), so
  letting each pick for itself would mix three questions on one page. Links carry only a question the reader chose; a
  default is re-picked for the next page's scope.
- **Response:** `proposition`, `default_reason` (`most_contested` | `fallback_p1` | `explicit` | `unavailable`), `contested` and
  `contested_counts` (`{for, against}` or null). An explicit `?proposition=` always wins (`explicit`; no pick is made).
- **One pick per request** (`api/topic_readings.py`, `resolve_proposition`), cached for five minutes per scope (at most 512 scopes; town scopes come from `?city=`), so every
  endpoint agrees for the same scope. The legend and caption already name the chosen question (`propositionLabel` in
  `useTopicReading.tsx`), so no bare "Spoke for" appears.

### Colour first at the nation and a state (#2123, 2026-12-06)

The owner asked for "red and green at national and state level". The meeting-sum contested score of #2101 often picked
a question that left the map grey, because few states have five positioned meetings and those that do split evenly. The
nation and a state now pick the question whose **map shows the most colour**:

- An area (a state on the national map, a place on a state's county map) is coloured when it has at least 2 positioned
  public meetings (the light "leans" tint starts at 2) and more than half of them on one side. Only publishable rows count.
- Score: `teal + red + 2 × min(teal, red)`, so a question that shows both sides beats a slightly larger one-sided one.
  Ties go to the #2101 contested score, then registry order. With no coloured area the default is p1 (`fallback_p1`).
- `default_reason` is `most_coloured`. `contested` is true only when both colours appear. `contested_counts` is
  `{for, against}` areas, with `count_unit: "areas"`. A town or county keeps the #2101 score (`count_unit: "meetings"`).
- **The Compare menu now defaults to Public comments.** With officials counted, almost every state reads "for"
  (officials mostly vote for what they bring forward), so All comments painted the map green. Disagreement shows up in
  public comment. All comments, Voting officials and Divergence stay one click away.

Measured 2026-12-06 (states green / red on public comment): homelessness p4 clear encampment 6 / 9; short-term rentals
p2 operating rules 13 / 4; parks p1 approve funding 9 / 4; traffic safety p1 install measure 32 / 1; bike lanes p1 add
lane 24 / 1. Traffic safety and bike lanes stay mostly green because almost no one speaks against them. That is the
record, not a gap to fill.

## Third review (of v3)

| Point | Rating | v4 |
|---|---|---|
| Expand the staff-summary negatives with first-person-plural and indirect paraphrases | must fix | Added to the test passages (3.1). |
| Test A1 P3 vs P4 independence, and immigration welcoming vs 287(g) | must fix | Added to the test passages (3.1). Sweep-vs-ordinance instruction added to the A1 P4 prompt. |
| Precise presence breakdown instead of "was heard"; show why balance is unavailable | should fix | 1.2, 3.8. |
| Expand episode cues; explicit item numbers as hard boundaries; log truncation | should fix | 1.4. |
| Tiered role inference where `>>` marks exist | optional | 1.2. |
| Mid-sentence or mid-vote episodes are `unclear` | optional | 1.4. |
| Extra gate for public-comment headlines (15 tallies or owner spot check) | should fix | 3.5. |
| Auto re-run after 3 or more confirmed corrections | should fix | 3.10. |
| Disclose validation coverage; methods note on minutes vs model | should fix | 3.8. |
| Location objections for traffic safety | should fix | A2 P4 added. |
| Keep-the-lane test; more-treatment test; data-center conditional mitigation | should fix | Test passages (3.1); Part D. |
| Swimming pools phrased as the operative action | must fix | C2. |

## Second review (of v2)

| Point | Rating | v3 |
|---|---|---|
| Speaker repetition inflates "most of the public comment" | must fix | Presence labels by default. "Most" only where turns are separable (1.2, 1.7). |
| Staff summaries of public input read as public comment | must fix | New rule (1.2), with test passages (3.1). |
| 3-chunk cap misses long hearings | should fix | Whole episode up to 12 chunks, full public hearings (1.4). |
| Consent votes shown as officials' support | should fix | `consent_vote` label (1.3). |
| Double-barreled propositions (homelessness continue/expand; drug enforcement "more or less"; SROs; cameras with no verb; libraries) | must fix | Split or given fixed verbs (A1, B1, B2, B3, C3). |
| Asymmetric wording (immigration, swimming pools) | should fix | Two opposite-verb propositions for immigration; headlines use the item's verb (B2, C2, 1.7). |
| Missing propositions: encampment sweeps, pet-store or breeding bans, data-center utility impact | optional | Added (A1 P4, B2 P4, Part D). |
| Speaker boundaries from `>>` marks and chair cues | should fix | Adopted where present: about 75% of our own YouTube fetches, none of the LocalView archive (1.4). |
| Multi-item suppression hides too much | should fix | Episodes split at vote boundaries. Suppressed only within one unseparated block (1.4). |
| Read the opening agenda | optional | Adopted (1.4). |
| 25 meetings too few for a 5% false-directional bar | must fix | No manual coding is available, so the sample is written passages: at least 25 directional and 20 negatives per proposition, with at most 1 false directional among the negatives (3.1, 3.5). |
| Separate bars per axis | must fix | Adopted (section 3). |
| Minimum 5-meeting floor | should fix | Adopted (3.7). |
| Calibrate the threshold | optional | Adopted (3.6). |

## First review (of v1)

- **Unit of judgment:** sections 1.1 and 1.4.
- **Separate disagreement, neutrality, silence and missing evidence:** section 1.2. Abstention below a calibrated
  threshold: 3.6.
- **Read through the disposition:** sections 1.4 and 1.5.
- **Attribute stance by role and actual vote:** sections 1.2 and 1.3.
- **Privacy at selection and display:** section 1.6.
- **Reasons do not establish position:** section 1.2, with paired tests in section 3.
- **Visible denominator:** section 3.8.
- **Per-topic findings:** folded into Parts A to D. The reviewer's counterexamples are test passages.
- **Speaker counting:** partly feasible (section 2).
