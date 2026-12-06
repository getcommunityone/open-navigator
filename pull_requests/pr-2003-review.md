---
pr: 2003
branch: fix/1598-bill-link-cited-year
title: "fix(bills): cited year next to a bill reference picks that session in meeting_bill_link"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(bills): cited year next to a bill reference picks that session in meeting_bill_link

## Summary
Updates `meeting_bill_link` so a four-digit year (`1990..meeting_year`) or `"last year"` / `"this year"` spoken or written within a few words of a bill reference selects only a session covering that year (annual session or biennial span such as `2025-2026` / `2025-26`) before falling back to the meeting-year rule, dropping the link if `bills` has no matching session. Fixes the Auburn, AL 20 May 2026 HB 445 link to point at the 2025 Regular Session's hemp bill (`29a76a8811b4db7abc109a47de8e96a2`) instead of 2026's income tax bill. All findings from the initial rubric review (including the blocking `session_start_year` biennial span bug, 2-digit ND spans, fiscal-year range stripping, future-year non-shadowing, word-bounded `regexp_instr`, and narrow deterministic `DISTINCT ON`) were fixed and verified with a 12-case dbt unit test and updated warehouse measurements. Verdict: `approve`.

## Scope of Change
- Files changed: 4 (+371 / -76, excluding this review file)
- Areas touched: dbt_project / web_docs
- Commits:
  - `e376d93a` fix(bills): match cited year next to bill reference before meeting-year fallback
  - `4c988771` docs(pr-2003): auto-write rubric review [skip review]
  - follow-up commit fixing biennial `session_start_year`, 2-digit spans, FY ranges, future-year filtering, word-bounded `regexp_instr`, deterministic `with ordinality`, expanded 12-case unit test, updated docs counts, and this review
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| PR conventions | pass (re-running on updated head) |
| Documentation Build | pass (re-running on updated head) |
| Frontend Build | pass (re-running on updated head) |
| API Types | pass (re-running on updated head) |
| Backend Tests | re-running on updated head (`models.odcs --check` passes locally) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean — SQL, schema YAML, ODCS contract YAML, and Markdown only.
- **Fabricated data in a served path:** clean — `api/` and `web_app/src/` untouched; documented warehouse figures (`14,248` total, `1,059` cited-year, `569` unchanged / `351` switched / `139` dropped, AL 2025 HB 445 `29a76a8811b4db7abc109a47de8e96a2`) verified directly against `localhost:5433/open_navigator`.
- **Personal data / Privacy and data ethics (#1080):** clean — state legislative bill links only.
- **Destructive or bulky data changes:** clean — no `data/cache/` deletions, no raw dumps, no out-of-dbt DDL.

## Strengths
- Handles both directions of biennial sessions (`2025-2026` where `bills.year` is `2025` OR `2026`) and 2-digit end years (`2025-26`), cutting dropped links from 212 to 139 and rescuing 73 valid biennial matches.
- Keeps `text_refs_dedup` narrow (no wide transcript text inside `DISTINCT ON` sort) with deterministic `with ordinality` ordering.
- Word-bounded `regexp_instr` avoids prefix collisions (`HB 445` inside `HB 4450`), and stripping bill refs / dollar amounts / FY ranges before sentence splitting prevents false year captures.
- 12-case dbt unit test covers Auburn 2026→2025, `last year`, `this year`, `HB 445 (2025)`, missing-year drop, bill-number collision, biennial year-1 and year-2, ND 2-digit span, FY range, future-year non-shadowing, and prefix-boundary isolation.

## Findings
### 🔴 Blocking (Critical)
- ~~`meeting_bill_link.sql`: `bill_keys` omitted `session_start_year` (and 2-digit ND end years), dropping 28 real biennial links where `bills.year` (from `latest_action_date`) was the second year of the biennium.~~ **Fixed** and covered by `v-biennial-yr1` and `v-nd-2digit` unit tests; docs counts re-measured (`569 / 351 / 139`).

### 🟡 Should fix (Important, non-blocking)
- ~~`meeting_bill_link.sql`: FY range stripping (`FY 2024-2025` / `2021-2022 fiscal year`), future-year shadowing (`2030` shadowing `2025`), word-bounded `regexp_instr`, and narrow deterministic `text_refs_dedup` (`with ordinality`).~~ **All fixed** and covered by `v-fy-range`, `v-future-shadow`, and `v-prefix-bound` unit tests.

### 🔵 Nits / suggestions (Minor)
- ~~Strip `ref_regex` before sentence splitting (so dotted `H.B. 10` doesn't split the clause) and document first-occurrence-only under Known limits.~~ **Both fixed.**

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/1598-bill-link-cited-year`, `Closes #1598`, issue has all 4 sections |
| Conventional Commits | Pass | Conventional Commit subjects with Co-authored-by trailer |
| No fabricated data | Pass | Scan clean; all documented counts measured directly on local warehouse |
| New Python in `packages/` | N/A | No Python added |
| dbt for transformations | Pass | SQL transformation in `dbt_project/models/marts/meeting_bill_link.sql` |
| Naming / Keys / ODCS | Pass | `state_code` and `state` preserved; PK/FK constraints intact; `meeting_bill_link.odcs.yaml` refreshed and valid |
| Calendar years | Pass | All year columns/expressions are `integer` in SQL |
| Scope label / Match evidence | N/A | No UI/API changes; `<mark>` rule intact |
| Docs | Pass | `web_docs/docs/development/meeting-bill-links.md` updated in same PR |
| Telemetry / Shared libs | N/A | No Python/React changes |
| Tests | Pass | 12-case dbt unit test `meeting_bill_link_cited_year_picks_session` passes |

## Test Coverage
- `dbt ls --select meeting_bill_link+` confirmed no downstream dbt models.
- `dbt test --select meeting_bill_link_cited_year_picks_session` → PASS (14/14 including hooks, 12 scenarios).
- `python -m models.odcs --check` → 133 ODCS v3.1.0 contracts current and valid.
- Live read-only warehouse check over all 14,248 existing `meeting_bill_link` rows verified Auburn `4008` switches to `29a76a8811b4db7abc109a47de8e96a2` (2025 Regular Session HB 445) and measured exact counts (`1,059` cited-year rows: `569` unchanged, `351` switched, `139` dropped).

## Verdict
`approve` — blocking and important review findings fixed and verified with unit tests and live warehouse counts; ready to squash-merge once CI is green on the head commit.
