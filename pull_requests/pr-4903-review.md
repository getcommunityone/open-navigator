---
pr: 4903
issue: 4901
verdict: approve
blocking: 0
major: 0
minor: 0
nits: 0
date: 2026-12-20
---

# PR #4903 Review: feat(transcripts): fetch and serve VidNavigator transcripts for archive.org meetings

## Four scans (`origin/main..HEAD`)

- **Secrets:** clean (pre-commit hook passed; `VIDNAVIGATOR_API_KEY` is never logged or hardcoded).
- **Fabricated data in a served path:** none (all 56 transcripts / 41,707 segments come verbatim from VidNavigator `/v1/transcript`).
- **Personal data:** public meeting transcripts only; no enrichment of private residents.
- **Destructive data changes:** none (adds `bronze.internet_archive_transcript` upsert and read endpoint).

## Findings

No blocking, major, minor, or nit findings. The CLI paces requests sequentially, stops on HTTP 403/429, retries once on dropped connection/timeout, and caches raw JSON under `data/cache/vidnavigator/`. The API falls back gracefully if the transcript table is absent, and the UI displays an honest empty state for the 2 meetings without transcripts.

## Verification

- `pytest packages/ingestion/tests/test_vidnavigator_transcripts_4901.py tests/test_api_internet_archive_meetings_4889.py -q`: 6 passed.
- `ruff check` on all changed Python files: All checks passed.
- `npx tsc --noEmit`: passed.
- Live API check on port `8003`: `HTTP 200` in `212.93ms` (`1,682` segments for Atlanta Dec 17 *Finance/Executive Committee Meeting*).
