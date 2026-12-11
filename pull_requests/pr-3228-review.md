---
pr: 3228
branch: feat/3225-lookup-paste-and-submit
title: "feat(admin): website lookup is one click to open Google and one to paste, then the next batch (#3225)"
author: jcbowyer
reviewed_at: 2026-12-11
reviewer: github-actions
head_sha: 650d98978a0678eba60cbf7fa2d7bef801f0f258
verdict: approve
---

# PR Review: feat(admin): website lookup is one click to open Google and one to paste, then the next batch (#3225)

## Summary

Automated review (#648) for PR #3228 on `feat/3225-lookup-paste-and-submit`. Heuristic rubric scans ran on
`BASE...HEAD`; a human or agent `/pr-review` may refine this file.

## Scope of Change

- `web_app/src/pages/WebsiteLookupAdminPage.tsx`
- `web_app/src/utils/websiteLookup.test.ts`
- `web_app/src/utils/websiteLookup.ts`
- `web_docs/docs/data-sources/google-website-lookup.md`

## CI Status

See the PR checks on `650d98978a06`.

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

## Coordinator review

- I read the page diff. The submit now takes the batch and the text as an argument, so "Paste and submit" never depends on state set in the same tick. Both the `g` and `v` keys go through one window listener. That listener reads the current values from a ref, so it never acts on a stale batch, and it skips fields and modifier keys.
- After a submit, the page asks the server for the next batch to do (`next_batch_no`) and never waits for the check. If the server names the batch just submitted, or nothing, the page moves on by one.
- Clipboard: the page reads it only on a click or keypress, as browsers require. If the read fails or the clipboard is empty, the paste box takes focus. Text is sent only to our own submit endpoint.
- Nothing ever fetches Google. The `g` key only opens the link we build, in a new tab.
- Gap, not blocking: the page itself has no render test, because the frontend has no DOM test environment, and nobody has driven it in a browser. The owner's first batch on the local site is the first real use.
- I merged main into this branch and resolved the docs conflict with #3227 by keeping both edits: the parallel checks and the review note.

Verdict: approve-with-nits.
