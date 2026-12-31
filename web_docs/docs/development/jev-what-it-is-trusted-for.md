---
title: "jev: what it is trusted for"
description: Which jobs the Jev classifier is used for and which it is not, why it no longer reads whether or how the public spoke (Athens, AL, 2026-12-10), and how a Jev job is checked before anything is built on it.
---

# Jev: what it is trusted for

**Decided 2026-12-10 by the owner** ([#3043](https://github.com/getcommunityone/open-navigator/issues/3043)):
"don't trust Jev to do things it does poorly like public speaking — remove that", and "for confident diarization and
public speaking we will use the larger llms".

Jev is the cheap priorlabs.ai classifier (`llm.typesafe`). It reads chunks of caption text and answers fixed
questions with label probabilities. Captions carry no speaker names, and most carry no turn marks at all. Jev is cheap
because it reads text only. For the same reason, it can't tell a resident from a council member.

## What Jev is not used for

**Whether the public spoke on a topic, or which side they took.** From 2026-12-10 no Jev screen asks it:

| Screen | Question no longer sent | Bronze column or axis |
|---|---|---|
| `llm.typesafe.screen_propositions` (v4, nightly) | `public_presence`, `public_balance` | no new rows on those two axes in `bronze_transcript_proposition_jev` |
| `llm.typesafe.screen_transcripts` (data centers; run by the news-lead crawl) | `dc_public_lean` | `bronze_transcript_screen_jev.dc_public_lean` is NULL on new rows |
| `llm.openpublica.jev_screen` (reuses the screen above) | `dc_public_lean` | `bronze_openpublica_screen_jev` answers have no `dc_public_lean` |
| `llm.typesafe.topic_lean` (v1, YouTube and Open Publica) | `public_lean` | `bronze_transcript_topic_lean_jev.public_lean` is NULL on new rows |

**Who spoke** (diarization, and whether a speaker is a resident, staff or an official) and **which side the public
took** come from the full-meeting pass:
1. Gemini transcribes the audio with speakers.
2. Claude reads the transcript.
3. Code checks every quote against the turn it cites.

See [#3042](https://github.com/getcommunityone/open-navigator/issues/3042) and the
[topic sentiment and diarization plan](https://github.com/getcommunityone/open-navigator/pull/3041).

### The evidence

Athens, AL city council (video `eNWbpVhnGDk`), 2026:

| | Jev (v4 proposition screen) | Full-meeting pass (Gemini audio, then Claude, quotes checked) |
|---|---|---|
| Did the public speak on data centers? | `did_not_speak`, P 0.80–0.95 on six readings | Yes: 9 residents took a side, 7 for and 2 against, each quote found in the cited speaker's turn |
| What happened to the item? | `discussed_no_action`, P 0.61–0.74 | The data-center zoning amendment passed 4-0 |

That is one meeting. The Alabama 2026 pilot (20 meetings, #3042) gives a rate. The decision does not wait for it:
the failure follows from what Jev reads, and the owner chose not to build on it.

## Why the question versions did not change

Each screen keys what it has already read on a `question_version` hash of its questions. Every screen keeps hashing
the full set, public questions included, and sends only the rest. The Open Publica screen hashes that same full
`QUESTIONS` set plus its own meeting-check template. So the versions are the same as before 2026-12-10, as a test
pins for all four (`packages/llm/tests/test_jev_no_public_questions_3043.py`). That has two effects:
- the next run doesn't re-read, or pay again for, meetings it already screened;
- staging (`stg_jev__transcript_proposition`) keeps their outcome and officials readings current, rather than hiding
  them behind a new version.

Rows written from 2026-12-10 simply have no public reading. The rows written before stay in bronze, which keeps
everything a source gives. Whether they are served is
[#3044](https://github.com/getcommunityone/open-navigator/issues/3044): the site stops showing them, and nothing
stands in until the full-meeting sides are served.

The paid fixture harness (`llm.typesafe.validate_propositions`) still loads the `public_presence` and
`public_balance` fixtures and checks they are well formed. A run leaves them out before estimating, sending and
scoring, so no money goes on a retired question.

The v4 `PREAMBLE`, which tells Jev who counts as "the public", still travels in every request. Editing it would change
every version. It costs tokens but no longer drives any answer we store.

## What Jev is still used for, and on what terms

Jev is a screen, not a finding. It is still used for:
- **Finding meetings:** whether an item on a topic came up (`outcome` = `no_item` versus anything else), meeting kind,
  and topic flags. It picks which meetings the paid full-meeting pass reads.
- **The `outcome` and `officials` axes, and `dc_outcome`, `str_outcome` and `dc_official_lean`.** These are not yet
  checked against full reads either. The Alabama pilot compares them; until it does, they are shown as AI readings
  with the ⓘ, never as the proof for a headline (AGENTS.md, "Prove every claim").
- **Two narrower side readings**, kept until the pilot checks them:
  - the side of a speaker already split out as public (`llm.typesafe.speaker_stance`, read from that speaker's own
    words);
  - the side of an Open Publica comment.

  If they fail, they go the same way.

- **Reels 2-to-4-mention topic minutes (`llm.typesafe.screen_reel_minutes`, [#5743](https://github.com/getcommunityone/open-navigator/issues/5743)):**
  asks one neutral yes/no question (`about_topic`) on minutes whose topic phrases appear 2 to 4 times (below the
  deterministic 5-mention / 4-in-3-phrases bar). Never asks who spoke or which side the public took, and never overrides
  any safety, privacy, school, youth, or meeting-kind rule in `int_reel_topic_clip`. Defaults to off
  (`reel_minute_jev_cutoff = 1.01`) until a blind check on at least 200 minutes confirms >= 90% precision from both
  independent judges; once checked, record the result, cutoff, and before/after clip counts here and in
  [Reels](reels-design.md).

## How a Jev job gets trusted

Before any map, filter, count or share is built on a Jev reading:
1. **Compare it with full-meeting reads** of the same meetings (the #3042 pass, or a person's labels). Take at least
   20 meetings, spread across places, including meetings where the answer is "no".
2. **Report agreement by label,** and especially the misses that would change what the site says (for example "did
   not speak" when people did).
3. **Write down the result and the decision on this page,** dated. A job that fails is removed from the screen and
   from serving, as `public_presence` was.
