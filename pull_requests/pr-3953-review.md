---
pr: 3953
issue: 2767
verdict: approve-with-nits
---

# PR #3953 review

Reviewed against `.claude/review-rubric.md`, with a read-only python-packages-specialist pass whose findings were checked against the code.

- **Issue and branch:** `feat/2767-save-page-queue`, `Refs #2767` (first slice; the page, league tasks and matched places remain). The issue has the four parts; the PR repeats the Attributes rows.
- **Scans:** no secrets, no fabricated data, no personal data, no destructive change: the store only creates the table if missing and never drops or deletes.
- **Rules:** new code is a package module with a `python -m` CLI, nothing added to `scripts/`. Nothing bypasses a bot check: the queue only files a page a person saved in their own browser, and refuses a pasted bot-check page.
- **Correctness:**
  - `next_todo` orders `(task_id <= after)` false first, so it returns the next task after `after` and wraps to the start; tested on a real Postgres.
  - `import_html` keeps `file` as its fourth positional argument and adds keyword-only `saved_at`; the three callers (`import_saved`, `ne_cities_pdf`, `nh_officials_pdf`) are unchanged.
  - `done` is final; skip only from todo, reopen only from skipped; nothing is written when the bot check fires.
  - The table matches the issue's contract (columns, PK, unique URL, the two CHECKs).
- **Verification:** `pytest packages/scrapers/tests tests/db` 1289 passed, 3 skipped (the four new db tests ran on the throwaway Postgres); ruff clean on the new files.
- **Docs:** "Save a page" section on `web_docs/docs/data-sources/google-website-lookup.md`, the #2766 page the issue names.

## Nits
- "one moment, please" can misfire on a short real page with that text in a loading banner, like the existing "access denied" and "attention required" markers. A misfire only queues the page for a person to save.
- `TaskStore.add` never resets a URL already queued: a done page that later errors again stays done. Intended (the saved copy is in the cache); worth a line when the page lands.
- In `submit`, a failure in `extract_links` after `import_html` leaves the page cached and the task todo; retrying is harmless.

No blocking findings.
