---
pr: 4704
issue: 3912
verdict: approve-with-nits
---

# PR #4704 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `feat/3912-claimant-form`, `Refs #3912` (the issue stays open for the remaining slices); the issue has all four parts.
- **Scans:** no secrets, no fabricated data (the form's placeholders are input hints), no personal data stored or logged (the form sends only the description and links; the sign-in email is never touched), no data changes. Wording is neutral and about a government's own page.
- **Correctness:**
  - The panel renders only for a signed-in reader of an eligible government page; a loading or failed claim query shows nothing, never a made-up state.
  - `checkStatementDraft` mirrors the API limits (400 characters, 5 links, https only); the API still enforces them.
  - After a save the page query is invalidated, so "From [government]" shows the new text.
- **Tests:** 17 pass in `CommunitySite.test.tsx` (each claim state, the draft checks); `tsc --noEmit` clean.
- **Docs:** `hosted-community-websites-design.md` updated.

## Nits
- The form's link rows reset to the saved values only on mount; a second tab's save is not reflected until reload.
- A failed save shows one generic message, not the API's reason.
