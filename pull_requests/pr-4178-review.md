---
pr: 4178
branch: feat/4177-dev-site-ship-workflow
title: "feat(hosting): ship a branch to the dev site from GitHub, with no stored password"
author: jcbowyer
reviewed_at: 2026-12-17
head_sha: f35e37f6a582cdc0fb68ea4587342453824b81dd
reviewer: coordinator (the session that wrote the change; no subagent reviewer in this cloud session)
verdict: approve-with-nits
---

# PR Review: feat(hosting): ship a branch to the dev site from GitHub, with no stored password

## Summary
Adds a manual GitHub workflow (`dev-site-ship.yml`) that builds any branch into the dev site image, pushes it to the
registry, points `ca-opennav-nonprod-eastus-001` at it and waits until `/api/health` reports the new version. It signs
in with GitHub's OIDC token through a new user-assigned identity and federated credential (`dev_site_ship.tf`), so no
password or client secret exists. The identity can push to the registry, update only the dev site app, and join the
Container Apps environment. Nothing applies on merge; the owner applies the Terraform and sets three GitHub
environment variables once. The workflow has not run yet (it can't before set-up), so this is reviewed by reading and
by static checks. Verdict: approve with nits.

## Scope of Change
- Files changed: 6 (+347 / -0)
- Areas touched: ci, infra (Terraform), packages (tests), web_docs
- Commits: f35e37f feat(hosting): ship a branch to the dev site from GitHub, with no stored password
- Range reviewed: `17d8671..f35e37f`

## CI Status
| Check | Status |
|---|---|
| PR conventions (linked issue) | ✅ success |
| CodeQL (actions, javascript-typescript) | ✅ success |
| Backend Tests, API Types, Frontend Build, Documentation Build | ⚪ cancelled about 40 s after start (setup steps), not failed; rerun on the review commit |
| Docker Build Test | ⚪ cancelled (not required) |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean. The only hits are the words "secret", "token" and "OIDC" in comments, docs and tests. The workflow
  uses `vars.*` only (a test asserts no `secrets.`); the client, tenant and subscription ids aren't secret.
- **Fabricated data in a served path:** clean. Nothing under `api/` or `web_app/src/` changes.
- **Personal data:** clean.
- **Destructive or bulky data changes:** clean. The Terraform only creates (one identity, one federated credential,
  one custom role, three role assignments); no deletions, `prevent_destroy` untouched.

## Strengths
- No stored credential: OIDC with a subject pinned to `repo:getcommunityone/open-navigator:environment:nonprod`.
- Least privilege: Contributor on the dev site app only (not the resource group), AcrPush on the registry, and a custom
  role with the single `managedEnvironments/join/action`.
- `inputs.ref` reaches shell scripts only through `env`, never `${{ }}` interpolation (tested).
- Names, tag format and `APP_VERSION` match `hosting.azure.dev_site`, so the CLI and the workflow ship the same image.
- The job fails loudly when set-up is missing or the new version never answers.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
- `.github/workflows/dev-site-ship.yml:89-106`: the map files are copied from the image the dev site runs now. If an
  image ever ships without them, every later ship stays gray until someone ships from a machine that has them. The
  step warns in that case; a durable source for the map files (#1189) would remove the dependency.
- `.github/workflows/dev-site-ship.yml:50`: anyone with write access can dispatch the workflow from a branch whose copy
  of the workflow is changed, and it runs with the ship identity. The identity's reach is small (dev app, registry
  push), and that's the same trust as repo write, but adding the owner as a required reviewer on the `nonprod`
  environment (the docs mention it as optional) closes it.
- `infra/azure/services/dev_site_ship.tf`: not `terraform validate`d or planned here (registry.terraform.io is blocked
  in this session). The owner's plan should show exactly 6 creations and nothing else, as the docs say.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | ✅ | `feat/4177-...`, `Closes #4177`; the issue has the four parts, Story OPS-2.2, Jira SCRUM-2530 |
| Conventional Commits | ✅ | Co-author trailer present |
| No fabricated data | ✅ | |
| New Python in `packages/` | ✅ | Only a test in `packages/hosting/tests`; nothing in `scripts/` |
| dbt for transformations | n/a | |
| Naming / Keys / Calendar years | n/a | |
| Scope label matches filter / Match evidence | n/a | |
| Docs | ✅ | `web_docs/docs/development/azure-services.md`, "Ship from GitHub (#4177)" |
| Telemetry and logging | n/a | No FastAPI or package code |
| Tests | ✅ | 9 static tests on the workflow and Terraform |
| Shared libraries | ✅ | `packages/hosting` tests run |
| Agents never apply | ✅ | No apply anywhere; the workflow updates the dev app image only, as the existing `hosting.azure.dev_site ship` does |

## Test Coverage
Run locally: `pytest packages/hosting/tests/test_dev_site_ship_4177.py packages/hosting/tests/test_dev_site_3843.py`
(23 passed), `ruff check` (clean), `actionlint .github/workflows/dev-site-ship.yml` (clean),
`terraform fmt -check -recursive infra/azure` (clean). Not run: `terraform validate`/`plan` (no registry access) and
the workflow itself (needs the owner's one-time set-up). The first real run is the end-to-end test.

## Verdict
approve-with-nits. Merge once the required checks are green. Merging changes nothing in Azure; the owner applies the
Terraform and sets the three `nonprod` environment variables before the first run.
