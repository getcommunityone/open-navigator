---
pr: 1898
issue: 1216
branch: fix/1216-place-blank-span
title: "fix(stance): PlaceControl's blank variant is a span, and the heading reads as its sentence"
author: jcbowyer
reviewed_at: 2026-12-05
reviewer: coordinator (Claude Opus 5.5, nightly self-patch run); the author of the change, so not an independent read
verdict: approve-with-nits
---

# PR Review: fix(stance): PlaceControl's blank variant is a span, and the heading reads as its sentence

## Summary

The place blank inside the story and home headings was wrapped in a `<div>` (invalid inside `<h1>`), and its
`aria-label` ("Place, Alabama") replaced its text in the heading's accessible name. The PR renders a `<span>` for the
blank variant, drops the label, and keeps the control's purpose through `aria-haspopup="dialog"` and a hidden hint
referenced by `aria-describedby`. Tests read the static markup. Nothing blocks. It was not checked with a screen reader,
a validator or a browser.

## Scope of Change

- Files changed: 3 (+90 / -3), plus this review file
- Areas touched: web_app, web_docs
- Commits: fa7d04d fix(stance): …; b0edb2b docs(web_docs): the place-blank note moves to the accessibility page
- Range reviewed: merge base with `main` (b05c7b8)..b0edb2b

## CI Status

| Check | Status on the code commits |
|---|---|
| Frontend Build (TypeScript + Vite) | pass |
| Documentation Build (Docusaurus) | pass |
| Backend Tests (Python), API Types | running when this was written |
| PR conventions (linked issue) | pass |

Local: `npx vitest run` 173 files, 1489 tests passed; `npx tsc --noEmit` clean; `npx eslint` on the two changed files
clean.

## Scans (secrets, fabricated data, personal data, destructive data changes)

- Secrets: clean. Fabricated data: clean (no figures). Personal data: clean. Destructive changes: none.

## Strengths

- One-line structural change (`Wrapper = blank ? 'span' : 'div'`); no prop changed; the button variant is untouched
  and tested as such.
- Uses a hidden element through `aria-describedby`, which a description may reference but a heading's name leaves
  out, so the hint does not leak into the title.
- The styling holds: `.stance-place.is-blank` (and `.home-place`) already set `inline-block`; the two hooks that look
  for the control match the class, not the tag.

## Findings

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important, non-blocking)

1. **The accessible-name check is a stand-in.** The vitest setup has no DOM, so the test computes the heading's name
   with a small regex helper written for this markup. It proves the label is gone and the text reads as the sentence;
   it is not a browser's accessible-name computation. A pass with a screen reader, or `axe` on a story page, would
   confirm the issue's second "Done when" line.
2. **"Look unchanged" is reasoned, not seen.** No screenshot was taken.

### 🔵 Nits / suggestions (Minor)

1. The hint reads "Choose a place", the dialog's own title. Short and matches.
2. The first doc note went into `guides/data-stories.md`; it was moved to `development/accessibility.md` because
   another PR from the same run (#1897) edits that guide. The accessibility page is the better home anyway.

## Repo-Rule Compliance

| Rule | Pass? | Notes |
|---|---|---|
| Issue first | Yes | Branch `fix/1216-place-blank-span`; `Closes #1216`; the issue has the four parts |
| Conventional Commits | Yes | `fix(stance): ...`, `docs(web_docs): ...`, with the co-author trailer |
| Docs | Yes | `development/accessibility.md` |
| Tests | Yes | 3 of 4 new tests failed before the fix |

## Test Coverage

Covered: span wrapper and no `<div>` inside the heading; no `Place,` label; the heading's text; the dialog hint; the
button variant unchanged. Not covered: a real accessibility tree.

## Verdict

approve-with-nits. Nothing must change first. The owner merges.
