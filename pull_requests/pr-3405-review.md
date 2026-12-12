---
pr: 3405
branch: docs/3403-deck-status-figures
title: "docs(pitch): the status slide shows current warehouse counts, not a June snapshot"
author: jcbowyer
reviewed_at: 2026-12-12
reviewer: github-actions
head_sha: 903c9e226101442a644e2dc09ebcc67507d99ac1
verdict: approve
---

# PR Review: docs(pitch): the status slide shows current warehouse counts, not a June snapshot

## Summary

Automated review (#648) for PR #3405 on `docs/3403-deck-status-figures`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_docs/deck/slides/11-status.html`
- `web_docs/docs/pitch/full-text-and-notes.md`
- `web_docs/static/deck/index.html`

## CI Status

See the PR checks on `903c9e226101`.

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

## Agent review, 2026-12-12 (head after 10f1f7f4b)

Verdict stays **approve**.

- Scope grew to the new slide `12-counts.html` and the `12-close.html` → `13-close.html` rename (owner ask, logged on #3403).
- Every figure on slides 11 and 12 was counted in the warehouse on 2026-12-12 and names its table in the slide foot. No estimates or placeholders (CLAUDE.md "No Fabricated Data").
- Legislation counts all come from one table (`legislative_item`), so the state bill figure on slide 11 matches slide 12.
- Organizations are limited to those seen in a source in 2024 or later. The foot says so.
- No personal data: the counts only.
- `build-deck.mjs --check` passes. Screenshots of slides 11 and 12 at 1600×900 show nothing clipped.

Nits: none.
