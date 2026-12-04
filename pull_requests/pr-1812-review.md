---
pr: 1812
branch: feat/1803-jev-news-headlines
title: "feat(llm): Jev reads news headlines to find the ones about local government action"
author: jcbowyer
reviewed_at: 2026-12-04
reviewer: coordinator (Claude Code); the module was built by a python-packages-specialist subagent
head_sha: 40545f49
verdict: approve-with-nits
---

# PR Review: feat(llm): Jev reads news headlines to find the ones about local government action

## Summary

Jev reads each news headline once and answers whether it reports a local government body acting. The answer
replaces the word list behind `news_place_lead.meeting_stories`. A subagent wrote the module and tests; the
coordinator read it in full, fixed the cost estimate (it left out the question's own tokens, about 95% of each
call), ordered stories newest first, labelled the gold headlines by hand, ran the gold check and the full run, and
wrote the dbt and docs changes. Verdict: approve-with-nits.

## Scope of Change

- Files changed: 11, plus this review file
- Areas touched: packages (llm), dbt_project (staging, marts), `.claude/commands`, web_docs
- Commits: `40545f49` the change; the bot's review commit, replaced by this file
- Range reviewed: `2dd51480..40545f49`

## CI Status

Read while the checks were running. They run again on the commit that adds this file, and the merge waits for them.

| Check | Status |
|---|---|
| Documentation Build (Docusaurus) | pending when read |
| Frontend Build (TypeScript + Vite) | pending when read |
| Backend Tests (Python) | pending when read |
| API Types (OpenAPI -> TypeScript) | pending when read |
| PR conventions (linked issue) | pass |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The Jev key is read from the environment; the repo's secret hooks passed.
- Fabricated data in a served path: clean. Nothing is served. The gold labels are real headlines labelled by hand.
- Personal data: clean. Jev is sent the headline and the outlet's name. The question asks what a government body
  did, never about a person. The gold file holds title hashes, not headlines.
- Paid compute: Jev is a paid endpoint. The owner approved a $1.00-a-night ceiling for the news steps on
  December 4, 2026. The real run cost about $0.03; the nightly command caps it at $0.25.
- Destructive or bulky data changes: clean. One new bronze table (1,855 rows), one view.

## Strengths

- Read once, enforced in the selection SQL and tested: a reworded question cannot spend by itself.
- The known-answer check is in git and recomputed by a test, as `AGENTS.md` asks for prompts.
- The cap is checked before each call, so a run never passes it.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **`screen_news_headlines.py`: the cost estimate counted only the headline.** Jev bills the question as input on
   every call (394 tokens measured, about 20 of them the headline), so the dry-run figure and the cap's projection
   were about 20 times too low. Fixed: `QUESTION_TOKENS = 370`, measured on the full run. The cap was still safe
   before the fix, because the actual token count replaces the estimate after each call.

### 🔵 Nits / suggestions (Minor)

2. **The gold set is clear cases only.** Ten headlines a careful reader could take either way were left out, and
   101 of the 1,855 real answers sit between 0.3 and 0.7. Accuracy near the line is not measured; a second gold
   round from those 101 would measure it.
3. **`QUESTION_TOKENS` is a constant.** If the wording changes a lot, the estimate drifts; the cap still holds.
4. **Usage rows carry no `news_item_id`** (the usage context accepts fixed labels). Cost per run is still exact by
   `stage`.
5. **`news_place_lead.latest_story_title`** can show a crime headline when another of the place's stories is the
   meeting one. Picking the newest meeting headline first would read better.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `Refs #1803` (first half); four parts present |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| New Python in `packages/` | Yes | `python -m llm.typesafe.screen_news_headlines` |
| dbt for transformations | Yes | The yes/no line and the lead count are dbt SQL |
| Keys | Yes | Bronze PK `news_item_id`; staging `unique`/`not_null` tests |
| Docs | Yes | Design page and nightly command |
| Paid compute | Yes | Owner's ceiling; capped; cost reported |
| Context engineering | Yes | Prompt versioned by hash; checked against known answers in git |
| Tests | Yes | 17 module tests; `pytest packages/llm/tests` 562 passed |

## Test Coverage

Tested without network or database: what Jev is sent, the question version, read-once, the reworded-question mode
with and without `--yes`, the cap, the dry run, the agreement arithmetic, and the committed gold run.

Run for real: the gold check (70 of 70) and the full screen (1,855 headlines, 0 failed, about $0.03).
`dbt build` of the two models: PASS=28.

Not tested: the nightly command itself.

## Verdict

**approve-with-nits.** Nothing blocks the merge.
