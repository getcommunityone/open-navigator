---
pr: 3961
branch: feat/3783-twilio-incoming-webhook
title: "feat(api): STOP and HELP replies to text alerts through Twilio's signed webhook"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: coordinator (cloud worker 8)
verdict: approve
---

# PR Review: feat(api): STOP and HELP replies to text alerts through Twilio's signed webhook

## Summary

Adds Twilio's incoming-message webhook for text alerts. Every request must carry a valid Twilio signature, and with no token set every request is refused. STOP and the other standard opt-out words delete the sender's number at once, HELP answers who we are and how to stop, and anything else gets no reply and isn't stored. This covers the issue's "STOP ends texts at once … and the number is deleted" and "the incoming route refuses a request without a valid Twilio signature". Verdict: approve. It is a small, fully tested route, and nothing is logged about the sender.

## Scope of Change

- Files changed: 5 (+~330 / -1)
- Areas touched: api, tests, web_docs, .env.example
- Commits: feat(api): STOP and HELP replies to text alerts through Twilio's signed webhook (#3783)
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Frontend Build | pending at time of writing |
| Documentation Build | pending |
| Backend Tests | pending (local: full `tests/` passes) |
| API Types | pending (route has `include_in_schema=False`; schema unchanged) |
| PR conventions | pending |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The test token is a dummy. `.env.example` gains a commented `TWILIO_WEBHOOK_URL` with no value.
- Fabricated data in a served path: clean.
- Personal data: the sender's number is used only to delete their row. It is never logged, stored or echoed, and a test checks the logs.
- Privacy and data ethics: the webhook only replies to someone who texted us. STOP removes the number, as the issue requires.
- Destructive or bulky data changes: deletes only the opted-out reader's own `user_phone` row, which is what the issue asks for.

## Strengths

- The signature is checked before the form fields are used, and a signature over a different body is rejected (tested).
- A database error answers 500, so Twilio retries and a STOP isn't silently lost.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The fallback signed URL trusts the `Host` and `X-Forwarded-Proto` headers. That only changes which URL we check the signature against, and an attacker still needs the auth token to sign, so it isn't exploitable. In production, set `TWILIO_WEBHOOK_URL` anyway.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | `feat/3783-...`, `Refs #3783` |
| Conventional Commits | Yes | |
| Docs | Yes | design doc "Texts" |
| Telemetry and logging | Yes | span with outcome only; loguru |
| Tests | Yes | 22 |

## Test Coverage

Covers every keyword path, every refusal path and the logging rule. It does not cover a live Twilio delivery, which needs the owner's account.

## Verdict

approve. Merge when the required checks are green.
