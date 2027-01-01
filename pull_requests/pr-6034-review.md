---
pr: 6034
branch: claude/lucid-rubin-9wopzc
title: "fix(web_app): the phone footer shows no section links, social icons or extra links (#6028)"
author: jcbowyer
reviewed_at: 2027-01-01
reviewer: read-only reviewer subagent and coordinator
verdict: approve-with-nits
---

# PR Review: fix(web_app): the phone footer shows no section links, social icons or extra links

## Summary

Phones keep only Corrections, Privacy Policy, Terms of Service and the nonprofit line in the footer. The review found no blocking
problem and two to fix. Both are fixed on the branch.

## Scope of Change

- Areas touched: web_app / web_docs
- Range reviewed: `origin/main...8ebdf7d57`, then the fixes by the coordinator

## CI Status

See the PR checks. `PR conventions` fails on the branch name only: this cloud session was given `claude/lucid-rubin-9wopzc`.

## Scans (secrets, fabricated data, personal data, destructive data changes)

Clean.

## Strengths

- A test and a written rule guard the decision, which earlier redesigns undid.
- The computer footer is unchanged.

## Findings

### Blocking

None.

### Should fix (all fixed)

1. A released build still showed its version link on phones, and the test could not see it. It is hidden now, and the test draws the
   footer of a released build.
2. Six other docs pages said the links are in every footer. They now say "on computers".

### Nits

- Fixed: the phone test now compares every word left in the footer, not only links and buttons.
- Fixed: the docs said no footer shows while "a page" loads. It is the whole-page placeholder only.
- Open: phones lose the page-level "Report a mistake" button. The ones beside records stay, and so does Corrections.
- Open: Research and Partners have no link on phones.

## Repo-Rule Compliance

- Issue first, story, docs in the same change, neutral words: met. `web_app/CLAUDE.md` gains a rule the owner asked for.

## Test Coverage

Footer and release-link test files: 54 passed. `tsc` and eslint clean. Whole suite: GitHub.

## Verdict

**approve-with-nits**
