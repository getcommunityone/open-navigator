---
pr: 3957
branch: feat/3136-cms-timely-care-loader
title: "feat(health): load CMS hospital ER visit times (OP-18b, OP-18c) into bronze"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: python-packages-specialist subagent and coordinator (cloud worker 7)
verdict: approve-with-nits
---

# PR Review: feat(health): load CMS hospital ER visit times (OP-18b, OP-18c) into bronze

## Summary
First slice of #3136: `python -m ingestion.cms.timely_care` loads the OP-18b and OP-18c rows of CMS "Timely and
Effective Care - Hospital" into `bronze.bronze_cms_timely_care`, from a downloaded file or the catalog's CSV link. A
missing figure stays null, never 0. No download was run. The subagent found no blocking issues and three should-fixes
(alphanumeric CCNs not padded, a duplicated line in the doc's related issues, silent duplicates); all fixed in the
second commit. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 5 (loader, package `__init__`, its test, `health-wait-times-sources.md`, this review)
- Areas touched: packages / web_docs
- Range reviewed: `origin/main..feat/3136-cms-timely-care-loader`

## CI Status
| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. Fabricated data: clean; "Not Available" is null, never 0; the test CSV is written for the test.
- Personal data: none (hospitals). Destructive changes: none (upsert on the PK).

## Strengths
- The download refuses a catalog entry whose title isn't "Timely…", so a wrong dataset id can't load the wrong file.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed: every CCN is padded to 6 characters, letters or not.
- Fixed: the doc's "Related issues" listed #3136 twice after the #3130 correction; now one line, and a note that #3130
  is an unrelated topics issue (checked with the REST API: #3130 is "docs(development): owner sets the next topics…").
- Fixed: repeated (hospital, measure, period end) rows are counted and logged.
### 🔵 Nits / suggestions (Minor)
- `download()` takes the first distribution URL without checking it is a CSV.
- `release_date` keeps the catalog's `modified` as text (bronze raw fidelity; staging can cast).

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| New Python in `packages/`, `python -m` CLI | Yes | |
| No Fabricated Data | Yes | null, never 0 |
| Scraping identity | Yes | `core_lib.http.user_agent` |
| Docs with the change | Yes | source and refresh command named |
| dbt hold rule | n/a | no dbt change |

## Test Coverage
14 tests on a CSV written for the test. Not covered: the live catalog (the dataset id is confirmed before the first run).

## Verdict
approve-with-nits. Merge once the required checks are green.
