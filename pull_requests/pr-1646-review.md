---
pr: 1646
issue: 1582
branch: fix/1582-oauth-log-sensitive-fields
title: "fix(auth): remove sensitive fields from OAuth diagnostic logs"
author: claude-code
reviewed_at: 2026-12-03
reviewer: claude-code (self-review against .claude/review-rubric.md)
verdict: approve-with-nits
---

# PR Review: fix(auth): remove sensitive fields from OAuth diagnostic logs

## Summary
The OAuth callback and Facebook/Google/GitHub user-info paths logged token prefixes, the appsecret proof prefix,
response bodies and headers, parsed user info (name, email), the Facebook user ID and raw exception messages. The PR
reduces each statement to provider, step and outcome (HTTP status, booleans, exception type). No route or response
changes. A new test drives the callback with sentinel secrets and asserts none reach the log.

## Scope of Change
- Files changed: 3 (excluding this review): `api/routes/auth.py`, `tests/test_oauth_log_redaction.py`,
  `web_docs/docs/development/privacy-and-data-ethics.md`
- Commits: `d2bc4cc` fix(auth): remove sensitive fields from OAuth diagnostic logs

## Rubric
- Secrets: none added; the test uses obvious sentinel strings only. Pass.
- Fabricated data: none; the test's name and email are invented placeholders on `example.org`. Pass.
- Personal data and privacy: the change removes personal data (names, emails, IDs) and credential material from logs,
  as `AGENTS.md` "Our users' data" requires. Pass.
- Tests: written first and failed with 9 real leaks; pass after the fix. Full suite 3766 passed, 79 skipped.
- Docs: the logging rule is in the governed privacy page, as the issue asks.

## Findings
- No blocking findings.
- Nit: the browser-facing error redirect still includes the exception message (`login failed: {e}`). That is a
  response, which the issue's contract says not to change; worth a follow-up issue if the owner wants it narrowed.
- Nit: `api/routes/auth.py` still logs the unsafe `redirect_uri` on rejection (lines near 224 and 487). It is an
  attacker-supplied URL, not a credential, but could hold a token if misused; not in this issue's scope.

## CI Status
Read the checks on the commit that carries this file before merging.
