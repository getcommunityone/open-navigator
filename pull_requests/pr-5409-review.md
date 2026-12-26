---
pr: 5409
branch: feat/2836-business-programs-ui
title: "feat(jobs): add Help for businesses list on Jobs and workforce story"
author: owner
reviewed_at: 2026-12-26
reviewer: antigravity
verdict: approve-with-nits
---

# PR Review: feat(jobs): add Help for businesses list on Jobs and workforce story

## Summary
Adds the "Help for businesses" list on the Jobs and workforce story (`#2836`), completing the UI layer over the existing `GET /api/funding/business-programs` API and generated `BusinessProgram` / `BusinessPrograms` types (data and API merged in `#5242`). Updates `web_app/src/api/fundingGrants.ts`, adds `BusinessProgramsList.tsx`, `HomeBusinessPrograms.tsx`, and `BusinessProgramsList.test.tsx`, mounts it in `HomeDataStories.tsx`, and notes the UI usage in `web_docs/docs/data-sources/business-programs.md`.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (Important, non-blocking)
None.

### 🔵 Nits / suggestions (Minor)
1. When `as_of` is `null` (empty state), `HowCalculated` omits the `As of` sentence cleanly; once `business_program` is populated in production, the formatted date appears automatically.
2. Live browser check on desktop/mobile was not run locally; static markup rendering and TypeScript checks cover the states and props.

## Verification
- `npx tsc --noEmit` (Node 24): exit 0.
- `npx vitest run src/components/home/BusinessProgramsList.test.tsx src/components/home/NonprofitGrantsList.test.tsx src/components/home/WorkforceFundersList.test.tsx`: 3 passed, 14 tests passed.
- GitHub Actions checks pending at review commit time.

## Scans
- Secrets: clean.
- Privacy / personal data: clean (public government agency programs only; no personal data).
- Security / safe links: `safeHttpUrl` restricts links to `http:` / `https:`; unsafe schemes render as plain text.
- Fabricated data / nonprofit neutrality: clean (visible `"A listing is not an endorsement."` notice; `HowCalculated` states the ordering is not a ranking and notes coverage gaps).

## Verdict
approve-with-nits.
