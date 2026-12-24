---
pr: 5192
issue: 5190
verdict: approve-with-nits
---

# Review — PR #5192

## Summary
- Documents settled Muse Wonder tokens, Radix primitive adoption, navigation/scroll flow, and consistent civic vocabulary in `web_docs/docs/development/design-system-decisions.md`.
- Adds 4 lightweight Radix UI primitives (`popover`, `dialog`, `tabs`, `accordion`) styled purely with existing Muse Wonder Tailwind tokens, plus unit tests following the repo's `renderToStaticMarkup` convention.
- Adds `web_app/e2e/tier1-gate.check.mjs` for deterministic desktop/tablet/phone layout and `NEUTRAL_LINE` checks.

## Checks
- **Neutrality & privacy:** Matches `NEUTRAL_LINE` word-for-word; documents strict `First L.` resident privacy rule. No blocking issues.
- **Content safety:** No third-party unfiltered content added.
- **Minimal diff:** Zero changes to existing production routes, logos, fonts, or colors.
- **Tests:** `vitest` 4/4 passed; `tsc --noEmit` passed.

## Nits
- Existing components (`SiteHeader`, `SearchBrowse`, `StoryCard`) are not migrated onto the new `src/components/ui/` wrappers yet — do that incrementally in follow-up PRs as each page is touched.
- Wire `e2e/tier1-gate.check.mjs` into the frontend Playwright CI job once verified against a fresh preview build.
