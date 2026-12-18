---
pr: 4579
branch: docs/4570-neutral-line-ballot-parties
title: "docs(agents): the neutrality line names ballot measures and parties (#4570)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: b54cc34eb9685497fa95168b68be5ead47e10203
verdict: approve
---

# PR Review: neutrality line names ballot measures and parties

## Summary
The owner approved the new line on 2026-12-18 in session. The PR changes AGENTS.md "Say it on the page", `NEUTRAL_LINE` and the neutrality doc together. A new test ties the served constant to AGENTS.md, so they cannot drift apart.

## Checks
- vitest: 13 passed, 0 failed (`neutralLine.test.ts`, `PlacesOfWorship.test.tsx`, `LocalGroupsPanel.test.tsx`, `Nonprofits.test.tsx`).
- The pages that show the line import the constant (grep), so none hard-codes the old wording.

## Rules
- Neutrality: the line now names everything the rules cover. Its wording is plain and measured.
- No fabricated data: none shown.
- Privacy: no change.
- Docs: `nonprofit-law-and-neutrality.md` is updated, with the dated decision.
- Agent-rule change: made at the owner's explicit request, recorded with a dated owner note.

## Nits
None.
