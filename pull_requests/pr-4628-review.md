---
pr: 4628
branch: fix/4621-address-mask-keeps-words
title: "fix(privacy): keep the words after a masked street address"
author: jcbowyer
reviewed_at: 2026-12-18
reviewer: coordinator
verdict: approve-with-nits
head_sha: c8b38a581
---

# PR Review: keep the words after a masked street address

## Summary
The served address mask now ends at the street suffix, so a quote keeps the words and punctuation after the address. The dbt macro uses the same end rule. Tests cover the two issue examples, a street with no suffix, a comma after the suffix, and "Oak Ridge Drive". Verdict is approve-with-nits.

## Scope of Change
- Files changed: 5 (+51 / -8)
- Areas touched: core-lib privacy, dbt macro, API redaction tests, privacy docs
- Commits: c8b38a581 fix(privacy): keep the words after a masked street address
- Range reviewed: `origin/main..HEAD`

## CI Status
| Check | Status |
|---|---|
| Frontend Build (TypeScript + Vite) | not started at review |
| Documentation Build (Docusaurus) | not started at review |
| Backend Tests (Python) | not started at review |
| API Types (OpenAPI -> TypeScript) | not started at review |

Local pytest for core-lib and the API redaction tests passed (454 passed, 1 skipped). Local Postgres accepted the updated macro pattern and kept the words after the street. `web_docs` build succeeded. Merge waits until the required checks are green.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean.
- Fabricated data: clean.
- Personal data: clean. The change keeps more of the speaker's words and still masks the street address.
- Destructive data changes: clean.

## Strengths
- The two issue examples now match the Done when text.
- A suffix word inside the street name ("Oak Ridge Drive") still belongs to the address.
- The stored-copy macro no longer eats the words after the suffix either.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- A unit after the suffix ("45 Elm Street Apt 4") is still left in the quote. That was already true before this change; the issue examples do not include a unit.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Branch `fix/4621-address-mask-keeps-words`; PR closes #4621 |
| Privacy | yes | Home addresses stay masked; more of the quote is kept |
| Docs | yes | `privacy-and-data-ethics.md` says the mask ends at the suffix |
| Tests | yes | API and core-lib tests cover the Done when cases |

## Test Coverage
- `packages/core-lib/tests/test_privacy_names.py`
- `tests/test_privacy_redaction_api.py::test_address_mask_keeps_the_words_after_the_street`
- Local Postgres check of the macro pattern

## Verdict
approve-with-nits. Merge when Frontend Build, Documentation Build, Backend Tests, and API Types are green on the latest commit.
