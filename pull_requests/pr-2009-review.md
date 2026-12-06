---
pr: 2009
branch: fix/1748-recheck-junk-middle-band
title: "fix(scrapers): store middle-band junk re-check verdicts so Jev is not asked again"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: subagent and coordinator
verdict: approve
---

# PR Review: fix(scrapers): store middle-band junk re-check verdicts so Jev is not asked again

## Summary

`classify_channel_purpose.py --llm --recheck-junk` previously returned `None` from `recheck_junk_verdict` when Jev's
P(government) landed between `nongov_threshold` (0.15) and `clear_threshold` (0.50), leaving the heuristic row in place
so every subsequent run paid to re-ask Jev about the same channels. This PR stores that band as a `jev` row with
`is_junk = True`, `is_government = None`, `confidence = round(p, 4)`, and `flag_reason = 'jev: junk kept, p_gov=…'`,
counts it separately as `junk_kept`, adds unit tests covering the 0-call second run / `--readjudicate` / failed-call
retry paths, and documents the row semantics in `web_docs/docs/development/transcript-inclusion.md`. Every downstream
reader of `bronze.bronze_youtube_channel_classification` handles `(is_junk = TRUE, is_government = NULL,
classification_method = 'jev')` cleanly and keeps the channel excluded. Verdict: `approve`.

## Scope of Change

- Files changed: 3 (+91 / -20, excluding this review file)
- Areas touched: packages (`scrapers`), web_docs
- Range reviewed: `354eacf5..HEAD`

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. No credentials, tokens, URLs, `.env`, or cookies in the diff.
- **Fabricated data in a served path:** clean. Production code persists Jev's returned probability `p`; stubbed values
  exist only in `packages/scrapers/tests/`. No changes in `api/` or `web_app/src/`.
- **Personal data, privacy and data ethics (#1080):** clean. Operates solely on channel-level government-vs-junk
  classifications; no private individuals, sensitive traits, minors, scraping changes, or user data.
- **Destructive or bulky data changes:** clean. No `data/cache/` changes, no bulky files, and no DDL or table changes
  outside the classifier's existing upsert.

## Strengths

- Matches the #1748 contract cleanly with minimal diff: reuses existing `load_paid_verdicts` skip logic and `write_back`
  paid-row protection with zero SQL or schema changes.
- Preserves retry-on-failure semantics (`if p is None: return None`), preventing transient Jev errors from being
  recorded as permanent verdicts.
- Verified across all eight downstream readers of `bronze.bronze_youtube_channel_classification`
  (`int_youtube_gated_channel.sql`, `int_events_channels_registry.sql`, `news_place_lead.sql`,
  `purge_gated_meetings.py`, `analysis_load_gate.py`, `analyze_backlog.py`, `browser_policy_analysis.py`,
  `screen_propositions.py`): every gate excludes `is_junk IS TRUE` regardless of `is_government IS NULL`, and
  `screen_propositions.py`'s `SKIPPED_SQL` classifies the row exclusively under `junk`.
- Regression tests verify first-run persistence, 0-call repeat `--llm --recheck-junk`, `--readjudicate` override,
  `junk_kept` vs `junk_confirmed` accounting, and failed-call retry.

## Findings

### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- **Resolved:** Updated the inline comment above `if use_llm and recheck_junk:` in `classify_channel_purpose.py` to describe all four non-failed Jev bands.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1748-recheck-junk-middle-band`; `Closes #1748`; issue #1748 has Problem, Done when, Contract, Read first |
| Conventional Commits | Yes | Conventional Commit messages with `Co-authored-by` trailer |
| No fabricated data | Yes | Scan clean |
| New Python in `packages/` | Yes | Scoped to `packages/scrapers`; nothing added to `scripts/` |
| dbt for transformations | Yes | No SQL transformations or JSONB extraction added in Python |
| Docs | Yes | `web_docs/docs/development/transcript-inclusion.md` updated with the new row semantics |
| Tests | Yes | 39 targeted tests + 529 passed, 2 skipped in `packages/scrapers/tests/` |

## Verdict

**`approve`** — No blocking issues; ready to merge once all required CI checks complete green.
