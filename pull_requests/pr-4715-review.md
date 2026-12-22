---
pr: 4715
branch: feat/4241-openpublica-speaker-stills
title: "feat(ingestion): add archive.org speaker-still selector (#4241)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(ingestion): add archive.org speaker-still selector (#4241)

## Summary
Adds pure-Python selector `packages/ingestion/src/ingestion/openpublica/speaker_stills.py` (+195), unit tests in `packages/ingestion/tests/test_openpublica_speaker_stills_4241.py` (+98), and documentation in `web_docs/docs/data-sources/openpublica.md` (+13). Matches the 6-column `gold.openpublica_speaker_still` contract from #4241 while leaving live archive.org fetching, dbt table loading, UI, and the 30-card eye check open (`Refs #4241`).

## Scans
- **Secrets / Fabricated data / Neutrality / Destructive changes / Owner gates:** Clean. Pure-Python selector with synthetic test fixtures only; no live fetch, DB write, Terraform, paid compute, or external publish.
- **Privacy and data ethics:** Clean. Strictly officials and staff (`role in {'official', 'staff'}`); blocks residents/public/unknown, blocks any speaker with `mentions_minor=True` across the meeting, and blocks any meeting with `is_school_board=True`.
- **URL safety:** Clean. Accepts and emits only `https://archive.org/` URLs and rejects `http://`, non-archive hosts, and `..` path traversal in `extract_archive_item` / `archive_item_url` / `parse_archive_thumbnails`.
- **Conventions & sync:** Clean. Branch `feat/4241-openpublica-speaker-stills` (slug 26 chars), `Refs #4241`, Jira Attributes table (`READ` / `READ-3.3 (SCRUM-1628)` / `SCRUM-2578`), `jcbowyer` (`Trusted author` passed), docs updated in same PR, no overlap with open PR #4714 or `origin/main`. No ODCS/ODPS or `api.types.ts` change required yet.

## Verification
- Diff, linked issue #4241, open PR list, and `origin/main` duplicate check inspected directly.
- Author reported `pytest packages/ingestion/tests/test_openpublica_speaker_stills_4241.py -v` (`12 passed`) and `ruff check` (`All checks passed!`).
- CI checks were `IN_PROGRESS` at review time (except `Trusted author` and `Detect Docker-relevant changes`, both `SUCCESS`); wait for green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `packages/ingestion/src/ingestion/openpublica/speaker_stills.py`: hardened `select_speaker_stills` with `extract_archive_item(t.still_url) is not None` and `".." not in urlsplit(t.still_url).path.split("/")` in follow-up commit.
- `packages/ingestion/src/ingestion/openpublica/speaker_stills.py` & `web_docs/docs/data-sources/openpublica.md`: updated wording to "within `[start + 2, end - 2]`" (inclusive) in follow-up commit.
- `packages/ingestion/src/ingestion/openpublica/speaker_stills.py`: rejected `\` in thumbnail `name` and noted first-seen tie-break in follow-up commit.
- Note for future UI PR: derive `item_url` via `extract_archive_item(row.still_url)` + `archive_item_url(...)` so every still links back to its archive.org item.
