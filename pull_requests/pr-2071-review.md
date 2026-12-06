---
pr: 2071
branch: feat/2069-get-involved
title: "feat(web): Get involved section on the support page (ideas, volunteer, donate)"
author: jcbowyer
reviewed_at: 2026-12-06
reviewer: claude (coordinator review); supersedes the automated #648 pass
head_sha: deee4764
verdict: approve
---

# PR Review: Get involved section on the support page

## Summary
Adds three cards to `/support`: share an idea (email, subject "Idea"), volunteer (DemocracyLab project 1951, new
tab with noopener) and donate (email, subject "Donation"; 501(c)(3), tax-deductible to the extent the law allows).
The owner approved the wording on 2026-12-06. CI is green.

## Verification
- 3 vitest tests (the hrefs, a safe external link, no placeholders) pass, and tsc is clean for these files.
- The facts are from the owner: DemocracyLab project 1951, and the 501(c)(3) effective May 6, 2026 (IRS letter).
  The EIN matches `web_docs/docs/guides/starting-a-nonprofit.md`.

## Scans
Secrets: clean. Fabricated data: none, and there are no placeholder links. Personal data: only the existing public
contact address. Destructive changes: none.

## Findings
None blocking. Nit: a donation platform link can replace the email once one exists.

## Verdict
**approve.**
