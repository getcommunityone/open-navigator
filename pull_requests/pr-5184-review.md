---
pr: 5184
issue: 2297
verdict: approve-with-nits
---

# PR #5184 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/2297-mcp-action-tools`, `Refs #2297` (step 4 of 6, the issue stays open); the issue has all four parts and a dated checklist.
- **Scans:** no secrets, no fabricated data (every value comes from the officials or calendar endpoints, else null with a note), no personal data stored or logged (letter text, stance and points are never stored or sent in events; a test asserts it), no data changes.
- **Neutrality:** the letter holds only the person's own stance and placeholders; the server fills in no position.
- **Correctness:**
  - Recipient comes only from `/api/officials/contacts`; email for a letter, phone for a call; none gives a null recipient and a note.
  - `post_event` never raises or retries; `record_event` accepts only the closed attribute list.
  - The ICS parse handles folded lines, `TZID`, all-day dates and a missing location.
- **Verification:** `pytest packages/mcp-server/tests` passes (133), `ruff check` clean on changed files.
- **Docs:** the design page records what was built.

No blocking findings.

## Nits
- `meeting_id` is read from the calendar twice when a tool is called for a meeting (once for the item, once in `attend_meeting` only), so one extra request at most; fine at the rate limits.
- Follow-up filed as #5183 (a real defect found nearby, `get_meeting_participation`).
