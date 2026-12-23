---
pr: 5096
issue: 5093
verdict: approve-with-nits
---

# PR #5096 review

Reviewed against `.claude/review-rubric.md` by the authoring agent (no separate reviewer).

- **Issue and branch:** `fix/5093-top-story-cards`, `Closes #5093`; the issue has all four parts, under READ-3.1.
- **Scans:** no secrets, no fabricated data, no new personal data, no data changes. Neutral words only; the page keeps its "For information and research only" line.
- **Correctness:**
  - A held item no longer shows a title that starts "Approve…". Denials are tested before approvals, so "Not approved" can't count as approved.
  - Agenda and minutes votes are left out of the cards and of Recorded decisions, and the page says so. Consent agendas still count.
  - Titles are only trimmed. A word is lower-cased only when the record's own sentence uses it that way, and never inside a run of names.
- **Verification:** type check and ESLint have no errors. Full Vitest run: 4,016 passed and one timeout in `SiteHeader.test.tsx` (untouched), which passes alone. Atlanta checked at 1600 px and 360 px on the local API.
- **Docs:** `your-town-pages.md` updated.

## Nits

- 🔵 On a phone the subject beside the tag is shortened ("ECONOMIC DEVEL…"). The tag and the meeting's name are not.
- 🔵 Rules can't fix a title that is unclear in the record ("Distance waiver removal for vape shop legislation").
- 🔵 A split vote doesn't yet lift a decision to the top of its card: the meeting list has no tallies.

The automated review (#648) also ran on this branch and found nothing.

No blocking findings.
