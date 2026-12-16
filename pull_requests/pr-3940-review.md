---
pr: 3940
branch: feat/2481-office-contact-api
title: "feat(api): city hall office_contact beside a place's officials (#2481)"
author: claude (cloud worker 6)
reviewed_at: 2026-12-16
reviewer: coordinator
verdict: approve-with-nits
---

# PR Review: feat(api): city hall office_contact beside a place's officials (#2481)

## Summary
This adds `office_contact` to `/api/officials/contacts` from a not-yet-built `public.jurisdiction_contact`, and shows a "Call city hall" line when no official has a direct contact. Every missing case (no relation, no row, an ambiguous name, blank values) comes back as `null`, and the UI then renders nothing, so the change is safe to merge before the mart exists. Existing behaviour is unchanged, and the existing tests pass after their fake connection was taught the new query. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 6
- Areas touched: api, web_app, web_docs
- Commits: 5c2e62abbb1f feat(api): city hall office_contact beside a place's officials (#2481)
- Range reviewed: `f9804fab5446..5c2e62abbb1f`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | pending at review time (see the PR checks) |
| Documentation Build | pending at review time |
| Backend Tests | pending at review time |
| API Types | pending at review time (the response gains one optional field; the TS interface marks it optional) |
| PR conventions | pending at review time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data in a served path: clean. No constants are served. Empty data gives `null` and no UI. The phone numbers and emails in the tests are marked fixtures using the 555 exchange and `example` domains.
- Personal data / privacy: clean. City hall's general office contact is a government's public contact, not a person's.
- Destructive or bulky data changes: clean.

## Strengths
- The two "not published" paths are independent: either table can be missing without hiding the other's data.
- `LIMIT 2` with "exactly one" makes the ambiguous-name case explicit instead of letting row order pick a winner.
- The UI component is pure and exported, so it is tested without a query client.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- The name match (`<city>`, `<city> city|town|village`) and the `jurisdiction_type` list (`city`, `town`, `municipality`) couldn't be checked against the warehouse from a cloud session. When the mart lands, check a few places (Tuscaloosa AL, a Iowa town) answer one row.
- `jurisdiction_contact` will need an entry in `publish_public_serving.sql` and a data contract when it is built. That is part of the mart slice, not this one.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first, branch `<type>/<issue>-<slug>` | Yes | #2481, `feat/2481-office-contact-api`. `Refs`, because this is one slice |
| Conventional Commits | Yes | Co-author trailer present |
| No fabricated data | Yes | |
| Scope label matches filter | n/a | No new scope; the line names the same city the list is for |
| Docs | Yes | `web_docs/docs/development/take-action.md` |
| Telemetry and logging | Yes | Span attribute `officials.office_contact`; `loguru` |
| Tests | Yes | 4 new API tests, 3 new vitest tests |

## Test Coverage
I ran `tests/test_api_official_contacts.py` (15 passed), `OfficeContactLine.test.tsx` (3 passed) and `npx tsc --noEmit` (clean) locally.

## Verdict
approve-with-nits: ready to merge once the required checks are green.
