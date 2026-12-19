---
pr: 4745
branch: fix/4742-mask-resident-speakers
title: "fix(privacy): shorten private resident names to first name and last initial (#4742)"
author: getcommunityone
reviewed_at: 2026-12-19
reviewer: coordinator
verdict: approve
---

# PR Review: fix(privacy): shorten private resident names to first name and last initial (#4742)

## Scans

- **Secrets:** None in diff.
- **Fabricated data:** None in diff.
- **Personal data:** Improves privacy by shortening non-official speaker names to `"First L."` and stripping role words/honorifics/minor names. Follow-up for server-side slug redaction filed as #4744.
- **Privacy and data ethics:** Matches `AGENTS.md` and `api/routes/decision_people.py`.
- **Nonprofit and neutral:** No neutrality issues.
- **Destructive or bulky data changes:** None.

## Compliance

| Rule | Status |
|---|---|
| Issue first | Pass (`fix/4742-mask-resident-speakers`, `Closes #4742`, four headings present, follow-up `#4744` filed) |
| Conventional Commits | Pass |
| No fabricated data | Pass |
| Tests | Pass (`web_app/src/lib/speakers.test.ts` added; 13/13 verified via Node, full Vitest suite runs in CI) |

## Verdict

Approve.
