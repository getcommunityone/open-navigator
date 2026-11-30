---
pr: 1581
branch: fix/1577-oauth-state-retry
title: "fix(auth): recover from an expired mobile sign-in"
author: jcbowyer
reviewed_at: 2026-11-29
reviewer: Codex and read-only reviewer
verdict: approve
---

# PR Review: Mobile sign-in recovery

## Summary

An expired or reused OAuth state now returns a 302 with a retry message. The callback still blocks an invalid state before exchanging a code. The homepage and shared layout both show the error, and a callback error preserves a previously stored session.

## Scope of Change

- FastAPI auth callback, React auth provider and banner, three regression tests and the site navigation guide.
- Reviewed the complete issue branch against its merge base with main.

## CI Status

Required checks run on the final PR head and must pass before merge.

## Scans

- Secrets, fabricated data, personal data, destructive changes: clean for this change.
- Existing OAuth diagnostic logging is tracked separately in #1582.

## Findings

- The initial change let a URL token override the stored session when the same URL contained an error. The subsequent commit gives the error precedence and restores the existing session.
- The documentation now qualifies return-page behavior because header sign-in normally starts with the site origin.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first and branch convention | Yes | Closes #1577 |
| Privacy and redirect allowlist | Yes | No state value in the new log. The stored return URL is revalidated. |
| Docs | Yes | Site navigation guide covers recovery. |
| Regression tests | Yes | Covers missing and expired state, keeping page scope, and adding error params before a fragment. |

## Test Coverage

The focused OAuth tests passed locally. A real provider login is a production smoke test.

## Verdict

Approve after required checks pass.
