---
pr: 4733
branch: docs/3914-community-site-candidates
title: "docs(community): record 2026-12-19 candidate counts and pilot proposal"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: reviewer (read-only swarm agent)
verdict: approve
---

# PR Review: docs(community): record 2026-12-19 candidate counts and pilot proposal

## Summary
Docs-only update to `web_docs/docs/development/hosted-community-websites-design.md` (+122/-4) recording dated **2026-12-19** interim pre-`#2577` read-only `dev` warehouse counts across all 51 states/territories (`25,675` eligible; `815` with a record = `3.2%`), explaining the `9,285` township inflation, recommending `AZ` as the community-site pilot (with `GA`/`NJ`/`TX`/`AL` runner-ups), and proposing an empty-page rule for owner decision (`Refs #3914`).

## Scans
- **Secrets / Fabricated data / Neutrality / Privacy / Destructive changes / Owner gates:** Clean. Docs-only; measured language and factual counts; clearly labels interim pre-`#2577` status and leaves pilot state and empty-page policy to the owner.
- **Arithmetic audit (all 51 state/territory rows):** Clean. `0` invariant violations, `0` rounding errors; all row/column totals match (`25,675 = 13,244 + 12,431`, `815 = 8 + 807`, `9,285` gov townships missing `website_url`).
- **Conventions & sync:** Clean. Branch `docs/3914-community-site-candidates` (slug 25 chars), `Refs #3914`, Jira Attributes table (`CIV-6.5` / `SCRUM-1600` / `SCRUM-2460`), `jcbowyer` (`Trusted author` passed), no open-PR overlap.

## Verification
- Full diff, issue #3914, and table arithmetic invariants inspected directly.
- Author ran read-only SQL against local `dev` warehouse (`max(published_at) = 2026-12-16`).
- Wait for `Documentation Build (Docusaurus)` and remaining CI checks to pass green before merging.

## Findings

### Blocking
None.

### Should fix
None.

### Nits
- Confirm Docusaurus resolves anchor `#candidate-counts-and-pilot-recommendation-2026-12-19-pre-2577-3914` cleanly in CI.
