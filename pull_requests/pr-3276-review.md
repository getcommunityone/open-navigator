---
pr: 3276
branch: fix/2604-hero-title-at-once
title: "fix(home): hero title shows at once with neutral words, data words swap in (#2604)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 52500d87aaf68e4fa60ce998ea40ec2433716bbd
verdict: approve
---

# PR Review: fix(home): hero title shows at once with neutral words, data words swap in (#2604)

## Summary

Automated review (#648) for PR #3276 on `fix/2604-hero-title-at-once`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/components/home/HomeTopicStoryCard.tsx`
- `web_app/src/utils/heroTitle.test.ts`
- `web_app/src/utils/storyCaption.ts`
- `web_docs/docs/guides/data-stories.md`

## CI Status

See the PR checks on `52500d87aaf6`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets / credentials: clean (heuristic)
- Fabricated data / personal / destructive: see findings

## Strengths

- Automated scans found no secret/credential patterns in added lines.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

None from automated heuristics.

### 🔵 Nit (Minor)

None from automated heuristics.

## Verdict

**approve**

## Coordinator review

- The neutral title ("What <place> said about <topic>") states no claim and carries no basis, so no ⓘ is needed (AGENTS.md "Prove every claim"). The data title replaces it in the same H1 once the facts arrive. `aria-busy` stays on while pending.
- `visibility: hidden` is removed, so the page's main heading is there from the first paint.
- Nit, not blocking: the reserved height is two lines. If the data title fits on one line, content below can move up a little when it swaps in. That is still better than the old blank heading. A later polish could measure it.
- 330/330 vitest pass. CI's Frontend Build checks types. The before/after timing was not re-measured, because the sub-agent stopped on a network error. The behaviour change is structural: the H1 no longer waits on the request chain.

Verdict: approve-with-nits.
