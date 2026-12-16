---
pr: 3854
issue: 3581
verdict: approve
---

# PR #3854 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/3581-pass2-reason-words`, `Refs #3581` (first slice); the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no paid run started, no dbt change.
- **Context rules (AGENTS.md):** the prompt change comes with a new version (`pass2-v4`) and tests; the reply field is checked by code, word for word against the transcript, not by another model.
- **Privacy:** `reason_words` must sit in the side's own checked turn; the flag handling (minors, individual cases) is unchanged and applies to the whole row, so no reason words from a flagged speaker are served any differently from their quote.
- **Correctness:**
  - A bad `reason_words` never drops the side; it becomes null with `reason_words_dropped`.
  - `turn` used for the check is the turn the quote was found in (after the neighbour correction), so the reason and the quote come from the same turn.
  - `run_keep_short` globs both v3 and v4, sorted by stamp, so existing v3 reports still work; `stored_inputs` already takes any `pass2-*` report.
  - `load_pass2` stores the report whole; `pass2_is_latest_passed` already picks the newest passed report across versions.
- **Verification:** `pytest packages/llm` 1636 passed; ruff check clean (the module was already off `ruff format` on main, so it was not reformatted here).
- **Docs:** `meeting-reading-tables.md` and `side-reasons.md` updated in the same PR.

No blocking findings.
