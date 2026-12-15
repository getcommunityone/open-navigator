---
pr: 3698
branch: ci/3584-azure-plan-skip-without-oidc
title: "ci(azure): skip terraform plan/apply when the OIDC repo variables are unset"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (cloud worker 2), over the github-actions heuristic review
verdict: approve-with-nits
---

# PR Review: ci(azure): skip terraform plan/apply when the OIDC repo variables are unset

## Summary
The Azure Subscriptions workflow failed at Plan on every run because the three OIDC repo variables are unset. The PR
adds a job-level `HAS_AZURE_OIDC` flag; fmt, init and validate still run (local state, no Azure login), and Plan and
Apply run only when all three variables exist, with a notice step otherwise. The change is small, keeps the useful
checks and turns plan back on by itself once the owner configures OIDC. Approve with one nit.

## Scope of Change
- Files changed: 1 (+11 / -1)
- Areas touched: ci
- Commits: 4b1c9a8 ci(azure): skip terraform plan/apply when the OIDC repo variables are unset
- Range reviewed: `4746087..4b1c9a8`

## CI Status
| Check | Status |
|---|---|
| Required checks (Frontend Build, Documentation Build, Backend Tests, API Types) | see PR head; unaffected by a workflow-only change |
| PR conventions | success |
| Azure Subscriptions (Terraform) | not run: the workflow is `disabled_manually` in the repo's Actions settings |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean (only `vars.*` names, no values).
- Fabricated data: n/a.
- Personal data: clean.
- Destructive data changes: none; apply is only further restricted.

## Strengths
- Keeps fmt/validate on every PR rather than switching the whole workflow to dispatch-only.
- No new secret or permission.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None in this diff. Out of scope and filed as #3699: the Apply step auto-applies on push to `main`, which conflicts
with `AGENTS.md` "Cloud infrastructure: only the owner changes it" once OIDC is configured.
### 🔵 Nits / suggestions (Minor)
- The workflow is disabled in the Actions settings, so this PR's own run could not demonstrate the skip. Verified
  instead from run 49425933043: Format check, Init and Validate succeeded and only Plan failed, which is the step now
  gated. The `vars` context is valid in `jobs.<id>.env`, and YAML parses.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `ci/3584-…`, `Closes #3584`, issue has the four parts |
| Conventional Commits | yes | co-author trailer present |
| No fabricated data | n/a | |
| New Python in `packages/` | n/a | |
| Cloud infrastructure | yes | no apply, plan or resource change; apply only narrowed |
| Docs | n/a | behaviour documented in the workflow header comment |
| Tests | n/a | workflow config; verified against the failing run's step results |

## Test Coverage
YAML parsed locally; step results of the failing run read through the Actions API. No Terraform run here.

## Verdict
approve-with-nits. Ready to merge once required checks are green; the owner re-enables the workflow when OIDC exists.
