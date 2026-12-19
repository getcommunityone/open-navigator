---
pr: 4717
branch: feat/4241-fetch-archive-stills
title: "feat(ingestion): add polite archive.org speaker-still fetcher (#4241)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): add polite archive.org speaker-still fetcher (#4241)

## Summary
Adds polite `https://archive.org/metadata/<item>` fetcher CLI `packages/ingestion/src/ingestion/openpublica/fetch_archive_stills.py` (+391), unit tests in `packages/ingestion/tests/test_fetch_archive_stills_4241.py` (+109), and CLI/privacy updates in `web_docs/docs/data-sources/openpublica.md` (+6/-1). Delegates URL/privacy/selection rules to `ingestion.openpublica.speaker_stills.select_speaker_stills` (PR #4715) and upserts to local `bronze.bronze_openpublica_speaker_still` only when `--apply` is passed.

## Scans
- **Secrets / Fabricated data / Neutrality / Destructive changes / Owner gates:** Clean. Default dry run writes JSONL to `data/cache/`; `--apply` is additive `CREATE TABLE IF NOT EXISTS` + `INSERT ... ON CONFLICT DO UPDATE`. No Terraform, paid compute, or external publish.
- **Scraping & HTTP politeness (`AGENTS.md`):** Clean. Uses `core_lib.http.USER_AGENT`, default `1.0s` min interval, stops immediately on `403` (`ArchiveBlocked`), and honours `429 Retry-After` (capped at `120.0s`).
- **Privacy and data ethics:** Clean. Civic official/staff title tokens only; excludes religious (`reverend`, `pastor`, `father`, `sister`, `brother`), academic, and courtesy titles; reloads all intro rows per picked meeting so `mentions_minor` blocks across the meeting; excludes school board recordings via `intermediate.int_school_board_recording` (checking both `'openpublica:' || mo.meeting_id` and `mo.video_id`, matching `data_center_openpublica_comment.sql:61-62`).
- **Conventions & sync:** Clean. Branch `feat/4241-fetch-archive-stills` (slug 20 chars), `Refs #4241`, Jira Attributes table (`READ` / `READ-3.3 (SCRUM-1628)` / `SCRUM-2578`), `jcbowyer`, docs updated in same PR, no overlap with open PR #4716, `bronze_openpublica_speaker_still` is new on `origin/main`.

## Verification
- Diff, `int_school_board_recording` pattern on `origin/main`, duplicate check, and open PR list inspected directly.
- Author reported `pytest` (`27 passed`), `ruff check` (`All checks passed!`), and `--limit 10` live smoke test (4 stills in 15s).
- CI checks were `QUEUED` at review time; wait for green before merging.

## Findings

### Blocking
None.

### Should fix
- `packages/ingestion/src/ingestion/openpublica/fetch_archive_stills.py`: **addressed in follow-up commit** — `match_intros_to_speakers` now prefers exact containment (`start <= sec <= end`) first, then nearest segment within `±3.0s` (with a new boundary unit test).

### Nits
- `fetch_archive_stills.py`: **addressed in follow-up commit** — validates `item` via `archive_item_url(item)` inside `fetch_item_metadata`.
- `fetch_archive_stills.py`: **addressed in follow-up commit** — validates `args.limit > 0` and `args.min_interval >= 0`.
- `fetch_archive_stills.py`: optional future polish to add `EXISTS (SELECT 1 FROM bronze.bronze_openpublica_transcript ...)` inside `picked` CTE so `--limit` always yields a full batch.
