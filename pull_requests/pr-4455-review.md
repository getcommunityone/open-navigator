---
pr: 4455
branch: cursor/feat-4234-zeffy-paypal-webhooks-c8ad
title: "feat(api): count completed Zeffy and PayPal gifts as donation_completed"
author: cursoragent
reviewed_at: 2026-12-18
reviewer: cursor cloud agent (same session that rebuilt #4243 onto main)
verdict: approve-with-nits
---

# PR Review: count completed Zeffy and PayPal gifts as donation_completed

## Summary

Adds `POST /api/donations/zeffy-webhook` and `POST /api/donations/paypal-webhook` beside Every.org, with the same
constant-time secret check and `ON CONFLICT` dedupe, and reports `donation_completed` with `method` `zeffy` or
`paypal`. Rebuilds the incomplete fork PR #4243 on current `main` without dropping the #4253 companion GA events.
Local donation tests pass (12). Verdict: approve-with-nits — behaviour matches #4234; remaining nits are payload-shape
assumptions and the cloud-agent branch prefix vs the repo's `<type>/<issue>-<slug>` rule.

## Scope of Change

- Files changed: 5 (+review) — `api/routes/donations.py`, `tests/test_api_donations.py`,
  `web_docs/docs/development/donations.md`, `web_docs/docs/development/analytics-events.md`, this review
- Areas touched: api / web_docs / tests
- Commits: `9dd41bf9b` feat(api): count completed Zeffy and PayPal gifts as donation_completed
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Backend Tests | pending at review time |
| PR conventions | expected to fail on branch name (`cursor/…` ≠ `<type>/<issue>-<slug>`); body has `Closes #4234`, issue has four parts, review file present |
| Documentation Build | pending |
| Frontend Build / API Types | likely N/A (no web_app / OpenAPI type change) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean — env var names only (`ZEFFY_WEBHOOK_SECRET`, `PAYPAL_WEBHOOK_SECRET`); no credential values.
- **Fabricated data:** clean — amounts in tests only; no served placeholder dollars.
- **Personal data:** clean — donor `email` / name fields in webhook fixtures are asserted *not* stored; routes never read them into `DonationRow`.
- **Destructive / bulky data:** clean.
- **Nonprofit / neutrality:** clean — CommunityOne gifts only; no give link to a religious or political org.

## Strengths

- Reuses Every.org's persist path so duplicates never double-fire GA.
- Preserves #4253 `donation_to_communityone` / `donation_to_nonprofit` while allowing `method` override.
- Docs drop the "Not counted yet" note and document owner setup for the new secrets.
- Tests cover 503/401, successful store without PII, and repeat → `stored: false` for both new routes.

## Findings

### 🔴 Blocking (Critical)

None in the product code.

### 🟡 Should fix (Important, non-blocking)

- **Branch name vs PR conventions.** Head is `cursor/feat-4234-zeffy-paypal-webhooks-c8ad` (required for this cloud
  agent). `.github/scripts/pr_conventions.py` still requires `^(feat|fix|…)/(\d+)-…$`, so the conventions check will
  fail on branch shape even though `Closes #4234`, issue parts, and this review file are in place. Same pattern as
  sibling overnight PR #4450. Fix is either rename to `feat/4234-zeffy-paypal-webhooks` or exempt `cursor/` in the
  conventions script — out of scope for this rebuild; coordinator note left on #4243.

### 🔵 Nits / suggestions (Minor)

- **Payload shapes are assumed.** Zeffy uses `id` / `paymentId` + `amount`; PayPal uses Capture-completed
  `resource.id` + `resource.amount.value`. Issue #4234 said Zeffy webhooks were still in beta on 2026-12-16 — confirm
  against live docs before production registration (`api/routes/donations.py` zeffy/paypal handlers).
- **PayPal native verification.** Routes mirror Every.org's `?secret=` query check rather than PayPal's transmission
  signature headers. Fine if the registered URL holds a long secret only we and PayPal know; if the dashboard only
  offers signature verification, a follow-up will be needed.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | partial | `Closes #4234`; issue has four parts; branch uses cloud `cursor/` prefix |
| Conventional Commits | yes | `feat(api): …` |
| No fabricated data | yes | |
| Docs with the change | yes | donations + analytics-events |
| Privacy / no donor PII | yes | tested |
| Tests for behaviour | yes | repeats + bad secrets |

## Test Coverage

- Extended `tests/test_api_donations.py`: Zeffy/PayPal refuse without/wrong secret; store once with no donor fields;
  repeat not reported; `ga_event(..., method="zeffy")` keeps companion event.
- Run locally: `pytest tests/test_api_donations.py` → 12 passed.
- Not run: full Backend Tests suite (environment has no full `requirements.txt` install); rely on CI.

## Verdict

**approve-with-nits.** Ship the webhook behaviour; track branch-prefix conventions and live Zeffy/PayPal payload
confirmation as follow-ups. Close #4243 once this merges (do not force-push the original author's fork branch).
