---
pr: 5703
branch: feat/5698-reels-topic-clips
title: "feat(reels): thousands of clips by topic, from the minute each topic is said most (#5698)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: an independent subagent, then the coordinator on the fixes
verdict: approve-with-nits
---

# PR Review: feat(reels): thousands of clips by topic, from the minute each topic is said most (#5698)

## Summary

Reels gets a second kind of clip: the minute of a recording in which a topic is said most. The independent review said
request-changes. It found two blocking problems, both about residents' privacy, and four others. All six are fixed and were read
again. Two small ones are left.

## Scope of Change

- Areas touched: dbt (two intermediate models, the marts `reel` and `reel_topic`, one macro file, contracts), API (`reels`, `reel_map`,
  `reel_search`), web app (`components/reels`, `ReelsPage`), the nightly topics step, one docs page
- Range reviewed: `origin/main..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets, fabricated data: clean. A topic clip shows no outcome, vote or summary, because none was read.
- Personal data: the captions of a clip's minute are kept in `intermediate` for the safety rules and never served.
- Destructive data changes: none. `decision_clip` is rebuilt every night now. A read-only run of its query gave the same 2,242 clips.

## Strengths

- The rule was judged blind, and tightened when it failed. Of 120 clips from the finished tables the stricter judge found 103 about
  their topic (85.8%), under the mark of 9 in 10 from both. The rule now asks for five mentions, or four in at least three
  different phrases. On 160 fresh clips, drawn after the rule was set, the judges found 158 and 154 (98.8% and 96.2%).
- Every safety rule has a recording in the unit test that only that rule keeps out.

## Findings

### 🔴 Blocking (Critical)

Both fixed:

1. Residents' own stories of addiction, prison, arrest or disability got through, because `first_person_status_regex` was written
   for one-line quotes. `reel_own_story_pattern` now leaves out a minute in which someone tells their own or a relative's. All six
   examples the reviewer gave are out. The sensitive topics themselves stay: a council on shelters is the public's business.
2. Three ways of saying a home address got through. `reel_spoken_address_pattern` catches a street number and street said by someone
   introducing themselves. An address in the staff's own words ("the rezoning at 100 Oak Street") stays, and the unit test
   has both.

### 🟡 Should fix (Important, non-blocking)

All fixed:

1. Captions fetched again kept their old clip, because the document id is made from the video. The transcript's length is stored now,
   and a new length reads the recording again.
2. The theme circles compared decision clips with the total of both kinds. They use the decision clips' own total.
3. The nightly step rebuilt the lists of school boards and non-meetings but not `decision_clip`, so a new entry could stop the Reels
   step. `int_recording_last_caption`, `decision_clip` and `decision_clip_topic` are in the step now.
4. `GET /api/reels?topic=` with no `kinds` answers with a few more decision clips than before. This is meant, and noted on the issue:
   a decision clip now also has the topic said most in its minute.

5. Added after the last judging: an age under 18 ("a 15-year-old") had no rule of its own. It leaves out 9 clips, two of which named a
   child who was killed. `reel_young_age_pattern`, with an example in the unit test.

### 🔵 Nits / suggestions (Minor)

- Two bodies of one place that say the same phrases of a topic as often within three days count as one minute. None was seen.
- `/reels?reel=<id>` opens a clip only when it is in the first page or was pressed on Home. Share links go to the meeting page, so
  no reader gets such an address today.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #5698`, story CORE-4.2 |
| dbt for transformations, keys declared | Yes | `reel` and `reel_topic` have primary and foreign keys |
| Our numbers always match | Yes | The overview's count of each topic equals that topic's list |
| Privacy and minors | Yes | After the two fixes |
| Docs | Yes | `reels-design.md` |
| Tests | Yes | dbt unit tests, API, web and nightly step |

## Verdict

**approve-with-nits.** Nothing blocking is left.
