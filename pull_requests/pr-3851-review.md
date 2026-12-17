---
pr: 3851
branch: feat/3634-admin-container-app
title: "feat(infra): admin app Container App behind Microsoft sign-in, created only when an image is set"
author: claude (cloud worker 6)
reviewed_at: 2026-12-15
reviewer: general-purpose subagent (read-only, Terraform schemas) and coordinator
verdict: approve-with-nits
---

# PR Review: feat(infra): admin app Container App behind Microsoft sign-in

## Summary
This PR adds the first slice of #3634 (Refs). The Terraform in `infra/azure/services/agilenav.tf` defines the admin app as a Container App behind Container Apps authentication, owner only. Every resource has `count = 0` until `agilenav_image` is set, so merging changes nothing in Azure and a default plan is empty. The reviewer checked every argument and property against the azurerm 4, azuread 3, azapi 2 and `authConfigs@2024-03-01` schemas and found nothing that would fail validate. It raised one real risk: when the apply runs as a service principal, that principal, not the owner, becomes the one account let in. The fix adds `agilenav_owner_object_id`. Per AGENTS.md, a Terraform PR doesn't wait for the owner (#3699): the description lists every resource the plan would create. Verdict: approve-with-nits.

## Scope of Change
- Files: `infra/azure/services/agilenav.tf` (new), variables and outputs (root and module), `infra/azure/services.tf`, `web_docs/docs/development/azure-services.md`.
- Commits: the feature commit, a docs cost-row commit, and the owner-id fix.

## CI Status
| Check | Status |
|---|---|
| Terraform (azure-subscriptions.yml: fmt, init, validate, plan when configured) | see PR checks |
| Frontend Build / Documentation Build / Backend Tests / API Types | see PR checks |
| PR conventions | see PR checks |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets: clean. The two secrets are Key Vault references made by the owner and are never in state or code.
- Fabricated data: clean. The cost row is worked out from the plan's free grant and is labelled as an estimate.
- Personal data: clean.
- Destructive changes: none. No existing resource changes, and no `prevent_destroy` is touched.

## Strengths
- Gated on one variable, so a default plan is empty.
- Three locks on access: Easy Auth sends requests to the sign-in page, the Entra app requires assignment, and the allowed identities list only the owner.
- Follows the owner's 2026-12-15 decisions: zero copies when idle, TCP probes, `DB_POOL_MIN=0`, Lakebase.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
- Fixed. The owner was `data.azuread_client_config.current.object_id`. With `ARM_CLIENT_ID` set, that is the service principal, and the owner would be locked out. `agilenav_owner_object_id` now names the owner, and the docs say to pass it.
- Fixed (16 Dec 2026). The app was created public, and its sign-in can only be attached after the app exists, so it would
  have been open to anyone in between, and stayed open if that step failed. `agilenav_public` (default `false`) now keeps
  it off the internet until the owner has checked the sign-in.
### 🔵 Nits / suggestions (Minor)
- The first revision can fail while the new role assignments take effect. The docs now say to wait and apply again.
- Key Vault Secrets User is granted at vault scope, so the app can read every secret. The comment now says so. Scoping the role to the two secrets would need them to exist at plan time.
- `terraform validate` couldn't run in the cloud sandbox because the provider registry is blocked. CI runs it.

## Repo-Rule Compliance
| Rule | Status |
|---|---|
| Agents never apply; plan explained in plain words | ✅ no apply, and the plan is listed in the PR |
| `prevent_destroy` stays | ✅ untouched |
| Admin pages live in agile-navigator; hosting defined here | ✅ only hosting here, as the issue says |
| Docs with the change | ✅ `azure-services.md` |
| Conventional Commits, branch names issue | ✅ |

## Test Coverage
Terraform has no unit tests here. `terraform fmt -check` passes, and CI runs validate.

## Verdict
approve-with-nits. Merge once the required checks, including the Terraform job, are green. Applying it is the owner's step.
