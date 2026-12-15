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

## One reason list

There is one reason list for the whole site. The meeting digest (#3556) uses the same list, not a second one.

| Table | Grain | Key | What it holds |
|---|---|---|---|
| seed `reason_family` | one row per family | `family_slug` | 12 cross-topic families (cost and taxes, health and safety, privacy and rights, process and transparency, ...), each linked to a Boydstun frame in `policy_frame` |
| seed `question_reason` → `topic_question_reason` | one row per question, side and reason | `reason_id` = `<proposition_slug>:<side>:<reason_slug>` | the label (six words or fewer, neutral wording), include and exclude rules, an example quote, display order, `list_version`, `added_on`, `retired_on`, `replaced_by_id` |
| `bronze.bronze_meeting_side_reason` | one row per tagging of a side | (`meeting_reading_side_id`, `classifier_version`, `list_version`, `tagged_at`) | the classifier's checked answer as `tag` jsonb, cost and source file |
| `meeting_reading_side_reason` | one row per side and rank (at most 2) | (`meeting_reading_side_id`, `reason_rank`) | `reason_kind` (reason, other, no_reason_given, off_topic), `reason_id`, `evidence_quote` (gold only), `evidence_quote_served`, `evidence_start_seconds`, `speaker_check` |
| `topic_place_reason` | one row per question, place, side, voice and reason | md5 of those | distinct speakers and meetings, one example quote with its speaker and video |

Foreign keys: `topic_question_reason.proposition_slug` → `topic_question` (now unique), `family_slug` →
`reason_family`, `replaced_by_id` → `topic_question_reason` (added by a post-hook, because a self reference in a dbt
constraint makes a cycle); `meeting_reading_side_reason` → `meeting_reading_side` and → `topic_question_reason`;
`topic_place_reason` → `topic_question_reason` and its example side → `meeting_reading_side`.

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

`python -m llm.claude.side_reasons` (`packages/llm/src/llm/claude/side_reasons.py`, `side-reasons-v1`, Haiku
`claude-haiku-5-5`):

- reads the public side rows of `public.meeting_reading_side` and that speaker's stored turns in
  `public.meeting_reading_turn`. It never reads audio and never re-judges the side;
- sends the question, the side's reason list with its include and exclude rules, and up to 2,500 characters of the
  speaker's speech, with the list part cached;
- checks every answer: a reason slug not on that question and side's list becomes `other` and is reported; an evidence
  quote that isn't found word for word in the speech is dropped; at most two reasons; `no_reason_given` and
  `off_topic` only when no reason was given;
- writes `data/cache/side_reasons/side-reasons-v1-<stamp>.jsonl`, skips sides already tagged with this classifier and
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
python -m llm.claude.side_reasons_agreement --tags data/cache/side_reasons/side-reasons-v1-<stamp>.jsonl

# Backfill every public side with a list (needs the owner's yes, and the pilot over the gate)
python -m llm.claude.side_reasons --all --cap-usd 0.75
python -m llm.claude.load_side_reasons
dbt run --select stg_meeting_side_reason meeting_reading_side_reason topic_place_reason
```

**Cost (14 December 2026, `count_tokens`, nothing sent).** The check set is 116 sides, 115 to tag: about $0.03
expected, $0.12 at worst. All public sides are 696, of which 687 have turns to tag (9 have none served): about $0.18
expected, $0.70 at worst. Claude credit, no real money.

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
  `start_seconds`, `voice` (resident or applicant), up to 8 per side, ordered by speakers. One quote per reason, chosen
  so each side gets its own speakers' words;
- `no_reason_speakers` `{for, against}`: residents who spoke but gave no reason;
- `other_reason_speakers` `{for, against}`: residents whose reason isn't on the list yet (added 14 December 2026);
- `reason_list_version`: null when the question has no list or no tags yet, and the UI then shows nothing.

Under All questions there are no reasons: a reason belongs to one question.

## What the reader sees

On the topic page's left card and in the Divided county popup, under the for and against counts:

- **Why people were against** (red swatch) and **Why people were for** (green swatch), against first;
- the top 4 reasons per side, each only when 2 or more people gave it, with the plain count ("8 people"), one short quote,
  the speaker as "First L." and a Watch video link to the moment;
- the applicant's reasons on their own line, "The applicant said: ..." (one speaker is enough, since the applicant is
  usually one party);
- behind the ⓘ: how many gave no reason or another reason, the list version, and that counts are speakers per meeting
  (a regular commenter counts once per meeting), not people;
- nothing at all when the place isn't comparable under the [trend measures](trend-measures.md) rule, when the question has
  no list, or when no reason reaches 2 people.

## Privacy

- Only served text is shown: `evidence_quote_served` is set only when the quote is found word for word in the served,
  name-filtered turn and holds no `[name]` mark. The raw quote stays in gold.
- Residents show as "First L."; officials and staff are not counted as residents and are left out of the counts.
- The classifier tags what was said. It never infers a speaker's traits, motives or identity, and the prompt says so.

## Not in this change

- **Pass 2 asking for the reason words (pass2-v4)** is its own issue (linked from #3566): it changes the Pass 2 prompt
  and output schema, so it gets its own version and check.
- An HDBSCAN pass over "other" that proposes new reasons, reusing `cluster_arguments.py`.
- Showing other states' supporters when one side is thin (not decided).
