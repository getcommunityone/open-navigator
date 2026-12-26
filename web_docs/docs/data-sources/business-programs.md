---
title: Government programs for businesses
description: Which government programs that help businesses we list, the official pages they come from, and how to reload them.
sidebar_label: Business programs
---

# Government programs for businesses

Issue: [#2836](https://github.com/getcommunityone/open-navigator/issues/2836).

`business_program` lists government programs that help people start or grow a business. A listing is not an endorsement.

## The sources

| What | Where | Rows on 24 December 2026 |
|---|---|---:|
| Federal programs | Each program's own page at the Small Business Administration (SBA), SBIR.gov, the Treasury, the CDFI Fund, the Internal Revenue Service, the Export-Import Bank and the National Institute of Standards and Technology (NIST) | 17 |
| State centers | NIST's [list of Manufacturing Extension Partnership centers](https://www.nist.gov/mep/centers/quick-list) | 49 |

SBA says the government information on its site is
[in the public domain](https://www.sba.gov/about-sba/open-government/about-the-sba-gov-website/) and asks to be credited.

A federal program's description is one sentence from its official page. The loader saves the program only when the page still
says that sentence, word for word. NIST's list names each center's director and gives a phone and street address; we don't
read them.

## What is missing

- **California, Alaska and the District of Columbia** have no center on NIST's list.
- **USDA Rural Development** refuses our reader, and the **Economic Development Administration** and **Minority Business
  Development Agency** sites answer with a bot check. We stop at those, so their programs are not listed.
- **APEX Accelerators** has no readable text on its page.
- **State economic development agencies:** we found no official federal list of them.

## Reload

```bash
python -m ingestion.business_programs.load --dry-run   # reads the pages, saves nothing
python -m ingestion.business_programs.load
```

It asks for one page at a time, 3 seconds apart, and takes about a minute. Then rebuild `business_program` with dbt. A program
whose page has not been confirmed for 180 days leaves the table.

## The API

`GET /api/funding/business-programs?state=AL` gives the state's programs, then the federal ones by agency and name. The order
is not a ranking. Without `state` it gives the federal ones. `as_of` is the date the pages were last confirmed.
The Jobs and workforce story renders this response in the "Help for businesses" list, passing the selected state when one is picked or showing federal programs nationally.
