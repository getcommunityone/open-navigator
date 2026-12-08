---
pr: 2296
branch: feat/2295-openpublica-transcript-raw
title: "feat(openpublica): keep the full transcript response in bronze, speaker names and metadata included"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-opus-5-5
head_sha: 9cc278d2da750571d91ca7194ee5906ee7f59dc7
verdict: approve-with-nits
---

# PR Review: keep the full transcript response in bronze, speaker names and metadata included

## Summary

The transcript loader keeps Open Publica's whole response in bronze (`raw`, `speaker_names`, `metadata`). The cache
the API reads is unchanged ("Speaker N" only). `--backfill-raw` re-fetches the ~29,000 transcripts stored before.

## Scans

- Secrets, fabricated data, destructive changes: none (ADD COLUMN IF NOT EXISTS only).
- **Personal data: this PR stores speaker names in bronze.** The rubric treats adding private personal data as
  blocking. The owner asked for it explicitly (2026-12-07, "we want all of the open publica information available in
  bronze"), and it stays out of every served path: the API reads the name-free cache, no served model selects the new
  columns, and serve-time redaction (`api/privacy_redaction.py`) is unchanged. **So this PR waits for the owner's
  "merge"; the agent does not merge it.**

## Checks

- 25 tests pass (raw kept verbatim apart from NUL characters; names only in bronze, never in the cache; backfill
  order); ruff clean. grep: no API route or dbt model reads `raw`, `speaker_names` or `metadata`.
- Disk: a raw response is ~43 KB; all 64,608 add about 1-1.5 GB to Postgres. C: had 32 GB free; the loader stops
  under 15 GB.

## Nits

- 🔵 `ALTER TABLE ... ADD COLUMN` needs a brief exclusive lock. The first start (2026-12-07) timed out behind another
  session's long dbt build that reads this table; the loader exited cleanly and restarts once that build ends.
