---
title: Votes found in transcripts
description: How llm.votes.extract_votes finds the votes spoken in meeting transcripts without AI, what each field means, and where it falls short.
---

# Votes found in transcripts

Full AI analysis tracks decisions for about 3% of government meetings. Most meetings still contain spoken vote
language ("all in favor", "the motion carries", "roll call"). `llm.votes.extract_votes` reads those words and writes one
row per vote. It is deterministic: **no AI, no network, no guessing** (issue #1999).

## What it finds

For each government meeting transcript (LocalView rows unless the channel is junk, or a channel classified as a
government's and not junk; the same rule as `llm.typesafe.screen_propositions`) it finds each vote from:

- a **vote call**: "all in favor", "any opposed", "roll call", "call the question" (`_VOTE_CALL` in `llm.typesafe.episodes`);
- a **result**: "the motion carries", "motion failed", "the ayes have it", "passes unanimously".

- a **roll answered one by one** (`votes-v3`, #5821): "Voting, Mr. P. Yes. Yes. No. … Petition is approved". Three to 15
  answers, with nothing between them but names after a title and caption marks, then the result. Each answer was heard, so
  the count stands even when a petition with more yes votes than no failed: some boards need more than a majority.

A call and the result spoken after it are one vote, not two. Votes are numbered 1..n by position in the transcript.
The transcript is read DB-first (`segments`, then `caption_text_timed`, then `raw_text`).

## Fields

Table `bronze.bronze_meeting_vote`, primary key `(video_id, vote_no)`. Served as `public.meeting_vote` (dbt staging
`stg_votes__meeting_vote`, mart `meeting_vote`, key `meeting_vote_id` = `md5(video_id || '|' || vote_no)`), with
`jurisdiction_id` (foreign key to `jurisdictions`), `state_code`, `state`, `jurisdiction_name`, `event_date` and a
`video_url`.

| Field | Meaning |
| --- | --- |
| `motion_text` | Verbatim nearest preceding motion ("I move...", "motion to...", or the text before "so moved"), at most 600 characters. Null when none. |
| `result` | `carried`, `failed` or `not_stated`. Set only by a strict phrase; both phrases in one vote means `not_stated`. |
| `ayes`, `nays`, `abstentions` | Only from a spoken tally ("5-2", "five to two", "4 ayes 1 nay") or a roll call that counts reliably. Null otherwise. |
| `unanimous` | True only when "unanimous" is said. Never inferred from "5-0". |
| `no_opposition` | True only when the chair asked for opposition ("any opposed", "opposed say nay", "any objections") and then said "hearing none", "seeing none" or "none", or went to "motion carries" with no nay heard. False when a nay is heard first. Null otherwise; never from silence alone (#3311). |
| `call_text` | Verbatim call and result words, at most 400 characters. |
| `passage` | Verbatim window around the vote, at most 1,500 characters. |
| `start_seconds` | Seconds into the video when the captions are timed, else null. |
| `video_url` | YouTube link that jumps to the vote (`&t=<seconds>s`) when `start_seconds` is known. |
| `extractor_version` | `votes-v3` (#5821: a roll answered one by one after "voting"), `votes-v2` (#3311: spoken result tallies such as "approved five to two", roll calls opened as "call roll", `no_opposition`). |

Privacy: the episode pre-screen (`llm.typesafe.episodes._privacy_reasons`: case numbers, street addresses, a child at
a school) runs on every kept text. A flagged motion is dropped, a flagged passage falls back to the call words, and a
vote whose call words are flagged is dropped. Speakers are never named or tagged.

## Limits

- **Garbled captions.** Auto captions mishear and run sentences together ("all in favor say I"). The text is kept
  verbatim, so a motion can read oddly.
- **Results are often not said.** A chair may move on without "carries". Those votes are `not_stated`, never guessed.
- **Tallies are rare.** Most voice votes are never counted aloud, so `ayes`/`nays` are mostly null.
- **Roll calls.** Counted only when 3 to 15 aye/nay voices follow the roll call and the count agrees with the result;
  otherwise null. Names are not kept.
- **A bare ratio is not a tally.** "3 to 5 minutes" is ignored, and "8 to 8" with no result is ignored unless "vote"
  just precedes it. A tally that contradicts the result said is dropped.
- **Votes can be missed or merged.** Consent agendas voted in one breath are one vote; a vote whose words the captions
  lost is not found.
- A re-run upserts a video's rows. If it finds fewer votes, the older higher-numbered rows stay in bronze but are
  hidden by staging, which keeps only each video's latest `extracted_at`.

## How to run

```bash
python -m llm.votes.extract_votes --state AL --limit 200 --dry-run   # print what would be written
python -m llm.votes.extract_votes --state AL --limit 200             # write bronze.bronze_meeting_vote
python -m llm.votes.extract_votes --video-id VIDEO_ID                # one meeting
cd dbt_project && dbt build --select stg_votes__meeting_vote meeting_vote
```

`--database-url` overrides `DATABASE_URL`. Tests: `packages/llm/tests/test_extract_votes.py`.

## How the site uses rule votes

The question-readings API (`/api/topics/{topic}/question-readings`, #3311) matches each vote our paid-model read found
(`meeting_reading_vote`) to the rule vote extracted from the transcript (`public.meeting_vote`):

- **Match window.** Same `video_id`, and the rule vote's `start_seconds` within 120 seconds of the read's; if several
  fall in the window the nearest wins. A read with no rule vote that close keeps its own values (no wider search). The
  match is done in SQL (`LEFT JOIN LATERAL ... ORDER BY abs(start difference) LIMIT 1`), so the area's split and
  unanimous counts use the same rule.
- **Tally precedence.** A spoken tally (the rule vote has both `ayes` and `nays`, counting at least as many voters as
  the read's tally) wins: it is served as `ayes` / `nays`
  with `tally_source` `transcript`, and the read's own counts are kept as `read_ayes` / `read_nays` where they differ,
  for audit. Otherwise the read's tally is served (`reading`); Open Publica votes keep their own counts
  (`openpublica`) and are never overridden; a vote with no tally has `tally_source` null. A rule tally with fewer
  voters than the read's never wins: captions can miss an answer, and the rule-suspension roll call just before an
  item's own vote can fall in the window (eNWbpVhnGDk: rule 3–0 at 6041 s, read 4–0 at 6133 s keeps 4–0).
- **Voice votes.** A rule vote with `no_opposition` and no spoken tally is served as `voice_vote_no_opposition: true`
  with no numbers. It counts as unanimous in `votes_unanimous` and never as split. The vote card says "Voice vote: no
  one opposed" instead of "Tally not recorded".
- **Without the table.** A serving copy with no `public.meeting_vote` falls back to the reads' own tallies.
