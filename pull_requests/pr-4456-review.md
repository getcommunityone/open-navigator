---
pr: 4456
branch: cursor/fix-4190-drop-person-address-bridge-c8ad
title: "fix(dbt): remove private person-to-address MDM bridge (#4190)"
author: cursor-agent
reviewed_at: 2026-12-18
reviewer: coordinator (cloud overnight worker)
verdict: approve
---

# PR Review: fix(dbt): remove private person-to-address MDM bridge (#4190)

## Summary

Removes `mdm_bridge_person_address` because linking private parcel owners to home addresses in gold breaks
`AGENTS.md` privacy rules. The join was also broken (`id#owner_index` vs `id`), so the mart never matched; fixing
it would have created the privacy harm. The decision is written under `web_docs/docs/development/`, related MDM
comments and docs are updated, and the #1825 protected-tag test treats the model as retired. Verdict: approve.

## Scope of Change

- Files changed: 12 (+73 / −112)
- Areas touched: dbt_project / web_docs / packages (hosting test)
- Commits:
  - `c9108d65c` fix(dbt): remove private person-to-address MDM bridge (#4190)
- Range reviewed: `origin/main..HEAD`

## CI Status

| Check | Status |
|---|---|
| Required checks | pending at review time (just opened) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean
- Fabricated data in a served path: clean (docs/dbt only)
- Personal data: clean — this PR *removes* a path that would enrich private people with home addresses
- Nonprofit / neutrality: clean
- Destructive or bulky data: clean — deletes a dbt model from the repo only; does not drop warehouse tables

## Strengths

- Decision matches the binding privacy rule and is recorded on a governed docs page.
- RETIRED pattern matches the ordinance retirement for the #1825 tag test.
- Leaves org↔address and person↔jurisdiction alone; scope stays on the privacy hazard.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- Owner may still need to `DROP TABLE` a leftover warehouse relation; the decision page already says so.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | Closes #4190; issue has four parts |
| Conventional Commits | yes | |
| No fabricated data | yes | |
| New Python in packages/ | n/a | |
| dbt for transformations | yes | removes a bad mart |
| Privacy | yes | core reason for the change |
| Docs with the change | yes | decision + privacy + MDM docs |
| Tests | yes | hosting protected-tag test updated |

## Test Coverage

- Ran #1825 protected-tag assertions locally: plan 315, tagged 310, `mdm_bridge_person_address` in RETIRED, both tests OK.
- No warehouse: did not run `dbt build` for this model (it is deleted).

## Verdict

**approve** — privacy decision is correct, removal is complete in-repo, and the tag test stays green.
