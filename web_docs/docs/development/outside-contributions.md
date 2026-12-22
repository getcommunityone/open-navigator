---
title: Outside contributions
sidebar_label: Outside contributions
description: Who can get a pull request merged, and how the Trusted author check enforces it (#4510).
---

# Outside contributions

**Decision (owner, 2026-12-18, #4510):** only the owner merges a pull request from someone outside the org. Agents
never do.

## Why

The standing rule (#758) lets an agent merge any pull request that is green and reviewed. Until December 2026, that
covered fork PRs from strangers too, and four were merged that way:

- #942, CI title handling (a real security fix);
- #2590, timeline captions;
- #3582, test isolation;
- #4343, dbt tests, reverted in #4490.

None of the four did harm, but the owner wants no outside changes landing without their own review.

## Who counts as trusted

GitHub's `author_association` on the pull request decides:

| Author | Passes |
| --- | --- |
| `OWNER`, `MEMBER` (org member) or `COLLABORATOR` | Yes |
| A trusted approver (`TRUSTED_APPROVERS`, today `jcbowyer`), whatever the association | Yes (#4591) |
| A bot account (Dependabot, Copilot) | Yes |
| Anyone else (`CONTRIBUTOR`, `FIRST_TIME_CONTRIBUTOR`, `FIRST_TIMER`, `NONE`) | Only after the owner adds `external-approved` |

GitHub reports the owner as `CONTRIBUTOR` on the org's pull requests while their org membership is private, so the
association alone failed the owner's own pull requests (#4591). The approvers are therefore trusted as authors too.
When the event payload says `CONTRIBUTOR` or `NONE`, the check asks the REST API for the pull request's
`author_association` before it fails (#4598). An outside author still needs `external-approved`.

## The `Trusted author` check

`.github/workflows/author-trust.yml` runs `.github/scripts/author_trust.py` on every pull request. It runs on
`pull_request_target`, so GitHub uses the base branch's copy of the workflow and the script. It checks out only the base
branch, never the pull request's code, and its token is read-only. A fork therefore can't edit the check to pass.

For an outside author, the check reads the pull request's label events:

- It passes only if a trusted approver added `external-approved`. The approvers are listed in the workflow's
  `TRUSTED_APPROVERS` setting, today `jcbowyer`.
- The label added by anyone else doesn't count.
- If the label is removed, the approval is gone.

**What the owner does with an outside PR:**

1. Read the diff, especially any change under `.github/`, to `AGENTS.md`, or to code on the site, the API or the data.
2. If it should land, add `external-approved`, then merge it yourself.
3. If more commits arrive after the label was added, review them too: the label stays, so remove and re-add it if you
   want a fresh look recorded.

**Agents** treat a failing `Trusted author` check as blocking. They never add the label, approve the PR or merge it.

## The Actions policy that lets it run (#4591)

GitHub blocks `pull_request_target` in public repositories by default. Until an Actions policy allowed it, every run of
the check ended in `startup_failure` (55 runs on 2026-12-18) and no pull request was checked. The repository policy
"Trusted author gate may run on pull_request_target" (Settings → Actions → Policies, id 35830) allows that event for
`.github/workflows/author-trust.yml` only. No other workflow may use `pull_request_target`. A new one would need its own
policy, and the owner's yes, because a workflow on that event runs with the base branch's token next to a stranger's
pull request.

## Required on `main`

At the owner's request (2026-12-18, #4591), `Trusted author` is a required status check on `main`, next to the four
build and test checks, so even an admin merge stops at it. Settings → Branches → `main` → Require status checks.

Settings → Actions → General is set to "Require approval for all external contributors" (2026-12-18), so CI doesn't
run a stranger's pull request until the owner has looked at it.
