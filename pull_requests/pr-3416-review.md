---
pr: 3416
issue: 3412
verdict: approve-with-nits
---

# PR #3416 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/3412-free-cap-cost`, `Closes #3412`, the Attributes table names the epic and story; the issue has all four parts.
- **Scans:** no secrets (key names and tiers only are logged or stored, never values), no fabricated data (a call with no sourced price gets `null`; the 500 free-request default is a documented, overridable limit), no personal data, no data deleted.
- **Correctness (traced in the code):**
  - Classes come from `llm.gemini.failures`: a saved `failed` interaction with `UNAVAILABLE` is `unavailable` and is retried with 10, 30, 90 s; a daily 429 sets the key aside through `keys.mark_exhausted` and `fail.next_key` picks the next free key, a paid one only with `--allow-paid-keys`.
  - The stop for a used free quota returns exit 5 from `_transcribe` and breaks `run_batch` before a row is written, so the meeting is not marked failed and a rerun reuses its saved slices. A missing key stops before the loop (no rows written).
  - `--cap-usd` counts billed dollars: the slice worst case, the pending reservation and `spent_on_disk` all treat a free-tier reply as 0. An older saved reply with no `api_key_tier` still counts at list price, the cautious side.
  - The OpenPublica path (#3411) keeps working: its rows get the same fields with list equal to billed, and its tests pass.
- **Verification:** `pytest packages/llm -q` 1,337 passed; 19 new tests cover the classes, retries, key switch, stops, caps, rows, `.env` loading and the report. `ruff check` is clean on the changed files except one finding in `usage/prices.py` that is on main.
- **Docs:** `meeting-reading-tables.md` and `gpu-compute-decisions.md` are updated in this PR.

No blocking findings.

## Nits

- `--cap-free-requests` counts requests in one batch run, not a day across runs; the key-state file carries a key's exhaustion across runs.
- The 500 default for the free daily limit was not re-read against the live AI Studio account.
- `smoke` and `audio_batch` do not take part in key switching.
- A poll that is still running at its limit is tagged `unavailable` but is not retried (it may still be billed).
- dbt staging and cost marts do not read the new columns yet: tracked as a follow-up action-item issue.
