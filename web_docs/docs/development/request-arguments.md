---
title: Why requests get approved or denied
description: How a town's Meetings page counts the arguments made for denying land-use requests, and in requests approved anyway.
---

# Why requests get approved or denied

A town's Meetings page shows the main arguments on record when rezonings, variances, short-term rentals and other land-use
requests were denied, and how often the same objections came up in requests that were approved anyway (#6019). It is a pilot
for Tuscaloosa.

## Where the numbers come from

| Step | File |
|---|---|
| The rules: which decisions are requests, their type, their result and the text of the objections | `dbt_project/models/intermediate/int_land_use_request.sql` |
| One row per decided request | `public.land_use_request` |
| One row per request and argument against it, with the argument's plain name | `public.land_use_request_argument` |
| The ten arguments and the words that mark each one | `dbt_project/seeds/request_argument.csv` |
| The counts | `GET /api/places/{jurisdiction_id}/request-arguments` |
| The section | `web_app/src/components/place/RequestArguments.tsx` |

Add a place by adding its id to the `land_use_request_places` variable in `dbt_project/dbt_project.yml`, after checking a
sample of its decisions by hand.

## The rules

- **Requests only.** Changes to the zoning rules themselves, pauses on permits, and committee items are left out.
- **Denials** use the main view on record, the reasoning behind the denial. **Approvals** use only the other views, and only when they are
  objections: "approve with higher limits" is not one.
- **Each share says what it is out of.** Most approvals have no objection on record, so the page counts out of the approvals
  that have one, and says how many have none.
- **The same headline, place and day is one request.** A planning commission's recommendation, for or against, and
  the council's later vote are two decisions, and both count.
- **Too few to compare shows nothing:** it takes at least 5 denials and 5 approvals with an objection.
- **No one is named.** The objection text can name people, so it stays in the intermediate model and is never published.
  Headlines go through the usual redaction.

## How well the rules agree with a person

Checked on 1 January 2027 by comparing the rules with labels written by hand by the agent that built them. The
Tuscaloosa labels are in `dbt_project/tests/assert_land_use_request_argument_labels.sql`, which fails when fewer than 9 in 10 agree.

| Sample | Labels the rules gave that were right | Hand labels the rules found |
|---|---|---|
| 63 Tuscaloosa requests (the rules were written while reading these) | 97% (142 of 147) | 98% (142 of 145) |
| 19 requests from other Alabama towns (labelled before seeing the rules' answers) | 100% (21 of 21) | 78% (21 of 27) |

So an argument shown is very likely there, but outside Tuscaloosa more than one in five were missed. Widen the words in the seed, then
label a new sample, before adding another place. The second sample is small, and two rules (a view that restates the applicant's
own case is not an objection; "flooding" counts as drainage) were added after reading it.

## Not on the public site yet

Both tables are in `NON_SERVING` in `packages/hosting/src/hosting/neon/sync_public_to_neon.py`, like the other new meeting tables, so
the sync doesn't copy them and the section stays hidden there. To publish them, the owner moves both to `CIVIC_SERVING`.

## Limits

- The views are AI summaries of recorded meetings, not the official minutes, and routine approvals may be missing.
- The counts show what was said. They don't show what caused a result.
- The records rarely say who applied, so this can't compare companies with residents. Reading the applicant from the
  official agendas is #6020.
