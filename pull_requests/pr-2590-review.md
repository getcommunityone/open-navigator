---
pr: 2590
branch: fix/2160-topic-milestone-caption
title: "fix(stories): use topic-specific timeline milestone captions"
author: maoji-y
reviewed_at: 2026-12-08
reviewer: OpenAI Codex (coordinator)
verdict: approve
---

# PR Review: fix(stories): use topic-specific timeline milestone captions

## Summary

The chart uses the topic returned by the API to choose the caption that describes its meeting outcomes. The API uses the same topic to select which outcomes to return. The data-center caption retains its existing wording. The rendering test uses a Tabled-only track for both topics, covering a case where the current lanes alone cannot identify which vocabulary belongs in the caption.

## Scope of Change

- Files changed: 3 (+31 / -1).
- Areas touched: `web_app` and `web_docs`.
- Commit: `46015ff3` fix(stories): use topic-specific timeline milestone captions.
- Range reviewed: `7db028a5..46015ff3`.

## CI Status

| Check | Status at review |
| --- | --- |
| Frontend Build | Running on the original head. Local production build passed. |
| Documentation Build | Running on the original head. Local production build passed. |
| Backend Tests | Running on the original head. |
| API Types | Running on the original head. |
| PR conventions | Git checkout failed before the checker ran. The workflow fetches the fork branch name from the upstream repository. [Job log](https://github.com/getcommunityone/open-navigator/actions/runs/48098715502/job/147591826771) |

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. The diff adds caption text, a test fixture, and documentation.
- Fabricated data: clean. The fixture lives in a test file. The application retains the API-supplied data.
- Personal data and data ethics: clean. The change adds no collection or disclosure.
- Destructive or bulky data changes: clean. The diff changes no data files, tables, or migrations.

## Strengths

The existing chart layout and URL stay in place, and the new test exercises the actual rendered caption.

## Findings

### 🔴 Blocking (Critical)

None in the changed code.

### 🟡 Should fix (Important, non-blocking)

None in the changed code.

### 🔵 Nits / suggestions

None.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
| --- | --- | --- |
| Issue first | Yes | Branch and PR body both reference #2160. The issue contains the four required sections. |
| Conventional Commits | Yes | `fix(stories)` commit identifies the actual Codex assistance. |
| Scope label matches filter | Yes | Caption uses the canonical response topic. Existing URL and data selection stay in place. |
| No fabricated data | Yes | Fixture is confined to its test. |
| Docs | Yes | Updated the existing chart guide under `web_docs/docs/`. |
| Tests | Yes | The new short-term rentals case fails on the base and passes on the branch. The data-center case passes on both. |

## Test Coverage

The two focused files passed 27 tests. The full Linux frontend suite passed 2,032 tests across 249 files. Windows produced the same six source-text guard failures as the unchanged base. The frontend and documentation production builds passed.

## Verdict

**approve** for the reviewed code. The upstream workflow's fork checkout still needs to run successfully for the PR gate to pass.
