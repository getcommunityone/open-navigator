---
pr: 3890
branch: feat/2559-topic-mentions-per-meeting
title: "feat(dbt): count mentions of each curated topic per meeting, the second trend measure"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: data-dbt-specialist subagent (read-only, ran the SQL on a local Postgres 16) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(dbt): mentions per meeting

## Summary
This PR adds the first slice of #2559 (Refs). `int_transcript_keyword_topic_mentions` counts each curated topic's mentions per meeting from the transcript's tsvector positions, with nested and duplicate phrases counted once. The reviewer ran the SQL on fixtures and on a synthetic load, and found two real bugs, both fixed in 46908c9:
1. **Quadratic matching.** A correlated NOT EXISTS probed the whole materialized lexeme set for every candidate position. 60 videos took 94 s, and 100k transcripts would never finish. The match is now one group-by of every lexeme occurrence by the phrase start it implies, and nested mentions are found with a window function. 1,000 dense transcripts × 5 topics now take 32 s, growing with the number of hits.
2. **Stale rows.** A re-scanned link with no mentions kept its old row, because delete+insert only replaced rows that matched. Every counted link now gets a row, with 0 when nothing is found.

The fixture answers are unchanged (v1 = 5, v2 = 1). **dbt change: on hold (`hold: dbt rebuild`). The agent doesn't merge it.**

## Scope of Change
- New model, its yml (tests plus a unit test), and `trend-measures.md`.

## CI Status
| Check | Status |
|---|---|
| Required checks | see PR checks (CI doesn't build dbt) |
| Local `dbt parse --no-partial-parse` | passes |
| SQL on local Postgres 16 | fixture gives the expected answers; synthetic 5,000 links in 32 s |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Clean on all four. The model counts only, and nothing is served yet.

## Strengths
- It counts from the same transcript and lexemes the link was made from, so a mention and a link always agree.
- The tsvector cap is stated plainly (the count is a floor), not hidden.
- The known answers live in a dbt unit test.

## Found and fixed on the first build (16 Dec 2026)
- One run over all 311,000 meetings passed Postgres's 5 GB temp_file_limit and created nothing. A run now counts at most
  5,000 meetings (`topic_mentions_max_videos`), those not counted yet or re-scanned since, and the next run carries on.
  A second unit test covers the backlog and the cap.
- Long transcripts lost more than half their mentions (no position past 16,383 in a tsvector). They are now read in
  pieces. Data center mentions on 119 long transcripts: 1,475 before, 3,327 after, about 3,305 in the text; on 195
  shorter ones 950 against 947. A third unit test covers it.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed: quadratic correlated probe, replaced by a group-by and a window.
- Fixed: stale rows for re-scanned links with no mentions. Every link read gets a row.
### 🔵 Nits / suggestions (Minor)
- A link that `int_transcript_keyword_topic` drops keeps its row until a full run. The consumer joins to live links, so it is never served. This is documented.
- The unit test leaves most `event_documents` columns out. dbt fills them with nulls, so this needs checking on the first `dbt build`.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Transformations in dbt | ✅ |
| Trends are shares or mentions per meeting | ✅ this is the second measure |
| Docs with the change | ✅ `trend-measures.md` |
| dbt PR not merged by agent | ✅ `hold: dbt rebuild` |

## Test Coverage
Uniqueness, not-nulls, `n_mentions >= 0`, and a dbt unit test with known answers.

## Second pass: first count finished on the local warehouse, 2026-12-16

| Check | Result |
|---|---|
| Rows | 1,684,952, one per curated topic link; 310,872 meetings |
| Links not counted, stale, or counted the old way | 0, 0, 0 |
| Links with 0 mentions | 1,123 (a phrase at a piece's edge, or past the positions a tsvector keeps) |
| Seven highest data center and water fluoridation meetings | within 3 mentions of a plain text search (573 against 573, 541 against 540, 423 against 424) |
| dbt tests | 9 of 9 pass, the three unit tests included |

A batch of 10,000 also passed the 5 GB temp limit, so the default is now 5,000. No run at 5,000 failed.

## Verdict
approve-with-nits. The rebuild the hold was for is done, and the owner asked for the held PRs to be built, compared and
merged. Nothing serves this table yet.
