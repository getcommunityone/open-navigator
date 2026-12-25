---
pr: 5356
branch: docs/5355-update-the-dev-site-wording
title: "docs(agents): putting something on the dev site is an update, not shipping"
author: jcbowyer
reviewed_at: 2026-12-25
reviewer: coordinator (the session that wrote the change; no second reader)
verdict: approve-with-nits
---

# PR Review: docs(agents): putting something on the dev site is an update, not shipping

## Blocking

None. It changes `AGENTS.md`, so it waits for the owner to merge.

## Checked

- `ship` still works as the old name of `update`; a test runs both.
- `make deploy-dev-site` calls `update`, and its order test passes.
- No Terraform resource, output or GitHub variable changed: the one `.tf` edit is a comment.
- The hosting package's tests pass (323 passed, 3 skipped).

## Nits

- The workflow's file name, job id and `dev_site_ship` names keep the old word, so links and Azure stay as they are.
