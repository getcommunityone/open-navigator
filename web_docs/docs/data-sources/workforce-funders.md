---
title: Who funds job and workforce nonprofits
description: How we list the funders of job training and employment nonprofits by state, from IRS Forms 990 and 990-PF.
---

# Who funds job and workforce nonprofits

The home page's Jobs and workforce story lists the largest funders of job and workforce nonprofits in the state a reader
picks (#2838). It reads `funder_topic_state` through `GET /api/funding/funders?topic=jobs-and-workforce&state=XX`.

## Source

The grants come from `grant`: Form 990 Schedule I (grants paid by public charities) and Form 990-PF (grants paid by private
foundations, #1074), from the GivingTuesday 990 data. Each funder links to one IRS filing that lists such a grant.

## What counts

| Rule | Detail |
|---|---|
| Recipient | Its EIN belongs to a nonprofit in NTEE group J (Employment) |
| or purpose | The stated purpose names job training, placement, readiness, an apprenticeship or workforce development |
| Years | The three most recent tax years we hold |
| State | Where the recipient is, not the funder |

The word "workforce" alone isn't enough, because it also finds workforce housing and staff burnout programs. Form 990-PF gives
no EIN for the recipient, so a private foundation's general grant to a job nonprofit is missed unless its purpose says so. We
don't match those by name: a trial put University of Washington research grants under jobs.

## What is left out

Money that stays in one organization isn't outside funding. Goodwill groups paying each other came to about $75 million in
2023 to 2025 and would have led the list. The table leaves out:

- the same name on both sides, or one name inside the other, unless the shared name is only a place;
- a name that starts with the other's initials (American Welding Society to AWS Foundation);
- Goodwill to Goodwill;
- two organizations that each report a grant to the other;
- recipients named as private companies (LLC, LP, Holdings).

Related organizations with unrelated names can still appear.

## How to apply

A private foundation says on its Form 990-PF (Part XIV, line 2) how to ask it for money, or ticks a box saying it gives only
to charities it chooses (#5230). We read that section of the newest filing we hold for each private foundation on the list.
Public charities file Form 990, which has no such section, so nothing is shown for them.

| Shown | When |
|---|---|
| Gives only to charities it chooses | The box is ticked, or the filing says it doesn't accept unsolicited requests |
| Accepts requests | The filing says what to send, by when, or what it funds |
| Nothing | The filing says neither, only points to an attachment, or speaks of invitations |

The deadline and restrictions are the filing's own words. We leave out:

- a text with an email, a phone number or the name of a person to write to: the filing link is enough;
- a deadline for one named year, because it goes out of date;
- the deadline or restrictions when a foundation runs several programs with different ones, or gives scholarships to students.

`bronze.bronze_990pf_application_info` keeps the section as filed. `foundation_application_info` is the served table.

## Limits

- The newest tax years are only partly filed. A total is what we hold so far: never compare it across years.
- A donor-advised fund (Goldman Sachs, National Christian Foundation) is listed as the funder, because the filing doesn't name
  the donor behind it.
- A state with fewer than five funders shows the number of grants and no ranking.
- A listing isn't an endorsement, and there is no give link.

## Rebuild

`dbt build --select funder_topic_state` after `grant` changes. It takes about a minute. Then, for how to apply:

1. `python -m ingestion.givingtuesday.pf_application` reads the filings it doesn't hold yet, one at a time: about 1,100 the
   first time, a second each. It stops if the data lake refuses.
2. `dbt build --select stg_givingtuesday__pf_application foundation_application_info`.
