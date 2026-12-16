---
pr: 3857
branch: fix/822-misfiled-analysis
title: "fix(llm): skip analyses stamped for a different place"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator
verdict: approve
---

# PR Review: fix(llm): skip analyses stamped for a different place

## Summary

The analysis loader now skips a saved file when the place slug and the Census geoid stamped on it (the run metadata, or the cache folder when the metadata has no id) both differ from `bronze.bronze_event_youtube.jurisdiction_id` for that video. The skip reason is `wrong_jurisdiction`. The Birmingham meeting named in #822 (`g6umyGE8XoI`) is in bronze as `birmingham_0107000` and the Tuscaloosa copy stamps `tuscaloosa_0177256`, so that copy is not loaded. The same geoid under another slug, and the same slug under a city geoid and a county geoid, still load, so a legacy folder name or a Taos city/county id pair is not treated as a misfile. Verdict is approve: the rule matches the issue, the regression test uses that pair, and the cache is not deleted.

## Scope of Change

- Files changed: 5 (+165 / -16, no generated files)
- Areas touched: packages, api, web_docs
- Commits: `9fe7d725a` fix(llm): skip analyses stamped for a different place
- Range reviewed: `1cffe7498..9fe7d725a`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | QUEUED on `9fe7d725a` (single look, not watched) |
| Documentation Build | QUEUED |
| Backend Tests | QUEUED |
| API Types | QUEUED |
| PR conventions | QUEUED (the review file is added on the next commit) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff has no keys, passwords, or credentialed URLs. Pre-commit secret scan passed on the commit.
- Fabricated data in a served path: clean. No counts, dollar amounts, or stand-in figures were added to the API or the site. The 525 / 45 figure is on the issue, from a local cache read, not a served constant.
- Personal data: clean. Jurisdiction ids and a public meeting video id only.
- Privacy and data ethics: clean. No scraping, contact, or sensitive-trait change.
- Destructive or bulky data changes: clean. The loader still only reads files. Nothing in `data/cache/` is deleted or committed.

## Strengths

- The gate stays a pure function. `decide_skip` takes the stamp and the folder id; the loader only passes what it already read.
- Same-geoid legacy ids (`municipality_0177256` / `tuscaloosa_0177256`) and same-slug city/county ids (`taos_3576200` / `taos_35055`) stay loadable. A geoid-only check would have skipped 559 extra files that are the same place name.
- A video with no bronze row is still not guessed, matching the gate's existing rule.
- The reason is listed in `batch-load-tab.md` and in the load-tab reason text.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- `packages/llm/src/llm/enrichment/load_analysis_cache_to_bronze.py`: the success line now includes `wrong jurisdiction={wj}`. The count is also in `stats`, so the line is covered by the existing stats dict. No test asserts the log text. Verified by reading the format string against `_empty_stats` keys. Leave it.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | Branch `fix/822-misfiled-analysis`. PR body says `Closes #822`. Issue has Problem, Done when, Contract, Read first. Story SRC-1.3 was already on the issue. |
| Conventional Commits | Pass | `fix(llm): skip analyses stamped for a different place` |
| No fabricated data | Pass | Scan above |
| New Python in `packages/` | Pass | Gate and loader stay in `packages/llm`. No new `scripts/` file. |
| dbt for transformations | Pass | No SQL change |
| Naming | Pass | No new columns |
| Keys | Pass | No new public model |
| Calendar years | Pass | Not touched |
| Scope label matches filter | Pass | Not a filtered page |
| Match evidence on filtered tiles | Pass | Not a search surface |
| Docs | Pass | `web_docs/docs/development/batch-load-tab.md` gains the reason row |
| Telemetry and logging | Pass | The loader already uses loguru; the new count is one more field on that line |
| Tests | Pass | `tests/test_loader_gate_796.py` covers the Birmingham/Tuscaloosa pair, the same-geoid case, the same-slug case, and that an earlier reason still wins |
| Shared libraries | Pass | `pytest tests/test_loader_gate_796.py tests/test_load_tab_counts_823.py` — 95 passed, then 66 passed on the gate file after the same-slug exception |

## Test Coverage

Covered: skip when the stamp or the folder names another place; load when the geoid matches or the slug matches; do not skip a missing bronze row; junk still wins over a misfile; `fetch_video_info` returns `jurisdiction_id`.

Not covered: an end-to-end loader run against the warehouse. The named Tuscaloosa path has the run metadata only; the analysis JSON is already under Birmingham, so that one file is not an upsert today. The rule applies when an `02_analysis` file carries the mismatched stamp.

Local run: the two pytest modules above. Frontend and dbt were not run; this change does not touch them. `ruff check` on these files reports existing `UP045` / `Optional` style in the modules, including lines this change did not introduce. The new functions follow that file's `Optional` style.

## Verdict

approve. Required CI was still queued on the implementation commit when this review was written. Do not merge until those checks are green.
