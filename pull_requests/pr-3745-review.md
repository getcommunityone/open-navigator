---
pr: 3745
branch: feat/3131-topic-groups
title: "feat(topics): topic groups for entertainment, education and environment"
author: cloud worker 6 (Claude Code)
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 6), against .claude/review-rubric.md
verdict: approve-with-nits
---
# PR Review: feat(topics): topic groups for entertainment, education and environment

## Summary
Adds a many-to-many grouping of curated topics as two seeds with keys and relationship tests. It exposes `groups` on
`GET /api/topics` and documents groups and the chosen library source. No topic is activated. The code is ready, but
the issue's Done when includes "the owner confirms the lists before activation". So this PR waits for the owner's
word on the member lists rather than merging under the standing rule.

## Scope of Change
- Files changed: 8 (2 seeds + schema, registry, route, test, docs)
- Areas touched: dbt_project (seeds) / api / web_docs
- Commits: feat(topics): topic groups for entertainment, education and environment
- Range reviewed: `origin/main..feat/3131-topic-groups`

## CI Status
| Check | Status |
|---|---|
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks on the head commit |

## Scans (secrets, fabricated data, personal data, destructive data changes)
All clean. No figures; the library source note claims nothing the survey doesn't give.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- `topic_group_member` has no FK enforced in Postgres (seeds can't carry constraints). The dbt `relationships` tests cover it, as for the other seeds.
- `groups` is read from the seed CSVs at import time, like the activation list. A seed change needs an API restart, which matches `topic_activation.csv`.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/3131-...`, `Closes #3131` |
| Keys | ✅ | PKs and FKs declared and tested |
| Naming | ✅ | no dim/fact |
| Docs | ✅ | topic-activation.md |
| Tests | ✅ | dbt seed tests + pytest |

## Test Coverage
`dbt test -s topic_group topic_group_member` (10 pass), `pytest tests/test_topic_groups_3131.py tests/test_topic_registry.py` (20 passed).

## Verdict
approve-with-nits: code-ready. Merge after the owner confirms the group lists (Done when).

## Update (2026-12-15)
The owner confirmed the group lists in the coordinator session and added six existing curated topics. Entertainment gains `sports-facilities`, `swimming-pools`, `parks-funding` and `pickleball`; Environment gains `solar-farms` and `water-sewer-stormwater`. The seed, the doc table and a dated decision line are updated. Every new member is in `curated_topics.csv`, which `test_every_member_is_a_curated_topic_and_a_group` checks. Nothing is activated. The verdict stands, and the owner hold is cleared.
