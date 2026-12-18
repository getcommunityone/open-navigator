---
sidebar_position: 31
title: GPU compute decisions
description: Where CommunityOne Navigator's GPU runs go, who approves a paid one, and how their cost is read.
---

# GPU compute decisions

Decided November 15, 2026, by the owner. Logged in [#357](https://github.com/getcommunityone/open-navigator/issues/357).

November 17, 2026: the owner confirmed that diarization (WhisperX) runs on Colab
([#297](https://github.com/getcommunityone/open-navigator/issues/297)); how to run it is in
[GPU speakers on Colab](../deployment/colab-gpu-diarize.md). A Modal workflow was built in the meantime
([GPU steps on Modal](../deployment/modal-gpu.md), #314). Its code stays, but runs don't go there.

## Context

CommunityOne Navigator's GPU steps (WhisperX diarization, local Gemma generation) are recorded one row per step
([LLM and GPU usage tracking](llm-usage-tracking.md), #262), and #297 moves the transcription and speaker steps to
Colab. The owner's Colab subscription is shared with health-transformation-lab-nlp. That project's Kaggle GPU pool went
from 60 hours to 17.73 left in two days of one week (its ADR 0007), much of it on runs that could not answer what they
were asked. Nothing in this repository said where a GPU run may go or who approves one.

## Decision

- Every GPU run goes to the owner's Colab, never the Kaggle account, which is kept for the competition work in
  health-transformation-lab-nlp.
- A paid GPU run starts only on the owner's explicit yes for that run.
- A run's usage is read before and after (the `gpu_run` rows and Colab's compute units) and its cost recorded in its
  issue or PR.
- Recorded outputs and CPU are tried first.

## Free-tier Gemini use is counted apart from spend (#3412)

A Gemini call on a free-tier key is not paid compute, but it is bounded and logged. It is counted in two places, never
added to dollars:

- **Dollars.** A call on a key tagged `GEMINI_KEY_TIER_n=free` has `billed_usd` 0 and a `list_usd` (what it would cost at
  list price). A paid or untagged key bills its list price. `--cap-usd` on the meeting-read batch counts `billed_usd`
  only, and `python -m llm.usage.report` shows billed, list and free calls side by side.
- **Requests.** `--cap-free-requests` bounds the requests a batch sends on free keys (default: the free tier's daily
  limit). When a free key's daily quota is used the batch moves to the next free key, and with none left stops until
  midnight Pacific. It goes on with a paid key only when run with `--allow-paid-keys`, which, like any paid read, is the
  owner's call for that run.

Details: [Meeting reading tables](meeting-reading-tables.md).

## Consequences

- Each GPU run waits for the owner's yes, and the owner opens the Colab session.
- Both projects' Colab spending is visible in their records, so one doesn't run the other short unnoticed.

## Revisit when

- The pipeline runs without the laptop (#293) and a GPU step must run on a schedule.
- A second funded GPU source exists.
