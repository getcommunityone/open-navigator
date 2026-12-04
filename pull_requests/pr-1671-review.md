---
pr: 1671
branch: docs/1670-news-transcripts-links-order
title: "docs(web_docs): record the podcast transcription and link capture decisions"
author: jcbowyer
reviewed_at: 2026-12-03
reviewer: coordinator (Claude Code)
head_sha: 50f02d91
verdict: approve-with-nits
---

# PR Review: docs(web_docs): record the podcast transcription and link capture decisions

## Summary

The PR records two owner decisions of December 3, 2026 on the news design page: transcribe high-value podcast
episodes where that is legal, and keep the YouTube and government links found inside items as leads. It adds the
rights tiers, the rule that quotes from an `unstated` show wait for a legal review, the link kinds, and a renumbered
order of work. It changes one docs page and no code. The coordinator reviewed it without a subagent because the
change is small and makes few claims about existing code; each such claim was checked. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 1 (+125 / -21), plus this review file
- Areas touched: web_docs
- Commits:
  - `50f02d91` docs(web_docs): record the podcast transcription and link capture decisions
  - `e0eaf607` docs(pr-1671): auto-write rubric review [skip review] (replaced by this file)
- Range reviewed: `e89acda9..50f02d91`

## CI Status

Read on `e0eaf607`. The merge waits for the pending checks on the head commit.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pass |
| Frontend Build (TypeScript + Vite) | pass |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean.
- Fabricated data in a served path: clean. Nothing under `api/` or `web_app/src/` changes.
- Personal data: clean. No email or address in the diff.
- Privacy and data ethics: clean. Transcription does not identify speakers; passages still pass the passage gate;
  only officials are linked; `forbidden` shows are never downloaded; permission requests are sent by the owner,
  never automatically; a publisher's removal request deletes its transcripts.
- Destructive or bulky data changes: clean.

## Strengths

- The legal position is stated as a reading, names the two cases it rests on, and holds quotes back until a lawyer
  confirms it. Facts and pointers, which carry no copyright in the expression, are used at once.
- Link candidates are never attached to a meeting unconfirmed, matching how recording candidates work today.
- The order of work says why podcasts and transcription move early.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

1. **`gdelt_place` rule (unchanged by this PR) is wrong for cities.** The page says GDELT's place id equals
   `jurisdictions.ansicode`. A probe on December 3, 2026 found that holds for a county (Cleveland County, OK:
   1101801 in both) and not for a city (Dallas: GDELT 1380944, `ansicode` 2410288). The page already lists this
   under "Not yet verified". #1672 corrects the rule and records the probe.
2. **The caps on `unstated` quotes (two sentences, three per episode) are proposals.** They take effect only after
   the legal review the page requires, which can change them.

Claims checked against the repo: `llm.usage.gpu.gpu_run` accepts `device="cpu"`
(`packages/llm/tests/test_usage.py:225`); the seed `jurisdiction_website_domain_denylist.csv` exists; the pages
`gpu-compute-decisions.md` and `data-center-application-links.md` exist. The two court cases were checked against
the US Copyright Office's fair use summary of Fox News v. TVEyes and law firm notes.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `docs/1670-news-transcripts-links-order`; `Closes #1670`; four parts present; follow-up is #1672 |
| Conventional Commits | Yes | Both commits; the agent commit carries the co-author trailer |
| No fabricated data | Yes | No served path changes |
| New Python in `packages/` | Yes | Proposes `python -m ingestion.news.podcast_transcribe` |
| dbt for transformations | Yes | Passage selection stays in dbt |
| Naming | Yes | No `dim_`/`fact_` names |
| Keys | Yes | `news_item_link` names its key and foreign keys; it is gold only |
| Calendar years | n/a | |
| Scope label matches filter | n/a | |
| Match evidence on filtered tiles | Yes | Unchanged; `unstated` passages are not served |
| Docs | Yes | Same governed page, kebab-case, frontmatter |
| Telemetry and logging | n/a | No code |
| Tests | n/a | No behaviour change; the page adds the tests later steps must write |
| Shared libraries | n/a | |

## Test Coverage

No code changes. Run locally: the page compiles with the docs site's MDX compiler (`@mdx-js/mdx`), and the scans
above. The full Docusaurus build was not run locally; the Documentation Build check passed.

## Verdict

**approve-with-nits.** Nothing blocks the merge. Nit 1 is fixed under #1672.
