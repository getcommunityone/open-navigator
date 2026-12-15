---
title: Side-or-vote scorer before the paid read
description: A free score, from the transcripts we already hold, of how likely a meeting is to have a public side or a yes/no vote on a Tier 1 topic. Method, calibration on the 271 read meetings, and the Alabama 2023-2025 forecast.
---

# Side-or-vote scorer before the paid read

Issue: [#3203](https://github.com/getcommunityone/open-navigator/issues/3203). Follow-up:
[#3212](https://github.com/getcommunityone/open-navigator/issues/3212) (re-aim the Haiku screen; needs the owner's yes).
Measured 11 December 2026 on the local warehouse. No paid call was made.

## Why

The paid two-pass read (`python -m llm.gemini.audio_extract batch`, about $0.10 a meeting) read 271 meetings
(Alabama 2026 and the pilot). In 158 of them (58%) it found nothing for the map: no member of the public took a
side and officials took no vote on a topic. The free gate (#3139) and the Haiku caption screen (#3142) ask whether a
meeting is *substantive* about a topic. The owner's question is different: is it likely to have a public side or a
vote?

## What counts as a hit

- **Public side:** a `public.meeting_reading_side` row with `speaker_group = 'public'` on a Tier 1 topic.
- **Yes/no vote:** a `public.meeting_reading_vote` row with `topic_id` set and a recorded outcome, `result` or
  `derived_outcome` = `passed` or `failed` (owner, 11 December). Continued, tabled, withdrawn, unclear and no-vote
  rows don't count. The looser count (any vote row on a topic) is shown beside it.
- **Either:** a public side or a yes/no vote. Topic ids map to the seven Tier 1 topics; local taxation (100132) counts
  under jobs and workforce, where the read files tax abatements.

| Read meetings (271) | Strict (yes/no vote) | Loose (any topic vote row) |
| --- | ---: | ---: |
| A public side | 47 | 47 |
| A vote | 77 | 86 |
| Either | 106 | 113 |
| Nothing for the map | 165 | 158 |

## Method

`python -m llm.claude.side_vote_score` (`packages/llm/src/llm/claude/side_vote_score.py`, version `side-vote-v1`).

1. **Transcript, DB-first, read-only.** The timed caption cues `llm.claude.topic_screen.load_cues` reads
   (`bronze.bronze_event_youtube_transcript.segments`), else that table's `raw_text` (LocalView), else the longest
   `gold.event_documents` transcript (OpenPublica). The text is normalized (lower case, no punctuation).
2. **Topic phrases.** The keyword linker's own phrases (`gold.civicsearch_topic.keyword_stats`), over every topic id
   the free gate files under each Tier 1 topic.
3. **Signals per (meeting, topic),** counted in a window from 300 words before to 900 words after each topic phrase
   (about 2 and 6 minutes of speech). The window is in words, so the same rule runs on untimed text.
   - `public_markers`: "public hearing", "public comment", "citizens to be heard", "state your name", "name and
     address", "for the record", "three minutes", "podium", "signed up to speak", "open the hearing"
   - `vote_markers`: "motion", "is there a second", "seconded", "all in favor", "roll call", "aye", "nay",
     "any opposed", "motion carries", "unanimously"
   - `stance_markers`: "oppose", "support", "in favor of", "against", "concerned", "I live", "my neighborhood",
     "please vote", "we urge"
   - `topic_hits`: how many times the topic's phrases occur
   - `agenda_hit`: the topic is named in an agenda or minutes text we hold for the same place (census geoid) and date,
     in `bronze.bronze_meeting_document_text`. Nothing is fetched.
4. **Score.** A weighted sum of `log(1 + count)` per signal plus a base per topic: a logistic regression (L2,
   numpy) on the read meetings, so the score is the log-odds of a hit on that topic. A meeting's score is its best
   topic's, because the read covers the whole meeting.
5. **Cut.** The highest score that keeps 90% of the read meetings with a hit (strict "either").

The fitted weights (multiply `log(1 + count)`):

| Signal | Weight |
| --- | ---: |
| topic_hits | 0.95 |
| agenda_hit (0 or 1) | 0.88 |
| vote_markers | 0.46 |
| public_markers | 0.12 |
| stance_markers | 0.09 |

Topic bases: traffic safety +0.94, data centers +0.47, jobs +0.08, license plate readers −0.18, homelessness −0.31,
short-term rentals −0.43, health care −0.57; intercept −3.40; cut −1.93.

### Calibration hygiene

Meetings are split into 5 folds by a hash of the video id (a meeting's topics stay together). Each fold is scored by
weights fitted on the other four, at a cut chosen from those four folds' own held-out scores (an inner
cross-validation). So neither the weights nor the cut have seen the meetings they decide. The shipped weights are fitted
on all 271; the shipped cut is taken from the 271 held-out scores. Weights fitted on all 271 run slightly larger than
the fold weights, so the shipped cut may read a little more or less than 90% on new meetings. All 271 meetings had
transcript text and at least one candidate topic.

What was tried and not kept: windows of 150/450, 600/1,800 and 1,000/3,000 words (held-out AUC 0.75 to 0.77, no
better than 300/900 at 0.75); meeting-wide marker counts and meeting length (no gain). Topic phrases alone give AUC
0.69, so the markers add some signal, not much.

## Results on the 271 read meetings (held out)

At the cut aimed at 90%, chosen without the test fold. Meeting level: read 195 of 271.

| Label | Meetings with it | Precision | Recall |
| --- | ---: | ---: | ---: |
| Public side | 47 | 0.21 | 0.87 |
| Yes/no vote | 77 | 0.33 | 0.84 |
| Any vote row (loose) | 86 | 0.37 | 0.84 |
| Either (strict) | 106 | 0.46 | 0.85 |
| Either (loose) | 113 | 0.49 | 0.84 |

The issue's split: of the **158 empty reads, the held-out cut skips 58**; of the **113 good reads, it keeps 95**.
The shipped cut, set on the held-out scores of all 271, reads 217: it keeps 102 of 113 good reads (90%) and skips 43
of 158 empty ones.

Per topic (a topic counts as read when its meeting is read), held out. n is the (meeting, topic) pairs; a labelled
pair the scorer never saw (no link, no phrase in the transcript) counts as a miss.

| Topic | n | Side: pos / P / R | Vote: pos / P / R | Either: pos / P / R |
| --- | ---: | --- | --- | --- |
| Data centers | 51 | 12 / 0.24 / 0.83 | 15 / 0.34 / 0.93 | 22 / 0.46 / 0.86 |
| License plate readers | 10 | 0 / — / — | 1 / 0.00 / 0.00 | 1 / 0.00 / 0.00 |
| Short-term rentals | 41 | 6 / 0.19 / 1.00 | 8 / 0.25 / 1.00 | 10 / 0.31 / 1.00 |
| Homelessness and shelters | 81 | 7 / 0.11 / 0.86 | 10 / 0.16 / 0.90 | 16 / 0.26 / 0.88 |
| Traffic safety | 108 | 20 / 0.20 / 0.95 | 28 / 0.26 / 0.89 | 45 / 0.43 / 0.91 |
| Access to health care | 28 | 0 / — / — | 2 / 0.11 / 1.00 | 2 / 0.11 / 1.00 |
| Jobs and workforce | 123 | 4 / 0.02 / 0.50 | 21 / 0.17 / 0.71 | 23 / 0.20 / 0.74 |
| All pairs | 442 | 49 / 0.13 / 0.88 | 85 / 0.22 / 0.86 | 119 / 0.31 / 0.87 |

The trade-off on the held-out scores (cut picked on those same scores, so read it as the shape of the curve):

| Keep this share of hits | Reads of 271 | Hits kept of 106 | Empty reads skipped of 158 |
| ---: | ---: | ---: | ---: |
| 75% | 150 | 80 | 92 |
| 80% | 163 | 85 | 84 |
| 85% | 199 | 91 | 56 |
| 90% | 217 | 96 | 43 |
| 95% | 229 | 101 | 36 |
| 100% | 263 | 106 | 8 |

**Reading:** the captions carry a real but weak signal. At about 90% recall the scorer skips a quarter to a third of
the empty reads. The bigger lever is which topics we pay for (below).

## The Haiku screen, scored for free

268 saved `topic-screen-v1` rows (`data/cache/gemini_audio/al2026-rest-screen.json` and the per-meeting rows of the
calibration run). 207 of them were screened and then read, so only those have labels. The 43 meetings the screen
skipped were never read: its skips can't be measured.

- Meeting level: it said "read" for 204 of the 207. Precision for either (strict) 0.34, recall 1.00: no separation.
- Topic level (its yes per topic): recall 0.96 for either, precision 0.31, against a 0.23 base rate on the same pairs.
  Data centers is the best: precision 0.55, recall 0.89.
- After the free scorer, on the same 207 meetings: the screen removes one more meeting. Scorer alone: precision 0.41,
  recall 0.80; scorer then screen: 0.41, 0.80. At $0.0025 a screen it doesn't pay for itself as asked today.

Re-aiming its prompt at "does the public take a side or do officials vote on the topic?" is
[#3212](https://github.com/getcommunityone/open-navigator/issues/3212), and needs the owner's yes.

### Screen v2: built, not yet run (2026-12-15, #3212)

`topic_screen.PROMPT_VERSION` is now `topic-screen-v2`. For each Tier 1 topic it asks two things instead of "is it
substantive":

- `public_side`: a member of the public asks for or against something on the topic. Officials, staff and an applicant
  presenting its own item are not the public, and a concern with no ask, or staff reporting what residents said, is not
  a side.
- `vote`: the elected officials take a yes/no vote on it. A vote only to table, continue or refer counts.

Each yes still needs a caption quote that code finds, and a topic can have one `public_side` row and one `vote` row. A
yes of any other kind, or with a quote that isn't found, is kept as `unverified`, and the meeting is still read. Rows are
saved as `topic-screen-v2-<model>-row.json`, so a v1 row is never reused for v2. The scorer reads one version at a time
(`--screen-version`, default `topic-screen-v1`). For v2 rows only it adds `meeting_by_kind`, which scores the
screen's `public_side` yes against the side label, its `vote` yes against the vote label, and its read decision against
either. v1 rows also carry a `vote` kind, but it meant something else, so they get none.

**Not run yet.** The first run waits for the owner's yes. It is capped and covers the 271 read meetings, whose labels
are in `public.meeting_reading_side` and `meeting_reading_vote`. v2 stays only if, after the free scorer, it skips more
empty reads than its own cost ($0.0025 a screen against $0.10 a read) at about 90% recall. The result goes here.

```bash
# owner's yes first: a capped v2 screen of the read meetings, then score it beside the free scorer
python -m llm.claude.topic_screen --meetings <json list of the read meetings' video_id, from public.meeting_reading_side> --out data/cache/side_vote_score/screen-v2.json --cap-usd 1.00
python -m llm.claude.side_vote_score calibrate --out-dir data/cache/side_vote_score \
  --screen-dir data/cache/gemini_audio --screen-version topic-screen-v2
```

## Alabama 2023-2025 forecast

983 unread meetings linked to the seven Tier 1 topics (`gold.topic_transcript_link` minus `public.meeting_reading`).
All have transcript text: 360 timed captions, 487 LocalView, 136 OpenPublica. Agenda text matched 8 of the 271
calibration meetings, so that signal is thin.

Expected hits are reads times the hit rate the read meetings had at the shipped cut on their held-out scores. Cost is
$0.10 a read; the scorer is free. "Read all" is the cost per hit if every candidate were read at the topic's base rate.
A hit rate is a share of meetings read, not a trend; the calibration meetings are mostly 2026, so older meetings may
differ.

| Topic | Candidates | Predicted reads | Expected hits | Hit rate | Hits left in skips | Read cost | $ per hit | $ per hit, read all |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Data centers | 35 | 31 | 13.4 | 0.43 | 1.7 | $3.10 | $0.23 | $0.23 |
| License plate readers | 63 | 49 | 0.0 | 0.00 | 2.8 | $4.90 | — | $1.00 |
| Short-term rentals | 159 | 100 | 29.4 | 0.29 | 0.0 | $10.00 | $0.34 | $0.41 |
| Homelessness and shelters | 385 | 211 | 52.8 | 0.25 | 8.4 | $21.10 | $0.40 | $0.51 |
| Traffic safety | 365 | 333 | 141.9 | 0.43 | 9.2 | $33.30 | $0.23 | $0.24 |
| Access to health care | 77 | 48 | 4.6 | 0.10 | 0.0 | $4.80 | $1.05 | $1.41 |
| Jobs and workforce | 172 | 128 | 25.6 | 0.20 | 5.7 | $12.80 | $0.50 | $0.54 |
| All (one read per meeting) | 983 | 663 | 293.0 | 0.44 | 59.2 | $66.30 | $0.23 | $0.26 |

By year (all topics, one read per meeting):

| Year | Candidates | Predicted reads | Expected hits | Hits left in skips | Read cost |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2023 | 237 | 165 | 72.9 | 13.3 | $16.50 |
| 2024 | 306 | 204 | 90.2 | 18.9 | $20.40 |
| 2025 | 440 | 294 | 129.9 | 27.0 | $29.40 |

The per-topic, per-year rows are in `data/cache/side_vote_score/al-2023-2025.jsonl.forecast.json`.

## Topics where sides are rare: don't pay; use share and survey

A topic is flagged when fewer than 3 read meetings had a public side on it, or under 5% did.

| Topic | Read meetings | With a public side | With a yes/no vote | Advice |
| --- | ---: | ---: | ---: | --- |
| License plate readers | 10 | 0 | 1 | Don't pay; use share and survey |
| Access to health care | 28 | 0 | 2 | Don't pay; use share and survey |
| Jobs and workforce | 123 | 4 | 21 | Don't pay for sides; use share and survey. Its hits are votes, mostly tax abatements |

Samples are small (10 and 28 meetings), so a rate of zero means "rare here", not "never".

## How to run it

```bash
# calibrate on the read meetings (and score the saved Haiku screen rows)
python -m llm.claude.side_vote_score calibrate --out-dir data/cache/side_vote_score --screen-dir data/cache/gemini_audio
# score unread meetings; JSON lines, highest first, plus the forecast
python -m llm.claude.side_vote_score score --state AL --years 2023-2025 \
  --out data/cache/side_vote_score/al-2023-2025.jsonl --calibration data/cache/side_vote_score/calibration.json
# read the ranked list, highest score first; the scorer's skips are dropped, unscored meetings go last
# (with --gate as well, the gate still drops its skips, and the scorer's order replaces the gate's)
python -m llm.gemini.audio_extract batch --meetings <meetings.json> --out <progress.json> --cap-usd <cap> \
  --ranked data/cache/side_vote_score/al-2023-2025.jsonl
```

Output per (meeting, topic): `video_id`, `topic_id`, `topic_slug`, `score`, `public_markers`, `vote_markers`,
`stance_markers`, `topic_hits`, `agenda_hit`, `meeting_score`, `predicted` (`read` or `skip`, for the meeting),
`scorer_version`, `transcript_source`, `year`. The file is local (`data/cache/`), not served; no bronze table was
written.
