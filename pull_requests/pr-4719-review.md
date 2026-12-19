---
pr: 4719
branch: feat/4241-gold-speaker-still
title: "feat(dbt): add gold.openpublica_speaker_still mart (#4241)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve-with-nits
---

# PR Review: feat(dbt): add gold.openpublica_speaker_still mart (#4241)

## Summary
Registers `bronze.bronze_openpublica_speaker_still` in `dbt_project/models/staging/_staging.yml` (+10), adds contracted local mart `dbt_project/models/marts/openpublica_speaker_still.sql` (+36) and `_schema_openpublica_speaker_still.yml` (+65) with unit test `openpublica_speaker_still_filters_school_boards_and_urls`, and updates `web_docs/docs/data-sources/openpublica.md` (+3). Not tagged `serving`, so it stays local until the 30-card eye check on #4241.

## Scans
- **Secrets / Fabricated data / Neutrality / Destructive changes / Owner gates:** Clean. Purely additive local mart; no `serving` tag, no Terraform, no paid compute, no external publish.
- **Privacy and data ethics:** Clean. Upstream fetcher emits official/staff stills only and excludes residents/minors; mart enforces `https://archive.org/%`, `still_seconds between turn_start_seconds and turn_end_seconds`, and NULL-safe `NOT EXISTS` against `int_school_board_recording` (checking both `'openpublica:' || s.meeting_id` and `mo.video_id`, matching `data_center_openpublica_comment.sql:61-62`).
- **Contract & conventions:** Clean. Matches #4241 6-column contract with `contract: enforced: true`, PK `(meeting_id, speaker_number)`, FK `meeting_id -> ref('meeting_openpublica')` (matching repo convention in `_schema_data_center_openpublica_comment.yml`). Branch `feat/4241-gold-speaker-still` (slug 18 chars), `Refs #4241`, Jira Attributes table (`READ` / `READ-3.3 (SCRUM-1628)` / `SCRUM-2578`), `jcbowyer` (`Trusted author` passed), docs updated in same PR, no overlap with other open PRs.

## Verification
- Full diff, `_schema_data_center_openpublica_comment.yml` FK pattern, and open PR list inspected directly.
- Author reported `dbt parse --no-partial-parse` exit 0. Live `dbt build --select openpublica_speaker_still` is deferred behind `hosting.dbt_guard`.
- Wait for CI checks (currently `IN_PROGRESS`) to turn green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- `dbt_project/models/marts/_schema_openpublica_speaker_still.yml`: **addressed in follow-up commit** — added `m_sb_vid` / `vid_sb` fixture covering the `mo.video_id` school-board branch.
- `dbt_project/models/marts/openpublica_speaker_still.sql`: **addressed in follow-up commit** — updated tags to `['marts', 'openpublica']` (still without `'serving'`).
- Once `hosting.dbt_guard` clears, run `dbt build --select openpublica_speaker_still` to verify contract DDL, FK creation, and the dbt unit test against `dev`.
