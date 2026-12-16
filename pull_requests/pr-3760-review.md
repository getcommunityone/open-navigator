---
pr: 3760
branch: ci/3754-terraform-plan-review
title: "ci(azure): show every Terraform plan in plain words on the run, the PR and an artifact"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: subagent (general-purpose, read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: ci(azure): show every Terraform plan in plain words on the run, the PR and an artifact

## Summary

Adds the plan side of the owner's "visual admin screen" ask (#3754, follow-up to #3699). The plan step saves `tfplan`, and
`python -m hosting.azure.terraform_plan_summary` writes a one-line count plus one row per resource, with replace and
destroy first (🔴) and what each loses. The summary goes to the job summary, one PR comment and the `terraform-plan`
artifact (`summary.md`, `summary.json`). The PR is stacked on #3753, and the apply step is unchanged from it.

**Merge policy:** this PR changes the workflow that touches Azure (AGENTS.md, "Cloud infrastructure"), so an agent
does not merge it. It waits for the owner, after #3753.

## Scope of Change

Own commits only (`50ae42a`, `af94f29`, and this review); #3753's two commits show in the diff until it merges.

- `.github/workflows/azure-subscriptions.yml`: plan `-out=tfplan`, state-backend check, summary, artifact, PR comment
- `packages/hosting/src/hosting/azure/terraform_plan_summary.py` (new CLI), with tests and fixtures under `packages/hosting/tests/`
- `tests/test_azure_workflow_plan_review_3754.py`
- `web_docs/docs/development/terraform-plan-review.md` (new), `web_docs/sidebars.ts`, `infra/azure/README.md`

## CI Status

Required checks run on the head commit; see the PR's Checks tab. Locally: 59 tests passed (summary, both workflow
tests including #3753's, `test_pr_conventions.py`, `test_transcript_blobs.py`), `actionlint` and `ruff` are clean. The
Azure plan steps themselves skip until the OIDC variables exist (#3698's guard), so they have not run on GitHub.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean. Neither `tfplan` nor `terraform show -json` is uploaded (public repo; both hold state
  values in plain text). `plan.json` lives in `$RUNNER_TEMP` and is deleted after the summary. The summary uses only
  addresses, types, a fixed loss table and `replace_paths`.
- Fabricated data: none. Fixtures stay in tests; an unknown resource type says "check what it holds" instead of guessing.
- Personal data: none.
- Destructive data changes: none. No apply path is added or changed; every `prevent_destroy` stays (a test checks).

## Strengths

- It fails closed. Danger rows come first, an unknown type never claims nothing is lost, and an unknown action list
  stops the run instead of disappearing.
- It handles the public-repo risk: the artifact holds addresses and types only, and the reason is in the workflow
  header and the doc.
- The local-state warning tells the owner that today's CI plan isn't the real change.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

Both were found by the reviewer and fixed in `af94f29`:
- ~~An `import` block with no other change read as a no-op, so the summary could say "No changes" while the apply still
  writes state (`infra/azure/imports.tf` has two).~~ It is now an `import` row and count.
- ~~A `removed { destroy = false }` block's `forget` action raised and failed the whole summary.~~ It is now a `forget` row.

### 🔵 Nits / suggestions (Minor)

- ~~Deposed objects showed as a second identical destroy row.~~ They are labelled `(deposed)` (fixed).
- ~~Doc: the local example's `PYTHONPATH` broke after `cd`; the PR comment was described as on every run.~~ Fixed.
- ~~The trigger paths missed `hosting/azure/__init__.py`.~~ Fixed.
- The backend check greps for a `backend "` block: a `cloud {}` block would read as local, and `backend "local"` as
  remote. It's correct for today's tree. A Terraform-native check after `init` would be sturdier. Left as is.
- `summary.json` counts gained `import` and `forget` beyond the issue's contract; agile-navigator's reader accepts them.

## Repo-Rule Compliance

| Rule | Status |
|---|---|
| Issue first | ✅ `ci/3754-…`, `Closes #3754` / `Refs #3699`; #3754 has the four parts plus a dated scope line; follow-up #3759 filed |
| Conventional Commits | ✅ with co-author trailer |
| No fabricated data | ✅ |
| New Python in `packages/` | ✅ `python -m hosting.azure.terraform_plan_summary`; nothing in `scripts/` |
| dbt / naming / keys / years / scope / match evidence | n/a |
| Docs | ✅ `web_docs/docs/development/terraform-plan-review.md`, kebab-case, frontmatter, in the sidebar |
| Telemetry and logging | ✅ `loguru` |
| Tests | ✅ create, update, replace (both orders), destroy, import, forget, deposed, read, no-op, empty, unknown type; workflow shape |
| Shared libraries | ✅ new module only; `hosting.azure` tests run. The heavier hosting tests need pandas and weren't run locally; CI runs them |
| Cloud infrastructure (AGENTS.md) | ✅ no apply, destroy or state command run; apply step untouched; not agent-merged |

## Test Coverage

Unit tests on fixture plan JSON cover every Terraform action, plus the rendering (order, 🔴, loss text, forced-by,
pipe escaping, local-state warning) and the CLI's two outputs. A workflow test pins `-out=tfplan`, the summary step,
the artifact contents, the single PR comment and the OIDC guard.

## Verdict

**approve-with-nits.** Nothing blocking. #3753 merged on 2026-12-15. Re-checked on 2026-12-16 with main merged in: the
`AGENTS.md` change is already on main, a merge still changes nothing in Azure, and 26 tests pass. The owner asked for this
PR to be merged (2026-12-16).
