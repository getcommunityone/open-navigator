---
pr: 4027
branch: fix/4011-dev-site-registry-build
title: "fix(hosting): build the dev site's image in the registry instead of pushing it (#4011)"
author: jcbowyer
reviewed_at: 2026-12-15
reviewer: coordinator (the same session that wrote the change)
verdict: approve-with-nits
---

# PR Review: fix(hosting): build the dev site's image in the registry instead of pushing it (#4011)

## Summary

Sends the source to the registry and builds the image there, because the finished image is too big to send from the owner's machine. Approve with nits.

## Scope of Change

- Areas touched: packages (hosting), Makefile, web_docs
- Range reviewed: `origin/main..87d250a59`

## CI Status

| Check | Status |
|---|---|
| Required checks | read on the head commit before merge |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- **Secrets:** clean. Only committed files and the map files are sent, and a test covers it. No secret is in the build file.
- **Fabricated data:** none.
- **Personal data:** none.
- **Destructive changes:** none. The Terraform files are unchanged.

## Strengths

- The new step was run against the real registry, and the image is there.
- A failed build stops the command before the site is created or changed.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- A build reuses no earlier layers, so each version adds about 1.9 GB to the registry. It includes 10 GB, then $0.10 per GB a month.
- The base images come from Docker Hub, which can refuse downloads when it is busy. Running the command again is safe.
