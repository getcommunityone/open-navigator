---
pr: 5114
issue: 5113
verdict: approve-with-nits
---

# PR #5114 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `fix/5113-swagit-bare-host`, `Closes #5113`; the issue has all four parts.
- **Scans:** no secrets, no fabricated data, no personal data, no data changes.
- **Correctness:** `_swagit` keeps `/views/<id>` and still returns the host root for `/videos/...`. `_read_swagit` reads linked view pages when given a bare host that links views, and falls back to the home listing when no view is linked or the URL is itself a view page.
- **Verification:** `test_platforms.py` and `test_survey_meeting_sources.py` pass (171). New tests cover a bare host, a view page and the survey address.
- **Docs:** `meeting-platform-readers.md` updated.

## Nits
- The existing 2014 rows in `bronze.bronze_platform_meeting` are not removed (data deletion waits for the owner); they need a cleanup and a re-read of the six hand-loaded cities' sources.
- `ruff check` reports pre-existing findings in the touched files, none from these lines.

No blocking findings.
