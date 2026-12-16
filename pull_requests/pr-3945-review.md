---
pr: 3945
branch: feat/3390-speaker-capacity-bronze
title: "feat(llm): load public speakers' stated capacities into bronze"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent and coordinator (cloud worker 7)
verdict: approve-with-nits
---

# PR Review: feat(llm): load public speakers' stated capacities into bronze

## Summary
Bronze slice of #3390: `python -m llm.mentions.capacity_load` upserts each `capacity.json` (written by
`llm.mentions.capacity`, #3841) into `bronze.bronze_meeting_speaker_capacity`, the same shape as the mentions loader.
Only the evidence turn id and rule are stored, never verbatim words. The subagent found no blocking or should-fix
issues. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 4 (loader, its test, `meeting-mentions.md`, this review)
- Areas touched: packages / web_docs
- Range reviewed: `origin/main..feat/3390-speaker-capacity-bronze`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean (fixtures in tests only).
- Personal data: speaker labels ("Speaker 3") and a group's name the speaker spoke for (a public organisation, per the
  issue). No text column, so nothing said beside a capacity travels with it. Bronze is not served.
- Destructive data changes: none (upsert, no truncate).

## Strengths
- Rows are deduped on the full key before the insert, so `ON CONFLICT` can't hit the same row twice in a batch.
- Unknown capacities are skipped, so bronze holds only the library's vocabulary.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `collect` catches `ValueError`/`KeyError` (JSON errors included) but not a non-dict document (`TypeError`) or
  `OSError`; same as `llm.mentions.load`.
- Two case variants of one group name share an `org_key` and collapse to the first; intended.
- `rule` falls back to `''` when a file has none.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| New Python in `packages/`, `python -m` CLI | Yes | |
| Privacy (no verbatim text, sensitive capacities) | Yes | `other` carries no detail |
| PK on the table | Yes | five-column key, documented |
| Docs with the change | Yes | `meeting-mentions.md` |
| dbt hold rule | n/a | no dbt change |

## Test Coverage
7 tests on files written for the test (rows and evidence, skipped rows, repeated key, broken file, no text column,
upsert key, dry run). The mentions tests pass (52 passed, 1 skipped). The database write is not exercised, as with the
sibling loader.

## Verdict
approve-with-nits. Merge once the required checks are green.
