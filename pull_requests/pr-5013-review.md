---
pr: 5013
branch: feat/5012-ia-subjects-captions
title: "feat(ia): expose archive.org subject topic tags and add free SRT/VTT caption fetcher (#5012)"
author: jcbowyer
reviewed_at: 2026-12-20
reviewer: coordinator (Antigravity)
verdict: approve
---

# PR Review: feat(ia): expose archive.org subject topic tags and add free SRT/VTT caption fetcher (#5012)

## Summary

Exposes `subjects` (`text[]`, `archive.org` topic tags) on `public.meeting_internet_archive` (6,610 / 6,610 rows populated) and regenerates `dbt_project/contracts/meeting_internet_archive.odcs.yaml`. Adds `python -m ingestion.internet_archive.captions`, a polite resumable fetcher for free `.en.vtt` / `.en.asr.srt` captions from `archive.org` (named `open-navigator` User-Agent, single request at a time, stops cleanly on 403 or repeated 429). Verified against 30 real Tuscaloosa/Baltimore meetings (30/30 fetched, 877,993 chars, 65,856 cues, 52 s).

## Scope of Change

- `dbt_project/models/marts/meeting_internet_archive.sql`
- `dbt_project/models/marts/_schema_meeting_internet_archive.yml`
- `dbt_project/contracts/meeting_internet_archive.odcs.yaml`
- `packages/ingestion/src/ingestion/internet_archive/captions.py`
- `packages/ingestion/tests/test_internet_archive_captions_5012.py`

## Verification

- `ruff check`: clean.
- `pytest packages/ingestion/tests/test_internet_archive_captions_5012.py`: 4 passed.
- Local dev `dbt build --select meeting_internet_archive`: `PASS=24 WARN=0 ERROR=0`, 6,610 / 6,610 rows have `subjects`.

## Scans

- **Secrets:** none.
- **Fabricated data:** none (captions fetched verbatim from `archive.org`).
- **Personal data:** none added beyond public meeting metadata/captions.
- **Destructive data changes:** none (additive column).
- **Scraping rules (AGENTS.md):** polite, named `open-navigator` User-Agent, sequential with delay, stops on 403 or repeated 429.

## Findings

### 🔴 Blocking

None.

### 🟡 Nits

None.
