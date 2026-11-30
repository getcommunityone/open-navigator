---
title: Light analysis error triage
---

# Light analysis error triage

Batch Job Status groups light and full analysis failures by cause. An analysis with no actionable items counts as complete. A model note that accompanies a meeting analysis is kept as `analysis_note`. Only the explicit boolean `_not_a_meeting: true` follows the existing exclusion path. Older free-text verdicts can still be grouped without wiping captions. Truncated replies, parse errors and connection failures preserve the source transcript.

In the November 29 investigation, 1,318 of 1,348 saved parse failures reviewed were truncated replies. The panel also showed 489 prompts above the configured price tier, 134 dropped connections, 110 analyses with no extracted items, and 55 persistence errors caused by missing event IDs. These are counts from the investigation, so the current panel can differ. [Issue #1574 records the evidence](https://github.com/getcommunityone/open-navigator/issues/1574).

A failed Part 1 parse saves the full reply alongside its run metadata for reprocessing. Over-tier Claude prompts are split into consecutive pieces and their successful results are combined. Use `--chunk-prompt-tokens` to split a transcript before the first request. Transient transport failures retry with backoff.

`python -m llm.gemini.restamp_policy_outcomes` reports recoverable results using the saved analyses and local transcript cache. It defaults to a dry run. Pass `--state` to limit it to one state. With `--apply`, it updates analysis stamps and restores available transcripts previously wiped by the error. Pass `--requeue truncated,parse_failed` to move those failure files aside for a subsequent analysis run. The command itself makes no model calls. A subsequent analysis run can incur model charges.
