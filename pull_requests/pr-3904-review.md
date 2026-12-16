---
pr: 3904
branch: feat/3843-azure-dev-site
title: "feat(hosting): run a dev copy of the public site in Azure Container Apps (#3843)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (the same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: feat(hosting): run a dev copy of the public site in Azure Container Apps (#3843)

## Summary

Adds a dev copy of the public site: the Azure resources, a package CLI that prepares, builds, pushes and ships it, a
"don't index this copy" switch in the start script, and docs. Merging it changes nothing in Azure, because only the
owner puts it in place. The image was built and run locally. It has not run in Azure. Approve with nits.

This replaces the automated review, which asked for changes over one pattern match. That match is a false alarm (see
Scans).

## Scope of Change

- Files changed: 8 (+589 / -2)
- Areas touched: infra, packages (hosting), .huggingface, Makefile, web_docs
- Commits: 48e56e4da feat(hosting): run a dev copy of the public site in Azure Container Apps (#3843)
- Range reviewed: `origin/main...cb890ebe1`

## CI Status

| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. The automated scan matched `dev_site.py` lines `DATABASE_SECRET = "dev-site-database-url"` and
  `SIGNING_SECRET = "dev-site-jwt-secret-key"`. Both are names of vault entries, not values. Real values come from the
  local `.env` or are generated, and reach `az` on standard input. Test values are made up (`example.test`).
- **Fabricated data:** clean; no served figures.
- **Personal data:** nothing new in the repo. The dev database branch starts as a copy of production, accounts
  included, and the docs and the PR say so.
- **Destructive changes:** none. The preview shows nine new resources and no change, replacement or deletion.
  `prepare` keeps a branch that exists.

## Strengths

- `prepare` stops before saving anything if the dev database host is the live one.
- The image is built from a clean export of the commit, so uncommitted or private files can't get into it.
- The site's identity can read only its own five secrets, not the whole vault.
- The health probes never touch the database, so they can't keep it awake and billing.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- The dev site shares production's database password until the branch gets its own role.
- The admin tools haven't been tried signed in on the built image.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Pass | `Closes #3843`; the dropped `dev_site_image_tag` variable has a dated note on the issue |
| Conventional Commits | Pass | |
| New Python in `packages/` | Pass | `python -m hosting.azure.dev_site` |
| Cloud infrastructure | Pass | only the owner runs `make deploy-dev-site`; the PR lists every resource in plain words |
| Docs | Pass | `azure-services.md`, "The dev site (#3843)" |
| Telemetry and logging | Pass | loguru |
| Tests | Pass | 10 new |

## Test Coverage

The 10 new tests passed again after merging main. They cover the live-host stop, secrets staying out of command lines,
the second run keeping the sign-in key, and the no-index switch. The local image run was healthy in 22 seconds at about
330 MB. Not covered: anything in Azure itself.

## Verdict

approve-with-nits: merge once the required checks are green.
