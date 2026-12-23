---
pr: 5115
branch: feat/4316-organization-claim
title: "feat(organizations): an organization can claim, correct or add to its page"
author: jcbowyer
reviewed_at: 2026-12-23
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(organizations): an organization can claim, correct or add to its page

## Summary
Adds organization claims: two app-owned tables, three endpoints plus a public "From organization" read, and an
"Is this your organization?" block on the organization page. A claim verifies only when the verified sign-in email is
on the domain of the organization's own recorded website; shared domains (on either side) never verify, and all else
waits for hand review. Edits are stored pending and only approved text is shown, apart from the record. Claimant
name and email are never returned or logged. The 15 tests pass. Verdict: approve-with-nits.

## Scope of Change
- Areas touched: api, web_app, web_docs, packages (hosting neon sync list)
- Commits: claim page work from the overnight run; removeprefix style fix
- Range reviewed: `origin/main..HEAD`

## CI Status
Read on the head commit before merge (see PR checks); local: `pytest tests/test_api_organization_claims.py` 15 passed;
`ruff` clean on the new route file. `tsc`/build not run locally (no node_modules in the worktree), left to CI.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean; no numbers shown.
- Personal data: clean; logs carry ids and status only, no email or domain.
- Neutral: the page says a claimed page is not an endorsement and carries `NEUTRAL_LINE`; no giving added.
- Destructive: clean.

## Strengths
- Domain check is conservative (shared hosts rejected on both sides, siblings and parents don't match).
- Other users' claims read as 404; every edit stays pending.

## Findings
No blocking or should-fix findings.

### Nits
- 🔵 The review screen for pending claims and edits is #1070, so approval of edits has no UI yet; nothing shows until then.
- 🔵 `api/models.py` has 11 pre-existing ruff findings, not touched here.
