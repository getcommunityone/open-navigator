---
pr: 5029
branch: feat/5028-ia-jev-source
title: "feat(ia): load archive.org captions to bronze and wire --source internet_archive for Jev (#5028)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: feat(ia): load archive.org captions to bronze and wire --source internet_archive for Jev (#5028)

## Summary

Adds a `load` subcommand to `ingestion.internet_archive.captions` that loads fetched `archive.org` captions into `bronze.bronze_internet_archive_transcript` (2,282 / 2,282 loaded locally), and wires `--source internet_archive` (`ia:<identifier>`) into `llm.typesafe.transcript_source` and `llm.typesafe.screen_transcripts` mirroring `openpublica`. Verified with an exact Jev `--dry-run` (2,282 transcripts, 3,064 chunks, ~41,866,014 input tokens, about \$1.7584 — nothing sent).

## Scope of Change

- `packages/ingestion/src/ingestion/internet_archive/captions.py`
- `packages/ingestion/tests/test_internet_archive_captions_5012.py`
- `packages/llm/src/llm/typesafe/transcript_source.py`
- `packages/llm/src/llm/typesafe/screen_transcripts.py`

## Verification

- `ruff check`: clean.
- `pytest packages/ingestion/tests/test_internet_archive_captions_5012.py`: 5 passed.
- Local load: 2,282 / 2,282 transcripts loaded into `bronze.bronze_internet_archive_transcript`.
- Exact Jev `--dry-run`: 2,282 transcripts, 3,064 chunks, ~41.87M input tokens, about \$1.7584.

## Scans

- **Secrets:** none.
- **Fabricated data:** none.
- **Personal data:** none added beyond public meeting captions.
- **Destructive data changes:** none (`CREATE TABLE IF NOT EXISTS` and upserts only).

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
