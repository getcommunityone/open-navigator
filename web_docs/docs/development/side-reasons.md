---
id: side-reasons
title: Side reasons
description: Why people were for or against a question at a meeting, tagged from their stored speech against a fixed reason list per question, and how the map shows it (#3566).
sidebar_label: Side reasons
---

# Side reasons (#3566)

The topic maps say how many residents spoke for and against a question. Side reasons say **why**: "Why people were
against: records everyone, not just suspects (8 people) · no public vote or oversight (6 people)". Each reason comes from a
fixed list written for that question and side, and a short text-only Claude call tags each speaker's stored speech with at
most two reasons from that list.

Design and owner decisions: the design note of 14 December 2026 (the curated list per question won over open clustering
and over policy frames alone). The owner decided, on 14 December 2026:

- **Red for against, green for for** ("meaningful red and green"). See [Map colour rule](map-colour-rule.md).
- **Applicants and their agents get their own line** ("The applicant said: ..."), never counted as residents.
- **`gold.canonical_argument` stays as it is** for now.
- Not decided, so not built: showing what supporters said in other states when one side is thin.

**For / Against cards (#3595, 14 December 2026).** Following [Frame analysis](frame-analysis.md), each tag also carries
the speaker's **cause** (step 2 of a frame) and **moral evaluation** (step 3), and the map shows each reason as a card
led by the group's moral judgment in plain words instead of a list of long quotes. The topic's problem statement
(step 1) sits above the cards.

## One reason list

There is one reason list for the whole site. The meeting digest (#3556) uses the same list, not a second one.

| Table | Grain | Key | What it holds |
|---|---|---|---|
| seed `reason_family` | one row per family | `family_slug` | 12 cross-topic families (cost and taxes, health and safety, privacy and rights, process and transparency, ...), each linked to a Boydstun frame in `policy_frame` |
| seed `question_reason` → `topic_question_reason` | one row per question, side and reason | `reason_id` = `<proposition_slug>:<side>:<reason_slug>` | the label (six words or fewer, neutral wording), include and exclude rules, an example quote, display order, `list_version`, `added_on`, `retired_on`, `replaced_by_id` |
| `bronze.bronze_meeting_side_reason` | one row per tagging of a side | (`meeting_reading_side_id`, `classifier_version`, `list_version`, `tagged_at`) | the classifier's checked answer as `tag` jsonb, cost and source file |
| `meeting_reading_side_reason` | one row per side and rank (at most 2) | (`meeting_reading_side_id`, `reason_rank`) | `reason_kind` (reason, other, no_reason_given, off_topic), `reason_id`, `evidence_quote` (gold only), `evidence_quote_served`, `evidence_start_seconds`, `speaker_check`, (#3595) the side's `cause` and `moral_evaluation`, and (#6027) verified `representing_organization`, `representative_role`, `org_evidence_quote` (gold only), `org_evidence_quote_served`, and deterministic `master_org_id` |
| `intermediate.int_topic_place_reason_speaker` (view) | one row per side, rank and map level | (`meeting_reading_side_id`, `reason_rank`, `place_level`) | each tag placed nationally, in its state and its county, with voice, `reason_key`, `decision_context` (#5982: `'vote'` vs `'discussion'`), (#6027) unique roster-confirmed official `person_id`, and non-official `representing_organization`, `representative_role`, `master_org_id` (from side reasons or `meeting_speaker_capacity`), shared by the two tables below |
| `topic_place_reason` | one row per question, place, `decision_context`, side, voice and reason (one card) | md5 of those | distinct speakers and meetings, one example quote with its speaker and video; (#3595) the card's `moral_evaluation` and `cause`, `card_side_id`, `policy_frame_id`, `everyday_frame`; (#5982) `decision_context` |
| `topic_place_reason_person` (#3595) | one row per card, meeting and speaker | md5(`topic_place_reason_id`, `video_id`, `speaker_label`) | the people behind a card: `person_rank`, `speaker_display` ("First L." or null), place, their own served quote and second, their own cause and moral evaluation, (#5982) `decision_context`, and (#6027) unique roster-confirmed official `person_id` plus stated non-official `representing_organization`, `representative_role`, and `master_org_id` |

Foreign keys: `topic_question_reason.proposition_slug` → `topic_question` (now unique), `family_slug` →
`reason_family`, `replaced_by_id` → `topic_question_reason` (added by a post-hook, because a self reference in a dbt
constraint makes a cycle); `meeting_reading_side_reason` → `meeting_reading_side` and → `topic_question_reason`;
`topic_place_reason` → `topic_question_reason` and its example and card sides → `meeting_reading_side`;
`topic_place_reason_person` → `topic_place_reason` and → `meeting_reading_side`. `topic_question_reason` also carries
its family's frame (#3595): `policy_frame_id` → `policy_frame` (which now has a primary key) and `everyday_frame`, the
frame's plain name from `policy_frame.everyday_label`.

**Changing a list.** Add rows; never rename a `reason_slug`. Retire a reason with `retired_on` and point `replaced_by_id`
at the one that takes its place, then raise `list_version`. Pass 2 never sees reason codes, so changing a list never
means re-reading a meeting: only the cheap text tagging runs again.

The first list (version 1) covers all 23 Pass 2 questions. The nine where the public argued both ways (data center
siting and approval, plate reader cameras, short-term rental restrictions and permits, shelter sites, tax abatements,
job project sites and traffic lanes) have curated lists with include and exclude rules and example quotes, written from
speeches across states. The other 14 keep the meeting digest's starter reasons (#3556), moved into the same file with a
family and their one-line description as the include rule; they have no exclude rules or examples yet. The digest's
old `argument_reason.csv` is no longer read and its seed is disabled.

## Tagging

`python -m llm.claude.side_reasons` (`packages/llm/src/llm/claude/side_reasons.py`, `side-reasons-v3` since #6027,
Haiku `claude-haiku-5-5`):

- reads the public and official side rows of `public.meeting_reading_side` (`--speaker-groups`, default `public,official`, #5967) and that speaker's stored turns in
  `public.meeting_reading_turn`. It never reads audio and never re-judges the side. Officials stay strictly in `voice = 'official'`, residents in `'resident'`, and applicants in `'applicant'`, with zero cross-contamination; `topic_question.question_kind` distinguishes `'general'` topic questions from specific `'decision'` items (permits, named projects, siting, and tax breaks);
- sends the question, the side's reason list with its include and exclude rules, and up to 2,500 characters of the
  speaker's speech, with the list part cached;
- checks every answer: a reason slug not on that question and side's list becomes `other` and is reported; an evidence
  quote that isn't found word for word in the speech is dropped; at most two reasons; `no_reason_given` and
  `off_topic` only when no reason was given;
- (#3595) in the same call asks for the speaker's `cause` (what they say causes the problem, or what the policy will
  cause) and `moral_evaluation` (their judgment, in their direction), one short plain sentence each (at most 20 words),
  null when the speaker gave none. Both are kept only when the main reason's evidence quote passed the word-for-word
  check; otherwise both are dropped and logged. One holding a bracket (a `[name]` mark) is dropped. dbt keeps them only
  when that rank 1 quote is also served;
- (#6027) in the same call asks for `representing_organization`, `representative_role`, and `org_evidence_quote` ONLY
  when the speaker explicitly states on the record they own, operate, represent, or speak on behalf of a specific named
  business (including local businesses such as shops, restaurants, contractors, and local developers), company, vendor,
  chamber of commerce, law firm, nonprofit, or organization. Strictly null for private residents speaking for themselves
  and for sitting officials speaking for the government. Every `org_evidence_quote` is verified verbatim against the
  speaker's turns and checked against `[name]` redactions and `api.content_safety.is_unsafe_speech`. dbt matches
  `representing_organization` deterministically to `mdm_organization` (unique same-state match, else unique national
  match) while keeping the stated local business name even when not yet in `mdm_organization`.
- writes `data/cache/side_reasons/side-reasons-v3-<stamp>.jsonl`, skips sides already tagged with this classifier and
  list version, and stops (exit 2) before the next call would pass `--cap-usd`, reserving the worst case for calls in
  flight;
- `--dry-run` sends nothing: it counts tokens with the free `count_tokens` call and prints the expected and worst-case
  cost.

Then `python -m llm.claude.load_side_reasons` loads the files into bronze (it creates the empty table on the first run),
and dbt builds `stg_meeting_side_reason`, `meeting_reading_side_reason` and `topic_place_reason`.

### Commands

```bash
# Estimate only, nothing sent
python -m llm.claude.side_reasons --check-set --dry-run
python -m llm.claude.side_reasons --all --dry-run

# Pilot on the check set (needs the owner's yes), then score it
python -m llm.claude.side_reasons --check-set --cap-usd 0.15
python -m llm.claude.side_reasons_agreement --tags data/cache/side_reasons/side-reasons-v3-<stamp>.jsonl

# Backfill every public side with a list (needs the owner's yes, and the pilot over the gate)
python -m llm.claude.side_reasons --all --cap-usd 0.80
python -m llm.claude.load_side_reasons
dbt run --select stg_meeting_side_reason meeting_reading_side_reason int_topic_place_reason_speaker topic_place_reason topic_place_reason_person
```

**Cost (14 December 2026, `count_tokens`, nothing sent).** With v2's cause and moral evaluation (#3595) the check set
is 115 sides to tag: about $0.038 expected, $0.126 at worst (283,217 prompt tokens; v1 was $0.032 and $0.119 on
250,557). All public sides with turns are 687: about $0.22 expected, $0.74 at worst (1,628,238 prompt tokens; v1 was
$0.18 and $0.70). The expected cost now assumes 170 output tokens per side (v1: 120). Claude credit, no real money.
Nothing was tagged under v1, so nothing is paid twice.

## Check set and the agreement gate

`packages/llm/src/llm/claude/side_reasons_check_set.tsv` holds 120 hand-labelled sides from the prototype (gold kind,
main reason, second reason, speaker check, the quote the label was read from and who labelled it). There is room for 30
more per question; add rows labelled from the speech, never from the model's answer. The 120 rows cover the curated
questions only, so the 14 starter-list questions need their own rows before their reasons are trusted.

`python -m llm.claude.side_reasons_agreement` scores a tagging run against it on the **main reason**. Nothing is served
until agreement is **85% or more** over at least 50 scored rows. Rows labelled `no_reason_given` from the short quote
alone are left out of the gate and reported, because the speech often gives the reason the quote cut off.

## What the API returns

`GET /api/topics/{topic}/question-readings?question=<slug>` adds, for the scope and for each state or county area:

- `reasons[]`: `side`, `reason_id`, `label`, `family`, `speakers`, `meetings`, `quote`, `speaker_display`, `video_id`, `video_url`,
  `start_seconds`, `voice` (`resident`, `applicant`, or `official`, #5967), `decision_context` (`'vote'` when the meeting has a recorded vote on the topic in `meeting_reading_vote` excluding `no_vote`/`unclear`, else `'discussion'`, #5982), up to 8 per `(decision_context, side, voice)`, ordered by speakers. One quote per reason, chosen
  so each side gets its own speakers' words;
- `question_kind` (#5967): `'general'` for general topic questions or `'decision'` for specific project, site, permit, or tax-break decisions (on both `QuestionRef` and `TopicQuestionReadings`; null on older serving copies without the column);
- `no_reason_speakers` `{for, against}`: residents who spoke but gave no reason;
- `other_reason_speakers` `{for, against}`: residents whose reason isn't on the list yet (added 14 December 2026);
- `reason_list_version`: null when the question has no list or no tags yet, and the UI then shows nothing;
- (#3595) on each reason: `moral_evaluation`, `cause`, `everyday_frame`, `people_count` and `people[]` (`display`,
  `role`, `place`, `quote`, `video_id`, `video_url`, `start_seconds`, and (#6027) nullable `person_id`,
  `representing_organization`, `representative_role`, `master_org_id`; at most 12, the card's own speaker first);
- (#3595) `problem_statement`: the topic's problem statement, or null.

A serving copy published before #3595 still serves the reasons, without the card fields.

Under All questions there are no reasons: a reason belongs to one question.

## What the reader sees

On the topic page's left card and in the Divided county popup, under the for and against counts, as For / Against
cards (#3595, the owner's screenshot of 14 December 2026):

- the topic's **Problem** statement first; in the popup also the **Question**, which the left card already shows;
- **Against** (red) and **For** (green) headings, against first;
- the top 4 reasons per side, each only when 2 or more people gave it, one card each: the small everyday frame tag, the
  group's moral judgment in bold, the cause in smaller text, then "Name · Place · and N others →". The arrow opens the
  people, each with their own checked quote and a Watch video link to the moment. A card with no judgment served shows
  the reason list's words instead, never made-up text; one with no people served shows the plain count ("8 people");
- "N people gave no reason." under each side when unsplit (when sections are split by `decision_context`, the unsplit
  `no_reason_speakers` count stays behind the ⓘ so it is never duplicated across sections);
- the applicant's reasons on their own card, shown by their stated company/organization name when on the record
  (linked to `/organizations/<master_org_id>` on a unique deterministic match; `"The applicant"` when no organization
  was stated, never an individual applicant's name; one speaker is enough);
- sitting officials' reasons on their own card (`"Official"` / `"Officials"` pill, one speaker is enough, #5967), never
  mixed with residents or applicants;
- two separate sections when `decision_context` is served (#5982): **Reasons from votes (decisions)** (meetings with a
  recorded vote on the topic) and **Reasons from general discussion** (meetings without a recorded vote), replacing the
  older slug-based question pill so the split always reflects real votes. Empty sections are omitted;
- behind the ⓘ: how many gave no reason or another reason, the list version, and that counts are speakers per meeting
  (a regular commenter counts once per meeting), not people;
- nothing at all when the place isn't comparable under the [trend measures](trend-measures.md) rule, when the question has
  no list, or when no reason reaches 2 people.

## Privacy

- Only served text is shown: `evidence_quote_served` is set only when the quote is found word for word in the served,
  name-filtered turn and holds no `[name]` mark. The raw quote stays in gold.
- Residents show as "First L." ("A resident" when no name was heard); the applicant shows by their stated
  company/organization name (or "The applicant" when none was stated, never an individual's name); officials are never
  counted as residents — sitting officials appear on their own official cards in their public role (#5967), and public
  sides whose check is `official_or_staff` are left out of resident counts.
- `CLASSIFIER_VERSION` moved from `side-reasons-v2` to `side-reasons-v3` (#6027) because the prompt and JSON schema
  now capture on-the-record `representing_organization`, `representative_role`, and `org_evidence_quote`.
- Uniquely roster-confirmed officials link to `/person/<person_id>` (#6027); non-officials never carry `person_id`.
- Private residents speaking for themselves never have an employer or workplace inferred. An organization is attached
  only from a speaker's own on-the-record statement backed by a served verbatim quote (or `capacity-v2` first-person
  turn rule). Stated local business names are preserved even when unmatched in `mdm_organization`, and link to
  `/organizations/<master_org_id>` only on a unique deterministic match.
- A card's moral judgment and cause are a model's plain-words summary of one speaker, written in their direction and
  kept only beside a quote checked word for word; every person listed under a card has their own checked quote.
- The classifier tags what was said. It never infers a speaker's traits, motives or identity, and the prompt says so.

## Not in this change

- **Pass 2 asking for the reason words (pass2-v4)** is its own issue, #3581. The sides pass prompt and its
  `reason_words` field shipped first (see [Meeting reading tables](./meeting-reading-tables.md), "Reason words"), then
  the dbt columns `meeting_reading_side.reason_words` (gold) and `reason_words_served` (public, only inside the served
  quote). The known-answer check on the check set comes next; it needs a paid sides re-read.
- An HDBSCAN pass over "other" that proposes new reasons, reusing `cluster_arguments.py`.
- Showing other states' supporters when one side is thin (not decided).
