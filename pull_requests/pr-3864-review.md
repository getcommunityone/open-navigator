---
pr: 3864
branch: feat/3401-topic-question-contest
title: "feat(dbt): topic_question_contest mart: residents divided, residents against the decision, split vote"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: data-dbt-specialist subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(dbt): topic_question_contest mart

## Summary
This PR adds the first slice of #3401 (Refs). It adds the `topic_question_contest` mart, with one row per (question, area, signal) for three signals: residents divided, residents against the decision, and split vote. Each row has its meeting count and the video ids behind it. It also adds schema tests, a count-matches-proof test and the decision page `contested-questions.md`. The reviewer confirmed every input column and type, the Postgres syntax, the `text[]` contract type and the foreign key's unique target. It found two low-severity issues, both fixed: a state code and name taken separately could disagree, and one check in the singular test could fail on valid data. **dbt change: on hold (`hold: dbt rebuild`) for the owner. The agent doesn't merge it.**

## Scope of Change
- Files: the model, its schema yml, a singular test, a docs page, and this review.
- Areas: dbt_project, web_docs.

## CI Status
| Check | Status |
|---|---|
| Required checks | see PR checks (CI doesn't build dbt) |
| Local `dbt parse --no-partial-parse` | passes |
| `dbt ls --select topic_question_contest+` | the model and its tests only, nothing downstream |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean. The model only counts.
- Personal data: clean. No quotes, names or speaker fields leave gold through this mart, only counts and video ids.
- Destructive changes: none. It is a new table.

## Strengths
- Primary key and foreign key declared under an enforced contract, accepted values for `signal` and `area_level`.
- Every count carries its proof (`video_ids`), as AGENTS.md's "Prove every claim" asks.
- The decisions and the contract change are written in the doc and on the issue.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed. `max(state_code)` and `max(state)` were taken separately, so a jurisdiction with mixed or null states could pair one state's code with another state's name. They now come as one ordered pair.
- Fixed. The check "a jurisdiction row has no more meetings than its state row" could fail on valid data: meetings with a null state are kept in the jurisdiction row but dropped from the state row. The check is removed.
### 🔵 Nits / suggestions (Minor)
- `residents_vs_decision` treats a question's "for" as for what the item does. A question worded the other way round would be read backwards, as the doc says. The per-question evaluation should flag any such question.
- Not built against the warehouse from the sandbox.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Transformations in dbt | ✅ |
| PK and FKs declared on a public model | ✅ |
| No dim_/fact_ names | ✅ |
| Trends are shares | ✅ counts only, with the 3-meeting floor applied on the page |
| Docs with the change | ✅ `contested-questions.md` |
| dbt PR not merged by agent | ✅ `hold: dbt rebuild` |

## Test Coverage
Schema tests (PK uniqueness, not-nulls, accepted values, relationships) and `assert_topic_question_contest_counts_match_proof`. The known-answer test on a Tuscaloosa item waits for the warehouse.

## Verdict
approve-with-nits. Leave it for the owner's dbt rebuild before merging.
