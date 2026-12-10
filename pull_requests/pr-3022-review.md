---
pr: 3022
issue: 2688
branch: fix/2688-transcript-policy-dry-run
title: "fix(llm): meeting_transcript_policy --dry-run makes no model call in --video-id mode"
author: jcbowyer
reviewed_at: 2026-12-10
reviewer: claude-code (nightly self-patch)
verdict: approve-with-nits
---

# PR Review: fix(llm): meeting_transcript_policy --dry-run makes no model call in --video-id mode

## Summary
`--dry-run` was only checked in `--from-bronze` mode, so `--dry-run --video-id` called the paid model and wrote
`02_analysis/unknown-date_untitled.json` (the 2026-12-08 Haiku call in #2688). The PR returns before any model call or
write in `--video-id` dry runs, printing the video, date, title, model and planned analysis file, and skips the API key
check on dry runs (the Gemini probe is itself a `generate_content` call). Single-video mode now fills a missing
`--title` / `--event-date` from the bronze row through the existing `fetch_videos`, so the file is `<date>_<title>.json`.
Both "Done when" lines are covered by offline tests. Approve with nits.

## Scope of Change
- Files changed: 3 (+~180 / -~5, excluding this review)
- Areas touched: packages/llm, web_docs
- Commits:
  - 4c4704e2 fix(llm): meeting_transcript_policy --dry-run makes no model call in --video-id mode
- Range reviewed: `origin/main...4c4704e2`

## CI Status
| Check | Status |
|---|---|
| Backend Tests | pending (local: 5,314 passed, 97 skipped) |
| Frontend Build | pending (no frontend change) |
| Documentation Build | pending |
| API Types | pending (no API change) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. No keys in code or tests; the tests stub the database URL with `postgresql://stub/none`.
- **Fabricated data:** clean. Title and date come from the bronze row or the flags; nothing is invented when both are
  missing (the old `unknown-date_untitled` name still results).
- **Personal data:** clean. Meeting titles and dates only.
- **Destructive data changes:** none. One read-only SELECT through `fetch_videos`.

## Strengths
- The dry-run test fails on any LLM entry point (`call_gemini_text`, `ensure_valid_gemini_api_key`,
  `process_one_video`) and asserts the output folder is never created.
- The printed path is checked against `analysis_cache_path`, the helper the real save uses, so the plan can't drift
  from what a run writes.
- The planned path is computed with `analysis_dir` + `media_filename`, which don't create folders (unlike
  `analysis_cache_path`).

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
- **`--part-2-only --dry-run` still calls the model.** `run_part2_only_batch` never reads `args.dry_run`. Out of scope
  for #2688 (single-video mode); filed as #3021, and `needs_api` keeps the key check for that mode so the behaviour
  there is unchanged.

### 🔵 Nits / suggestions (Minor)
- **New DB read in non-dry single-video runs.** A `--video-id` run without both flags now queries the warehouse. A
  failure only logs a warning (new `except Exception` with a `BLE001` noqa, matching the file's pattern), so offline
  runs still work.
- **Speaker hints and Jev gates still load before the dry-run return.** They are local or read-only lookups, not model
  calls; left as is to keep the change small.
- **Bronze row fields replace the bare row.** `replace(row, ...)` also brings `channel_id`, `state_code` and the
  jurisdiction name into the single-video run, which matches what `--from-bronze` sends for the same video.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | fix/2688-…, Closes #2688 |
| Conventional Commits | ✅ | trailers present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | change in `packages/llm`, no `scripts/` file |
| Docs with the change | ✅ | `web_docs/docs/development/transcript-analysis-cost.md`, new `--dry-run` section |
| Follow-ups as issues | ✅ | #3021 |
| GPU / paid compute | ✅ | no model called; the fix prevents paid calls on dry runs |

## Verdict
**approve-with-nits**
