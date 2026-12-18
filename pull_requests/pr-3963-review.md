---
pr: 3963
issue: 244
verdict: approve-with-nits
---

# PR #3963 review

Reviewed against `.claude/review-rubric.md`, with a read-only frontend-specialist pass whose findings were checked against the code.

- **Issue and branch:** `feat/244-address-box`, `Refs #244` (the live check on addresses near city limits remains; it needs the network). The issue has the four parts and the Attributes table, repeated in the PR.
- **Scans:** no secrets, no fabricated data (every name is the API's; test responses live only in tests), no destructive change.
- **Privacy (AGENTS.md, our users' data):** the address stays in component state; it is not put in the page URL, a span attribute or storage. **Verified finding, fixed in 719de66:** the API's access log and request span recorded `?address=<street address>`, because the shared redaction masked only credential parameters. `core_lib.redact` now masks `address=` too, with a test. That covers `install_access_log_redaction` and `redact_request_span`, which both use `redact_secrets`.
- **Correctness:** the three `basis` wordings match `pick_bodies`; a body with a null `jurisdiction_id` gets no link; the client's 5-character minimum matches the API's, so a 422 can't reach the "unavailable" message; each lookup replaces the last result.
- **Verification:** `governingBody.test.ts` and `WhoGovernsPage.test.tsx` 8 passed; `npx tsc --noEmit` clean; after the shared-library change, `pytest packages/core-lib/tests tests` 3216 passed, 93 skipped (`tests/db` deselected here: the worktree's Postgres seed path; unchanged by this PR).
- **Docs:** `web_docs/docs/development/governing-bodies.md` (#244 section).

## Nits
- Every failed request reads "unavailable"; the API's only expected failure is its 503.
- The answer isn't deep-linkable, by design (the address stays out of the URL).

No blocking findings.
