---
pr: 4516
branch: fix/4484-verify-donation-webhooks
title: "fix(api): count a PayPal or Zeffy gift only when it is signed and completed (#4484)"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: claude-opus-5-5 (/pr-review)
head_sha: bd876a86c9c19815d0585400e734bb5d0f7d9c31
verdict: approve-with-nits
---

# PR Review: count a PayPal or Zeffy gift only when it is signed and completed (#4484)

## Summary

The Zeffy and PayPal webhooks trusted any body that carried the URL secret, so pending, denied or refund events, and
implausible amounts, could become `donation_action` rows and GA `donation_completed` key events. PayPal now needs its
own signature (PayPal's verify API), only completed-payment events are stored, Zeffy ignores non-completed statuses and
refund types, and amounts are checked on all three routes.

## Checks

- `tests/test_api_donations.py`: 37 passed. New tests: unconfigured PayPal (503, nothing stored), forged PayPal (401,
  nothing stored), no PayPal headers (no network call, refused), the verify call itself against a mock transport (token,
  Bearer header, SUCCESS vs FAILURE), five non-completed PayPal events, a v1 sale, three Zeffy statuses and a Zeffy
  refund type, seven bad amounts on both routes, and three bad Every.org amounts.
- Ruff: no new findings.

## Rules

- No fabricated data: a gift is counted only when the processor proves it was paid; the docs now say exactly that.
- Privacy: donor fields are still never read or stored; the signature check sends PayPal only its own event and headers.
- Paths and id prefixes unchanged (issue contract).

## Findings

### 🔴 Blocking

None.

### 🟡 Should fix

None.

### Nits

- PayPal webhooks are refused until the owner sets `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` and `PAYPAL_WEBHOOK_ID`.
  That is the safe default; the PR body names it as an owner step.
- A refund after a counted gift leaves the gift counted (documented). Reversing it would need a refund-to-capture lookup.
