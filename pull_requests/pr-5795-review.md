---
pr: 5795
branch: feat/5794-town-council-names
title: "feat(web_app): a town's Government page names its council members when no phone or email is on record (#5794)"
author: jcbowyer
reviewed_at: 2026-12-30
reviewer: claude-code
head_sha: 3dfb614db
verdict: approve-with-nits
---

# PR Review: feat(web_app): a town's Government page names its council members when no phone or email is on record (#5794)

## Summary

The Government page lists council members we read from the government's own page, by name and seat, when we have no phone or
email for them. Read in full by the agent that wrote it; no second reviewer.

## Scope of Change

- `api/routes/official_contacts.py`: new `members` on the town and county answers. Existing fields don't change.
- `TownSections.tsx`: a "Who represents you" list. A town with none looks as it did.
- Tests, API types and `your-town-pages.md`.

## Rules checked

- **Privacy:** current officials only, name and seat only.
- **No fabricated data:** nothing is shown when we hold nobody, and the text says what we don't have.
- **Simple first:** one short list, one link.

## Tests

- 64 page tests and 16 API tests passed; type check, ESLint and Ruff clean. Required checks are green.
- Seen on the local app for Mountain Brook, AL, desktop and phone.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The list stays empty until #5789 is merged and `contact_official` is rebuilt where the site runs.

## Verdict

**approve-with-nits**
