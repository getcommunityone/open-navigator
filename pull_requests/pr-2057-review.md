---
pr: 2057
branch: chore/1714-remove-unused-story-conclusion
issue: 1714
verdict: approve
reviewer: Antigravity (research subagent rubric review)
date: 2026-12-06
---

# PR #2057 Review — `chore(stories): remove unused fixed 'America hates data centers.' headline and storyConclusion path`

## Verdict
`approve` — Zero blocking findings. The should-fix finding and all three nits from the read-only rubric review were addressed in this commit:
- Hardened `web_app/src/utils/storyStrongVerbGuard.test.ts` to inspect every `template: [...]` array outside `positionTemplate()` for `hates`/`loves`/`stanceVerb`/`copy.hates`/`copy.loves`, scan `.json` copy files (including `data/seo/story-copy.json`), handle escaped quotes in string literals, and scan JSX text nodes in `.tsx` files.
- Removed unused `StoryLevel` export from `web_app/src/utils/dataStory.ts`.
- Updated the stale cache-sharing comment and queryKey in `web_app/src/pages/DataStory.tsx`.
- Updated `web_docs/docs/development/story-statements-where-you-sit.md` to note `storyConclusion()` was superseded by `pickCaption()` / `positionTemplate()` and removed in `#1714`.

## Scope
- Removed unused `storyConclusion()`, `nationalLean()`, `StoryConclusion`, `StoryLean`, `StoryLevel`, `useStoryConclusion.ts`, and `storyConclusion.test.ts`.
- Replaced `STORIES['data-centers'].conclusion` with `speakerBasis` holding only the active thresholds and `strongAgainstSubhead`.
- Added `web_app/src/utils/storyStrongVerbGuard.test.ts` and updated `story-captions.md` + `story-statements-where-you-sit.md`.

## Mandatory Scans (`.claude/review-rubric.md`)
- Secrets: Pass.
- Fabricated data in served paths: Pass.
- Personal data / privacy & data ethics: Pass.
- Destructive or bulky data changes: Pass.
- Repo rules (`AGENTS.md` / `CLAUDE.md`): Pass (`Closes #1714`, Conventional Commits, valid branch name, governed docs updated).

## Verification
- `vitest run src/utils/storyStrongVerbGuard.test.ts src/utils/storyCaptionStrong.test.ts src/utils/storyCaption.test.ts src/utils/stanceHeadline.test.ts`: 87 passed (and full 190-file / 1,619-test suite passed prior to review polish).
- `eslint src/utils/dataStory.ts src/utils/storyCaption.ts src/utils/storyStrongVerbGuard.test.ts --max-warnings 0`: passed.
- `tsc --noEmit`: passed.
