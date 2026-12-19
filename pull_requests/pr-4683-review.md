---
pr: 4683
branch: feat/545-legistar-doc-topic-links
title: "feat(dbt): add question_document_link and cause_document_link marts (#545)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: f6ea27022
verdict: approve-with-nits
---

# PR Review: feat(dbt): add question_document_link and cause_document_link marts (#545)

## Summary
Adds two contracted sibling warehouse marts (`question_document_link` and `cause_document_link`) so curated policy questions and EveryOrg causes match platform agenda/minutes text in `event_meeting_document` (head + `int_meeting_document_tail_chunk` GIN legs, **no** YouTube junk-channel gate) without altering the grain of existing video- and meeting-grained models or touching serving/API hot files. Adds `assert_question_document_link_no_first_person_status.sql` for the sensitive immigration question (#1135), keeps `cause_document_link` metadata-only (no quote column), and documents all three document link marts (including `topic_document_link` from #4654/#4663) in `web_docs/docs/development/meeting-platform-readers.md`. Live `hosting.dbt_guard` build passed (`PASS=49 WARN=0 ERROR=0`). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 6 (+581 / -0, excluding review file)
- Areas touched: dbt_project / web_docs
- Commits: `f6ea27022` feat(dbt): add question_document_link and cause_document_link marts (#545)

## CI Status (on `7088f2b01`, before final review commit)
| Check | Status |
|---|---|
| Trusted author | Pass |
| PR conventions (`Write pull_requests/pr-N-review.md`) | Pass |
| PR conventions (`linked issue`) | Pass |
| Detect Docker-relevant changes | Pass |
| Frontend Build (TypeScript + Vite) | Pass |
| Documentation Build (Docusaurus) | Pass |
| Backend Tests (Python) | Pass |
| API Types (OpenAPI -> TypeScript) | Pass |
| CodeQL (actions, javascript-typescript, python) | Pass |
| Docker Build Test (Full Stack) | Skipped |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (counts verified against live materialized tables on `dev`).
- **Personal data / Privacy and data ethics:** clean. `question_document_link` applies `first_person_status_regex()` over the passage and ±400 chars on the sensitive immigration question (#1135) with regression assertion `assert_question_document_link_no_first_person_status.sql` (passed in `0.11s`); `cause_document_link` stores counts/metadata only (no quote column).
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean (additive marts only; no existing tables altered or dropped).

## Strengths
- Mirrors `topic_document_link` (#4654/#4663) cleanly with GIN head + `int_meeting_document_tail_chunk` (verified tail chunk filters `state_code is not null` and `document_type in ('agenda', 'minutes')`).
- Enforced contracts, primary keys, foreign keys (nullable `jurisdiction_id` for legacy slugs), and `relationships` test to `stg_everyorg__cause`.
- Zero overlap with `publish_public_serving.sql`, `sync_public_to_neon.py`, `open-navigator-public-api.odps.yaml`, `api.types.ts`, or other swarm PRs.
- Clear documentation explaining why existing models keep their grains and why `topic_document_link` stays curated-only.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Resolved: live `dev` build/tests via `hosting.dbt_guard` completed cleanly (`PASS=49 WARN=0 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=49`, `136.87s` total).

### 🔵 Nits / suggestions (Minor)
- `dbt_project/models/marts/question_document_link.sql`: header comment mentions `public.question_document_link` in one line and `gold.question_document_link` in another.
- `dbt_project/models/marts/question_document_link.sql`: `sensitive_question_ids` is manually listed here and in `assert_question_document_link_no_first_person_status.sql` (fine for the 6 curated questions today).
- Open PR #4682 also edits `web_docs/docs/development/meeting-platform-readers.md` (different section; minor rebase possible depending on merge order).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/545-legistar-doc-topic-links` (slug 24 chars <= 40); `Closes #545`; Jira Attributes table (`SRC` / `SRC-3.1`) |
| Conventional Commits | Yes | `feat(dbt): ...` |
| Keys & contracts | Yes | Enforced contracts, PKs, FKs, `accepted_values`, `relationships`, `unique` / `not_null` |
| dbt for transformations | Yes | Pure dbt marts; no Python SQL |
| ODCS | Yes | `python -m models.odcs --check` passed (`212 ODCS v3.1.0 contracts`) |
| Docs | Yes | Updates `web_docs/docs/development/meeting-platform-readers.md` |
| Tests | Yes | All 29 dbt tests + `assert_question_document_link_no_first_person_status.sql` passed live |
| Author trust | Yes | `jcbowyer` (`Trusted author` passed) |

## Test Coverage
- Live `hosting.dbt_guard -- build --select int_cause_phrase question_document_link cause_document_link`: **`PASS=49 WARN=0 ERROR=0`**:
  - `intermediate.int_cause_phrase`: `119` rows (`0.74s`)
  - `gold.question_document_link`: `1,700` rows (`26.11s`; `1,065` Legistar, `0` screened, `56` null `jurisdiction_id`); `assert_question_document_link_no_first_person_status` passed in `0.11s`
  - `gold.cause_document_link`: `17,376` rows (`47.08s`; `18` causes, `6,812` distinct docs, `10,326` Legistar, `1,093` null `jurisdiction_id` all from legacy `scraped_meetings` slugs)
- `python -m models.odcs --check`: `212 ODCS v3.1.0 contracts and their ODPS v1.0.0 data products are current and valid`
- `pytest packages/core-lib/tests/test_drive_paths_under_communityone_622.py`: `11 passed`

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the final review commit.
