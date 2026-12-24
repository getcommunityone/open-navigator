---
pr: 5231
branch: feat/2838-jobs-funders
title: "feat(jobs): list who funds job and workforce nonprofits in each state (#2838)"
author: jcbowyer
reviewed_at: 2026-12-24
reviewer: Claude Opus 5.6 (the author's own session)
head_sha: 63eda054b722db1bfc002b441f29a4ebf219a830
verdict: approve-with-nits
---

# PR 5231 review

## Blocking

None.

## Checked

- **Real figures only.** Every sum comes from `grant` (Forms 990 and 990-PF) and links to a filing. A state with no rows says so; fewer than 5 funders gives a count and no ranking.
- **No trend or comparison across years.** The ⓘ says the newest years are only partly filed.
- **Transfers inside one organization.** Left out by name, by initials, Goodwill to Goodwill, and pairs that fund each other. The unit test covers each rule, a private company, "workforce housing", and a place name that must stay.
- **Giving and neutrality rules.** No give link, no endorsement wording, and donor-advised funds appear as the filing names them.
- **Tests.** Table build PASS=21. 159 publishing, contract and API tests pass, and 4 page tests.
- **Page.** Opened on this branch for Alabama with the local warehouse: 46 funders, 10 listed, no sideways scroll at desktop width.

## Nits

- Affiliates with unrelated names can still appear as funders. The ⓘ says "as far as the names show it".
- Names in capitals are re-cased by rule, so a trade name like TradesFutures shows as "Tradesfutures".
- The table is not in the nightly job; rebuild it after `grant` changes.
