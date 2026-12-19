---
pr: 4697
branch: feat/4366-org-spelling-seed
title: "feat(search): add organization_spelling seed and exact-name expansion (#4366)"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm reviewer)
head_sha: 75bce73eed973b6d364f244f5eadb14254cdbd29
verdict: approve-with-nits
---

# PR Review: feat(search): add organization_spelling seed and exact-name expansion (#4366)

## Summary
Adds the contracted `organization_spelling` dbt seed (`dbt_project/seeds/organization_spelling.csv`, schema YAML, `+column_types` in `dbt_project.yml`) with 3 warehouse-verified DentaQuest spellings (`denta quest`, `dentiquest`, `dental quest`), adds `expand_phrase_spellings` in `api/routes/search_postgres.py` wired into all 6 FTS parameter slots across `search_postgres.py` and `search.py` (leaving `ILIKE`, unquoted queries, and multi-part queries untouched), updates `web_docs/docs/development/businesses-search.md`, and adds pure-Python unit tests (`45 passed`). Verdict: **approve-with-nits**.

## Scope of Change
- Files changed: 7 (+266 / -10, excluding bot review file)
- Areas touched: api / dbt_project / tests / web_docs
- Commits: `75bce73ee` feat(search): add organization_spelling seed and exact-name expansion (#4366)

## CI Status
| Check | Status |
|---|---|
| Trusted author / PR conventions / CI - Build & Test / CodeQL | Pending at review time (must pass before merge) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean (all 3 DentaQuest spellings carry verbatim `https://` meeting evidence URLs).
- **Personal data / Privacy and data ethics:** clean.
- **Nonprofit and neutral:** clean.
- **Destructive or bulky data changes:** clean.

## Strengths
- Matches #4366's exact seed contract (`(organization_key, spelling, evidence_url)`, PK `(organization_key, spelling)`, all `text`).
- Parameterized `websearch_to_tsquery` expansion only triggers on single double-quoted names present in the seed; never guesses at search time.
- Verified `q_word_idx` is OR'd (not AND'd) with `text_tsquery(q, q_fts_idx)` in both `search_postgres.py` and `search.py`, so expanded spellings are preserved in rows, counts, and highlights.
- Follows the repo seed-path convention (`api/topic_registry.py:26`, `api/routes/news_paste.py:54`).
- Zero overlap with open PR #4690.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- Run `dbt seed --select organization_spelling` + schema tests once `hosting.dbt_guard` clears after PR #4690 (noted in PR body).

### 🔵 Nits / suggestions (Minor)
- `api/routes/search_postgres.py:260`: checks truthiness of `evidence_url` while `test_api_search_org_spelling_4366.py` enforces `https://` (safe; optional to enforce `https://` in the loader too).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `feat/4366-org-spelling-seed` (slug 17 chars <= 40); `Refs #4366`; Jira Attributes table (`MAP` / `MAP-6.1`) |
| Conventional Commits | Yes | `feat(search): ...` |
| Keys | Yes | `dbt_utils.unique_combination_of_columns` PK `(organization_key, spelling)` + `not_null` on all 3 columns |
| Docs | Yes | Updates `web_docs/docs/development/businesses-search.md` |
| Tests | Yes | `pytest` `45 passed` (including all 6 FTS legs + missing `evidence_url` exclusion); `dbt parse` exit 0 |
| Author trust | Yes | `jcbowyer` |

## Test Coverage
- Reported locally: Postgres `websearch_to_tsquery` verification, `pytest` `45 passed`, `ruff` clean on test + `F821,F811` clean on modified API files, `dbt parse --no-partial-parse` exit 0.
- Pending: `dbt seed --select organization_spelling` + schema tests after `dbt_guard` clears, and CI checks green.

## Verdict
**approve-with-nits** — Ready to squash-merge once all required CI checks are green on the latest commit (and seed `organization_spelling` once `dbt_guard` clears).
