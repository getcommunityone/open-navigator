---
pr: 1820
branch: feat/1803-news-lead-handoff
title: "feat(ingestion): hand news leads to the existing crawl steps each night, capped and Jev-screened"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Code); the hand-off module was built by a python-packages-specialist subagent
head_sha: 9895d381
verdict: approve-with-nits
---

# PR Review: feat(ingestion): hand news leads to the existing crawl steps each night, capped and Jev-screened

## Summary

A nightly step takes up to 10 places from the news lead list and runs the crawl steps that already exist for
each, screened by Jev, with no Gemini call and a $1.00 Jev ceiling. A subagent wrote the module and tests; the
coordinator read the loop and the step builder, checked the block patterns against what the caption script
prints, and added a one-place option to the website channel search so places with no known channel get a real
search (as first written they got nothing). Verdict: approve-with-nits.

## Scope of Change

- Files changed: 6, plus this review file
- Areas touched: packages (ingestion, scrapers), `.claude/commands`, web_docs
- Commits: `9895d381` the change; the bot's review commit, replaced by this file
- Range reviewed: `62562bdb..9895d381`

## CI Status

Read while the checks were running; they run again on the commit that adds this file, and the merge waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pending when read |
| Frontend Build (TypeScript + Vite) | pending when read |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The database URL reaches the children through the environment, never argv or logs.
- Fabricated data in a served path: clean. Nothing is served.
- Personal data: clean. The step reads place ids and counts only.
- Privacy and data ethics (scraping): YouTube only after `vpn_guard` passes; a block or exit 5 stops the night's
  YouTube steps without a retry; the existing 10-second caption delay is kept. The website search fetches the
  place's own public website with the rescan's existing rules.
- Paid compute: Jev only, within the owner's $1.00-a-night ceiling (December 4, 2026, "finish this"), enforced
  before each Jev step from `bronze.bronze_llm_call`. No Gemini module is run (tested).
- Destructive or bulky data changes: clean. One new bronze log table; the crawl writes the same tables the
  nightly crawl already writes, for at most 10 places and 100 videos a night.

## Strengths

- It reuses the existing CLIs instead of a second crawl path, so every existing safeguard applies.
- One stop flag per night: one block ends YouTube for every remaining place.
- The run log keeps a place from being crawled every night, and lets a VPN outage retry the next night.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`find_channel` places got no channel search.** The website rescan had no per-place option, so the subagent
   skipped it and those places could only end `no_channel_found`. Fixed: `rescan_homepage_channels
   --jurisdiction-id` (test-first), and the hand-off runs it first for a `find_channel` place of a type the rescan
   knows (`--source websites --rescan --apply`, no YouTube request).

### 🔵 Nits / suggestions (Minor)

2. **Captions are fetched for the newest N videos, not only Jev's keepers.** The caption script takes one video or
   `--newest N`. At 10 videos a place this costs YouTube requests, not money.
3. **The module's tests were written after the code** (the subagent said so). The coordinator's changes were
   test-first, and the module's 17 tests assert exact argv and outcomes, not fakes' internals.
4. **The cap counts all Jev spend that day**, including the headline screen earlier in the night. That is the
   stricter reading of the owner's ceiling.
5. **The lead list is a night old when the step runs** (step 4 rebuilds it later). Said in the nightly command.
6. **`news_place_lead.sql` keeps its own junk-channel rule** until #1771's shared models merge (noted on #1803).

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Closes #1803`; four parts present; dated notes on the issue |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `python -m ingestion.news.crawl_leads` |
| Docs | Yes | Design page and nightly step 3b |
| Paid compute | Yes | Owner's ceiling, enforced and reported; no Gemini |
| Scraping rules | Yes | VPN only, existing delay, stop on block |
| Tests | Yes | 1,532 ingestion and scrapers tests pass |

## Test Coverage

Tested with fakes: pick order and the 7-day skip, the argv of every step for three kinds of place, `vpn_guard`
failing, a child exit 5, the cap, no Gemini, the dry run, the run-log outcome, and the rescan's new filter.

Run against the real lead list as a dry run only: 10 places, Wheeling with the website search first.

Not run for real: no crawl, Jev call or website request was made for this PR. The first real run is the next
nightly crawl.

## Verdict

**approve-with-nits.** Nothing blocks the merge.
