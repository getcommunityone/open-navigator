---
pr: 2388
issue: 2385
branch: docs/2385-cloudflare-runbook
title: "docs(deployment): Cloudflare in front of the Space, with a US/Canada challenge and edge caching"
author: jcbowyer
reviewed_at: 2026-12-07
reviewer: claude-code (/pr-review)
verdict: approve
---

# PR Review: docs(deployment): Cloudflare in front of the Space, with a US/Canada challenge and edge caching

## Summary

An owner runbook (`web_docs/docs/deployment/cloudflare.md`) for Cloudflare's free plan in front of the Hugging Face Space:
DNS move, SSL, proxy, a US/Canada Managed Challenge, an edge Cache Rule tied to #2384's headers, and Bot Fight Mode off.
It's linked from `development/rate-limits.md`. Docs only.

## Rubric

- **Issue first / branch / PR body:** #2385 has all four parts; the branch and `Closes #2385` match.
- **Docs rules:** kebab-case file in `web_docs/docs/deployment/`, with YAML frontmatter.
- **Accuracy:**
  - The figures (15K Singapore, 3K China, 2K US) are the owner's Analytics screenshot.
  - The 5 GB transfer limit is from Neon's docs and the owner's console.
  - The page says plainly that Hugging Face doesn't document custom-domain behaviour behind a proxy. It gives a check and
    an undo for every step, so it doesn't overstate what's known.
- **Safety:**
  - Mail records stay on DNS only, and step 1 has the owner compare records before moving nameservers. That's the step
    most likely to break email.
  - The Cache Rule uses "bypass cache if not present", so answers to signed-in requests (no `Cache-Control` from the API)
    are never cached at the edge.
- **Privacy:** country rules use Cloudflare's own geolocation; we collect nothing new.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None.

### 🔵 Nit (Minor)

- The step 4 expression and the step 5 Edge TTL option are written from Cloudflare's current dashboard wording, which
  Cloudflare changes from time to time. If a label differs, the meaning to look for is "country not in US/CA → Managed
  Challenge" and "honour origin cache headers, bypass when absent".

## Verdict

**approve**
