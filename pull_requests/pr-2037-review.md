---
pr: 2037
branch: fix/672-profile-menu-data-explorer
issue: 672
verdict: approve
reviewer: Antigravity (research subagent rubric review)
date: 2026-12-06
---

# PR #2037 Review — `fix(web): show Data explorer in a separated profile menu section with active highlight`

## Verdict
`approve` — Zero blocking or should-fix findings. Documentation nit (mentioning `isDataExplorerPath(pathname)` in `web_docs/docs/guides/site-navigation.md`) addressed in this commit.

## Scope
- `web_app/src/utils/navActive.ts`: add pure `isDataExplorerPath(pathname)` helper matching `/data-explorer` and subpaths without matching sibling prefixes.
- `web_app/src/components/SiteHeader.tsx`: keep main header `navItems` unchanged per owner clarification on #672; place **Data explorer** in its own separated **Explore** section inside both the signed-in profile dropdown and signed-out account dropdown, opening `DATA_EXPLORER_ENTRY` and highlighting with `aria-current="page"` under `/data-explorer`, with a top divider above **Sign out**.
- `web_app/src/utils/navActive.test.ts` & `web_app/src/components/SiteHeader.profileMenu.test.ts`: unit and structure regression tests.
- `web_docs/docs/guides/site-navigation.md`: document the profile/account menu placement and `isDataExplorerPath`.

## Mandatory Scans (`.claude/review-rubric.md`)
- Secrets: Pass.
- Fabricated data in served paths: Pass.
- Personal data / privacy & data ethics: Pass.
- Destructive or bulky data changes: Pass.
- Repo rules (`AGENTS.md` / `CLAUDE.md`): Pass (`Closes #672`, Conventional Commits, valid branch name, governed doc updated in same PR).

## Verification
- `vitest run src/utils/navActive.test.ts src/components/SiteHeader.profileMenu.test.ts src/components/SiteHeader.revealSelected.test.ts`: 15 passed.
- `eslint ... --max-warnings 0`: 0 errors, 0 warnings.
- `tsc --noEmit`: passed.
