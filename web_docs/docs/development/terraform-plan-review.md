---
title: Terraform plan review
description: How the owner reads every Azure Terraform plan in plain words before anything is applied, and where the plan is shown.
---

# Terraform plan review

Decided December 15, 2026, by the owner: "We need some sort of visual admin screen that makes this easy and clear."
Logged in [#3754](https://github.com/getcommunityone/open-navigator/issues/3754), a follow-up to
[#3699](https://github.com/getcommunityone/open-navigator/issues/3699).

On December 14, 2026 an agent applied a saved plan the owner hadn't seen, and it replaced 15 Azure resources
([#3613](https://github.com/getcommunityone/open-navigator/issues/3613),
[#3627](https://github.com/getcommunityone/open-navigator/issues/3627)). The rule since then
(`AGENTS.md`, "Cloud infrastructure: only the owner changes it"): agents never apply, and the owner sees every plan, in
plain words, first.

## What runs when

The workflow is `.github/workflows/azure-subscriptions.yml`.

| Event | What it does |
|---|---|
| Pull request touching `infra/azure/**` | Checks, plans, shows the plan in plain words. Applies nothing. |
| Push to `main` (a merge) | Same as a pull request. Applies nothing ([#3699](https://github.com/getcommunityone/open-navigator/issues/3699)). |
| Manual run with `apply` ticked | The only route to an apply in CI. Only the owner starts it. |

Until the repository variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID` and `AZURE_SUBSCRIPTION_ID` are set
([#3584](https://github.com/getcommunityone/open-navigator/issues/3584)), the workflow checks the format and validates,
then skips the plan and apply ([#3698](https://github.com/getcommunityone/open-navigator/issues/3698)).

## Where to read a plan

Every plan run shows the same summary on its run page and in its artifact. A pull request also gets it as a comment:

1. **The run page.** Actions → *Azure Subscriptions (Terraform)* → the run. The summary is at the top.
2. **The pull request** (pull requests only, not a push to `main`). One comment that starts "Terraform plan:". Each push updates that comment instead of adding a
   new one.
3. **The "Cloud changes" admin page** in agile-navigator. It lists recent plan runs from the run's artifact
   `terraform-plan`, links each to its run page, and approves nothing itself.

## How to read the summary

The summary opens with a one-line count, for example:

> **Terraform plan: 2 create, 1 update in place, 1 replace, 0 destroy**

Then there's one row per resource the plan touches:

| Column | Meaning |
|---|---|
| 🔴 | This change deletes something. Read these rows before anything else. |
| Action | *create*, *update in place*, **replace = delete then create**, **destroy**, *import into state* (an `import` block: nothing changes in Azure) or *forget* (a `removed` block: Terraform stops managing it and nothing in Azure is deleted). |
| Address | The resource in the Terraform code, for example `azurerm_storage_account.data`. |
| Type | The Azure resource type. |
| What it loses | For a replace or destroy, what goes with it: the data, a verified domain, DNS values, secrets, access. A replace also says which setting forces it. |

Replace and destroy rows come first. A replace is a delete followed by a create: whatever the resource held is gone
unless it's backed up elsewhere. For a resource type the summary doesn't know yet, it says "Check what it holds
before approving" rather than guessing that nothing is lost.

"No changes. Azure already matches the code." means the plan does nothing.

### "The state is local, so this plan isn't the real change"

The Terraform state lives on the owner's machine today: the `backend "azurerm"` block in `infra/azure/versions.tf` is
commented out. CI then plans against an empty state, so every resource shows as a create. When the summary carries this
warning, don't apply from CI. Apply from the machine that holds the state (`make deploy-infra`), or move the state to
the remote backend first. Moving state is the owner's job: agents run no `terraform state` command.

## What the artifact holds

The artifact `terraform-plan` (kept 90 days) holds `summary.md` and `summary.json`: resource addresses, types,
actions and what a replace or destroy loses. It doesn't hold `tfplan` or `terraform show -json` output. This
repository is public, any signed-in GitHub user can download a public repository's artifacts, and a plan file holds
state values in plain text (storage keys, connection strings). An encrypted saved plan is part of
[#3759](https://github.com/getcommunityone/open-navigator/issues/3759).

`summary.json`, read by the admin page:

```json
{
  "schema_version": 1,
  "counts": {"create": 2, "update": 1, "replace": 1, "destroy": 0, "read": 0, "no_op": 5},
  "changes": [
    {"address": "azurerm_storage_account.data", "type": "azurerm_storage_account", "action": "replace",
     "danger": true, "loses": "Every blob, file and table in the account ...", "forced_by": ["location"]}
  ],
  "commit_sha": "…",
  "state_backend": "local"
}
```

The summary comes from `python -m hosting.azure.terraform_plan_summary` (`packages/hosting`). Run it on a plan of
your own:

```bash
(cd infra/azure && terraform plan -out=tfplan && terraform show -json tfplan > /tmp/plan.json)
PYTHONPATH=packages/hosting/src python -m hosting.azure.terraform_plan_summary /tmp/plan.json
```

## Next: approve before apply

[#3759](https://github.com/getcommunityone/open-navigator/issues/3759) puts the apply in a job behind a GitHub
environment, `azure-production`, that waits for the owner's approval, and applies the exact saved plan the owner read
rather than a fresh one. When it lands, the owner creates the environment once:

1. Settings → Environments → **New environment** → name it `azure-production`.
2. Tick **Required reviewers** and add the owner.
3. Tick **Prevent self-review**.
4. Under **Deployment branches and tags**, choose **Selected branches** and add `main`.
5. Save. Then add the repository secret `TF_PLAN_ENCRYPTION_KEY` (a long random passphrase).

Set the OIDC variables (#3584) last, once the environment exists.
