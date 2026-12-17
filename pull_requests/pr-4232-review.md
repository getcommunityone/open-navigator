---
pr: 4232
branch: feat/4206-openpublica-nightly
title: "feat(ingestion): pull new Open Publica meetings and transcripts every night"
author: jcbowyer
reviewed_at: 2026-12-17
reviewer: claude-code
head_sha: bda8672c6f10ff8a80d81d41984e1a6136e586c8
verdict: approve
---

# PR Review: feat(ingestion): pull new Open Publica meetings and transcripts every night

## Summary

Adds `--nightly` to the Open Publica loader: the government list, every government's meetings from the last 45 days,
then the transcripts we don't hold, plus a user timer for 3:00 a.m. Central and the page that says how to run it. Read
against the existing loader: the one request a second, the stop on a 403 and the 15 GB floor on C: are the same code
paths as before. `load_meetings` behaves as before unless the new `failed` list is passed. 36 tests pass locally.

## Scope of Change

- `packages/ingestion/src/ingestion/openpublica/load.py`
- `packages/ingestion/systemd/openpublica-nightly.service`
- `packages/ingestion/systemd/openpublica-nightly.timer`
- `packages/ingestion/tests/test_openpublica_pipeline.py`
- `web_docs/docs/data-sources/openpublica.md`

## CI Status

See the PR checks on `bda8672c6f10`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: none

## Strengths

- The last log line says what the night added, and a blocked or cut-short night exits with an error, so it shows up in
  `systemctl --user --failed`.
- One government that times out no longer loses the rest of the night.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

The served tables don't pick up the new rows by themselves; that is #4231.

## Verdict

**approve**
