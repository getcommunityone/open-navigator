---
pr: 4017
issue: 3120
verdict: approve
---

# PR #4017 review

Reviewed against `.claude/review-rubric.md`.

## Summary
Adds the `openpublica_youtube_mirror` dbt model: each Open Publica archive.org mirror and its YouTube id, with PK/FK
constraints, schema tests and a known-answer unit test that passes on Postgres. Verdict: approve. It holds for the
owner's dbt rebuild (`hold: dbt rebuild`); not merged by the agent.

## Scope of Change
`dbt_project/models/marts/openpublica_youtube_mirror.sql`, its `_schema_*.yml`, and
`web_docs/docs/development/diarization-rollout.md`.

## CI Status
Read on the head commit; required checks must be green before the owner merges.

## Scans (secrets, fabricated data, personal data, destructive data changes)
None. The model derives ids from existing columns; it stores no names. A new table, nothing dropped.

## Strengths
- SQL only (CLAUDE.md: transformations in dbt); explicit PK and FK, contract enforced.
- `match_basis` says where each id came from, so a later check can measure the file-name rule alone.
- The unit test pins the negative cases (plain name, wrong length, non-archive.org, no id).

## Findings
None blocking.

## Nits
- The file-name rule is a heuristic; the read-time fallback covers a false match. When the batch runs, count
  `archive_file_name` matches that YouTube reports as missing and record the rate in the rollout doc.

## Repo-Rule Compliance
Branch `feat/3120-openpublica-youtube-mirror`, `Refs #3120`, Conventional Commits, entity naming (no dim/fact), PK/FK
declared, doc updated, held for the dbt rebuild.

## Test Coverage
`dbt parse`; `dbt test --select "openpublica_youtube_mirror,test_type:unit"` (pass). Schema tests run on the
owner's build.

## Verdict
approve
