---
pr: 5507
branch: docs/5501-guide-phone-layout
title: "docs(web_docs): the guide's phone layout section describes today's header (#5501)"
author: jcbowyer
reviewed_at: 2026-12-28
reviewer: the author's own read against the rubric (Claude Fable 5.2); the automated scan ran first. No second reader: one section of one docs page.
verdict: approve
---

# PR Review: docs(web_docs): the guide's phone layout section describes today's header (#5501)

## Summary
The guide's "Phone layout (no menu)" section described a header from before the final design of 27 December 2026: a
State/National toggle, and a bottom bar of "Your Town, National, How it works and Search". This PR rewrites the
section from what a local browser showed on 28 December 2026.

## Scope of Change
- `web_docs/docs/guides/site-navigation.md`, one section. No code, route or API change.

## CI Status
See the PR checks on the latest commit. Documentation Build is the one that reads this file.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- Secrets / credentials: none.
- Fabricated data: none. The pixel figures are measurements from a local browser, and the text says so.
- Personal data: none.
- Neutrality: nothing about legislation, candidates or religion.
- Destructive data changes: none.

## Findings

### 🔴 Blocking
None.

### 🟠 Should fix
None.

### Checked, and fine
- **Each statement against the page** (a local copy of `main` with #5504 and #5506, measured at 390, 700, 800 and
  1440 px):
  - The menu is Home, Reels, Your Town, Maps. Below 768 px it is fixed to the bottom and `--phone-nav-height` is
    57 px; from 768 px it is a row of tabs in the header and the value is `0px`.
  - The tag line strip is 42 px on a 390 px phone (two lines) and 25 px from 700 px.
  - Home's top row has the site's name and no search box; other pages have the search box.
  - Saved shows on Home at 390, 700 and 1440 px, and on `/maps` at 1440 px but not at 390 or 700 px.
  - The account button has no words at 390 px and reads "Register/Login" at 700 px.
  - The location button has its own row at 390 and 700 px, and sits at the right end of the tab row at 800 and
    1440 px.
  - The header is 133 px (Home) and 137 px (`/maps`) at 390 px; 115 and 120 px at 700 px; 117 and 122 px at 1440 px.
- **What was kept.** The owner's "no ☰ menu" quote, the two story notes (#5281, Story sound) and the line naming
  `web_app/e2e/home-link.check.mjs`, which exists and runs at 360, 412 and 1440 px.
- **Docusaurus.** The only angle bracket, `<html>`, is inside a code span. The link to the decision page is relative
  and the page exists.
- **The rest of the page is untouched.** The diff starts at the section's heading and ends before "Sign-in recovery".

### Not checked
- A signed-in header (the bell and the profile button). The section says nothing new about it.
- A real phone.

## Nits
None.

## Verdict
approve
