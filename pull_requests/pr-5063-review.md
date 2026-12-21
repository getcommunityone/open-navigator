---
pr: 5063
branch: fix/5062-discover-offload-safe
title: "fix(infra): plan no Discover offload resource by default, and drop the script's automatic approval"
author: jcbowyer
reviewed_at: 2026-12-21
reviewer: claude-code
head_sha: 6c8c853101927f39e429b2b03d6d43ecaa262188
verdict: approve-with-nits
---

# PR Review: fix(infra): plan no Discover offload resource by default, and drop the script's automatic approval

Read by an independent reviewer, then each finding was checked against the code.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

Fixed here: the docs now say what happens when the image is cleared after the resources exist.

### 🔵 Nit (Minor)

- The test counts five resources, so a sixth needs the number updated.
- `--run` uploads its file before it finds that the Azure job doesn't exist, and `--parallelism` has no effect. Both stay with #5062, which replaces the script.

## Verdict

Approve with nits.
