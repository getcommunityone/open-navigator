---
pr: 5090
branch: docs/1620-cold-cache-moves
title: "docs(data): how to move cold files to Drive safely, and where the lost ones stand"
author: jcbowyer
reviewed_at: 2026-12-22
reviewer: claude-code
head_sha: 955730b152976fa6ff41c31c9504005cac89630a
verdict: approve-with-nits
---

# PR Review: docs(data): how to move cold files to Drive safely, and where the lost ones stand

Reviewed by the session that wrote it; no second reader.

## Scans

Secrets, fabricated data, personal data, neutrality, destructive data changes: nothing found. Docs only. No email address is written.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The Drive figures were read once, on 2026-12-21, by file name and size. Checksums were not compared again.

## Verdict

Approve with nits.
