---
pr: 4730
branch: docs/4729-aware-lens-openpublica-competitors
title: "docs(citations): add Aware Lens and OpenPublica to proprietary competitors"
author: jcbowyer
reviewed_at: 2026-12-19
reviewer: claude-opus-5-5 (/create-pr)
head_sha: 0ed16af7b837d52ecd97b61aebb158a2e39bb1f7
verdict: approve-with-nits
---

# PR Review: docs(citations): add Aware Lens and OpenPublica to proprietary competitors

## Summary

Adds Aware Lens (AwareNow, Inc.) to the citation page's Proprietary competitors, with a reference-only entry and a
BibTeX block in the same format as its neighbours, and lists OpenPublica there by linking to its existing full entry
instead of duplicating it. The section's card at the top of the page now names Citizen Portal, Aware Lens and
OpenPublica. It is a one-file docs change that does what #4729 asks. The review was done inline, without a reviewer
subagent, because the diff is 22 added lines of Markdown. Verdict: approve-with-nits.

## Scope of Change

- `web_docs/docs/data-sources/citations.md`: one card line, two index lines, one new `### Aware Lens` entry.

## CI Status

Required checks were still running on `0ed16af7b` when this was written. `Trusted author` passed.

## Scans (secrets, fabricated data, personal data, destructive data changes)

No hits. No secrets, no personal data, no data changes. The only figure, "3,800+ towns and cities in five countries",
is Aware Lens's own claim from its home page and is marked self-reported.

## Strengths

- The OpenPublica line links to the existing `#openpublica` entry, so there is one source of truth for a source we
  also load.
- The Aware Lens description is taken from its own home page (read once, no bot check) and states who it sells to.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

None.

### 🔵 Nits / suggestions (Minor)

- Adding Citizen Portal to the top card is a small fix outside #4729's text (it was in the section but missing from
  the card). It is noted in the PR body.
- The owner named openpublica.org; no site answers there, so the page keeps openpublica.com, as the existing entry
  and our loader use.

## Repo-Rule Compliance

| Rule | Status |
|---|---|
| Issue first, four parts, Story line, Jira filed | ✅ #4729, SCRUM-2810 under SRC-3.1 |
| Branch and PR naming, `Closes #4729` | ✅ |
| Docs in `web_docs/docs/`, kebab-case | ✅ existing page |
| Neutral words (#4493) | ✅ no loaded words |
| Scraping: reference-only, no data taken | ✅ |

## Test Coverage

Docs only. Anchors checked by hand: `#aware-lens`, `#openpublica` and
`#public-meeting-search-and-transcript-services` all match headings on the page. The Documentation Build check in CI
builds the page.

## Verdict

approve-with-nits: merge once the required checks are green.
