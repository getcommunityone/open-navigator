---
title: Change notes, one file per PR
description: Why data-stories changes are logged as one small page per pull request instead of a line appended to the data stories guide.
---

# Change notes, one file per PR

**Decision (9 Dec 2026, [#2488](https://github.com/getcommunityone/open-navigator/issues/2488)):** a change to the data stories, the home story map or their cards is logged as its own page in `web_docs/docs/guides/data-stories-changes/`, not as a dated line appended to `web_docs/docs/guides/data-stories.md`.

**Why:** every pull request appended its line at the same place, so any two open pull requests conflicted. Each merge sent every other one back for a merge with main and a full CI run, about 10 to 15 minutes each. On 8 December 2026, nine reviewed pull requests stalled for hours and had to be merged as one (#2479). A new file in a folder never conflicts with another new file.

**What stays the same:** the "Docs with the change" rule in `AGENTS.md`. The change note is the governed page updated in the same pull request. When a change alters what the guide itself describes (a screen, a rule, a contract), the guide's own section is still edited too. The dated lines up to 8 December 2026 stay in the guide as history.
