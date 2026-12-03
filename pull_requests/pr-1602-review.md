---
pr: 1602
branch: feat/1131-parks-topic-docs
title: "feat(topics): parks, animal shelter, homelessness and immigration topic docs and tile copy"
author: jcbowyer
reviewed_at: 2026-11-30
reviewer: coordinator (same pattern as #1595, which a frontend-specialist subagent reviewed)
verdict: approve-with-nits
---

# PR Review: feat(topics): parks, animal shelter, homelessness and immigration topic docs and tile copy

## Summary
This PR ports the unlanded docs and tile copy from the #1131 branch commit (67fc67a1). That commit also covered #1132.
It adds two development pages and two catalog rows. It also adds four `LIVE_TOPIC_DECOR` entries in a `community`
group, each with an icon. It reuses the mechanism #1595 added and reviewed: decor applies only to live topics, and
grouped tiles stay adjacent. The doc counts match the warehouse. Verdict: approve-with-nits.

## Scope of Change
- Files changed: 6
- Areas touched: web_app, web_docs
- Commits: 50f265be feat(topics): parks, animal shelter, homelessness and immigration topic docs and tile copy
- Range reviewed: `origin/main...feat/1131-parks-topic-docs`

## CI Status
| Check | Status |
|---|---|
| Frontend Build | read at merge time |
| Documentation Build | read at merge time |
| Backend Tests | read at merge time |
| API Types | read at merge time |

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The table counts were re-run on 2026-11-30 against `gold.topic_transcript_link` and match exactly: 100016 12,127/49, 100017 7,483/49, 100020 10,221/49, 100018 19,028/51, 100019 898/43.
- **Personal data and privacy:** clean. Blurbs name policies and places ("Sanctuary policies, cooperation with ICE and migrant shelters"), never a person's status. The homelessness/immigration page records why "asylum seekers" and "undocumented immigrants" were left out, and points to #1135.
- **Destructive data changes:** none.

## Findings
### 🔴 Blocking (Critical)
None.
### 🟡 Should fix (Important, non-blocking)
None.
### 🔵 Nits / suggestions (Minor)
- #1132 is only referenced (`Refs #1132`), so it stays open even though this PR lands its doc and tile. It should be closed with evidence after merge, or by its owner.
- The dropped-keyword counts quoted in the prose come from the original hand check and were not re-run.

## Repo-Rule Compliance
| Rule | Pass? | Notes |
|---|---|---|
| Issue first | yes | `Closes #1131`, `Refs #1132` |
| Conventional Commits | yes | co-author trailer |
| No fabricated data | yes | counts re-verified |
| Docs | yes | kebab-case, frontmatter |
| Tests | yes | new community-grouping test |

## Test Coverage
Run locally: `npx vitest run src/utils/topicStories.test.ts` (13 passed) and `npx tsc --noEmit` (clean).

## Verdict
approve-with-nits.
