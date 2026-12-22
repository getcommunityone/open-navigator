---
title: Free hosted websites for places with none (design)
description: Design for a free, simple website for each Census community or small government with no website of its own, built only from records we hold, clearly marked as not official, with the .gov path, outreach, claiming, an optional donation and privacy limits (#2754).
---

# Free hosted websites for places with none (design)

Issue [#2754](https://github.com/getcommunityone/open-navigator/issues/2754). This is the owner's idea of 2026-12-09,
scoped further the same day. No government or person is contacted because of this page.

**Status: go (owner, 2026-12-16).** Written 15 Dec 2026 by a cloud session; the decision and the eligibility rule below
were added on 16 Dec 2026. The follow-up issues are listed at the end.

## Owner decision (2026-12-16)

> Go. Build the free hosted community site, but only for places the Census Bureau counts as a real place or
> jurisdiction (census-designated places, incorporated places, county subdivisions such as towns and townships, and
> counties) that have no `website_url`. Never for special districts (fire, water, school, library, utility districts
> and similar) or other single-purpose bodies. The site says plainly it is not an official government site and links
> to the governing body. Only real data, with empty states where we have none; AGENTS.md privacy rules apply.

Recorded on [#2754](https://github.com/getcommunityone/open-navigator/issues/2754#issuecomment-7756877191).

## Eligibility rule

A place gets a hosted site when **all three** hold, read from `public.jurisdictions` (dbt model
`dbt_project/models/marts/jurisdictions.sql`, schema `_schema_jurisdictions.yml`):

1. **It is a Census place, county subdivision or county.** `jurisdiction_category` (the raw Census type the model keeps
   for provenance) is one of:

   | `jurisdiction_category` | Census source (in `int_jurisdictions`) | Shown as `jurisdiction_type` | What it covers |
   |---|---|---|---|
   | `municipality` | Gazetteer places, 7-character GEOID | `city` | Incorporated places (cities, towns, villages, boroughs) **and** census-designated places |
   | `township` | Gazetteer county subdivisions, 10-character GEOID | `town` | Towns and townships |
   | `county` | Gazetteer counties, 5-character GEOID | `county` | Counties and county equivalents (parishes, boroughs) |

2. **A county subdivision must be a real government.** For `township` rows, `is_government` must be true (Census
   FUNCSTAT A, B or C). This drops census county divisions, unorganized territories and other statistical county
   subdivisions (FUNCSTAT S, N, I, F): they are lines drawn for counting, not towns. Places and counties don't need
   this check: a census-designated place is a real place in the owner's list even though it has no government, and
   every county is in.
3. **No website on file.** `website_url` is null.

The same rule in SQL:

```sql
WHERE nullif(btrim(website_url), '') IS NULL          -- a blank website is no website
  AND governing_basis IS DISTINCT FROM 'consolidated_city'
  AND (
        jurisdiction_category IN ('municipality', 'county')
     OR (jurisdiction_category = 'township' AND is_government)
  )
```

**What it leaves out, and why:**

- **Special districts and other single-purpose bodies** (fire, water, library, utility, transit, hospital, parks).
  `public.jurisdictions` holds none: its quality filter keeps only `state`, `county`, `municipality`, `school_district`
  and `township` rows, so they can't match. The rule names the three allowed categories rather than excluding the
  others, so a special district added to the table later is still left out.
- **School districts** (`jurisdiction_category = 'school_district'`), independent or dependent: single-purpose bodies.
- **States** (`jurisdiction_category = 'state'`): not a local place, and every state has a website.
- **The county row of a merged city-county** (Davidson County, Jefferson County KY): its `governing_basis` is
  `consolidated_city` and it points at the city record, which is the government people search for and holds its
  website (#2777). Added 2026-12-16 after review of the first slice.

**Community or government.** An eligible place with `is_government = false` (a census-designated place) is a
**community**: its banner links its `governing_jurisdiction_id` (the town, township or county that governs it,
[#2753](community-governing-body.md)). When that is null, the banner says we don't know the governing body yet and
links nothing. An eligible place with `is_government = true` is a **government**: the banner names the place itself.

**Inactive and fictitious places (#3911).** `public.jurisdictions` carries the Census `funcstat` and `lsad` (passed
through from `int_jurisdictions`). A Census place with FUNCSTAT I (inactive) or F (fictitious) gets no hosted page: the
API answers `eligible: false` with the reason `inactive_census_place`, and the place is left out of the list. A place
with no FUNCSTAT recorded is judged by the rest of the rule. Until the warehouse is rebuilt with the new columns, the
rule can't run (the PR waits on the owner's dbt rebuild,
[#3911](https://github.com/getcommunityone/open-navigator/issues/3911)).

The API applies this rule in one place (`api/routes/community_sites.py`); the page and any candidate list read it from
there.

## First slice (built 2026-12-16)

No dbt change; it reads existing `public` tables.

- **`GET /api/community-sites/{id}`** (`id` is the `jurisdiction_id` or the Census geoid). Answers `place`, `kind`
  (`community` or `government`), `eligible` and `ineligible_reason` (`not_a_census_place`, `statistical_subdivision`,
  `consolidated_city`, `has_website`), `governing` (the body the banner links), `bodies` (the governing body's bodies
  and current members, from `governing_body` and `body_membership`), `recent_meetings` (its last five, from
  `meeting_body`, each with the body's name) and `sources` (tables, and when `jurisdictions` was published). An unknown
  place is a 404. An ineligible place answers with the reason and no sections.
- **`GET /api/community-sites?state_code=&limit=&offset=`**: eligible places by name, with `total`.
- **Ways in (#4255):** a place's front page and its Government section link to its page when the API says it is eligible
  (`components/place/CommunityPageLink.tsx`). A place with a website, or whose page was taken down, shows no link.
- **Page `/community/:jurisdictionId`** (`web_app/src/pages/CommunitySite.tsx`): the not-official banner first,
  naming and linking the governing body (its official website when we hold one, else its page on our site); then
  "Who represents you", "Recent meetings" and the sources, each with an empty state ("No official on record. Contact
  [body].", "No meetings on record yet."). The title reads "[place] — a CommunityOne page", never "official".

Coming up, decisions, the weekly edition link, and state bills and ballot measures are not on the page yet: they join
it as their own issues under this design.

## Address, sitemap and social preview (built 2026-12-16, #3913)

**Decision (cloud worker 3, 2026-12-16): the address stays a path on our own site, `/community/<jurisdiction_id>`,
not a subdomain per place.** A path can't be mistaken for a government's own site the way
`abbeville.communityone.com` could, it needs no DNS, certificate or Terraform change (agents never apply those, AGENTS.md
"Cloud infrastructure"), and it keeps one canonical page per place. The owner can still choose subdomains later; if
so, a subdomain must never look like a `.gov` site (no `gov`, `city-of` or seal-like words in it), and that change is
the owner's to apply.

- **Sitemap.** `api/seo_detail.py` has a sitemap kind `community`: `/sitemap-community-<n>.xml` lists
  `/community/<jurisdiction_id>` for every place `GET /api/community-sites/{id}` answers as eligible (the same
  `ELIGIBLE_WHERE` rule over `public.jurisdictions`). It has no `lastmod`, because the page is assembled from several
  tables.
- **Server-side title and social preview.** The first HTML response for `/community/<id>` carries its own title,
  description, canonical and Open Graph tags (`community_meta`): "A CommunityOne page about [place], [state]", and the
  description ends "Not a government website." It never says "official website". A place that isn't eligible (it has
  a website, or isn't a Census place or a real town or township) gets `noindex`.
- Tests: `tests/test_seo.py` (`test_community_*`).

The "thin pages" threshold below (a page goes live only where at least one section has real records) is not applied
to the sitemap yet; interim pre-#2577 counts are recorded below ([#3914](#candidate-counts-and-pilot-recommendation-2026-12-19-pre-2577-3914)),
and the final threshold waits on `#2577` and the owner's decision on empty pages.

## The question

Some places have no website: residents there can't find, in one place, what their local government decided, when it
meets, and who represents them. Can we give each such place one simple page, built from records we already hold?

## Who it serves

Two kinds of place, with different rules:

| Kind | What it is | Candidates | Can it get `.gov`? |
|---|---|---|---|
| **Census community** | A census-designated place or other place with no government (`jurisdictions.is_government = false`), governed by a town, township or county ([Communities and the government that runs them](community-governing-body.md), #2753) | Eligible places (rule below) with `is_government = false` | No: it isn't a government. The site stays ours, labelled not official |
| **Small government** | An active city, town, township or county (`is_government = true`) with no website on file. Never a special or school district | Eligible places (rule below) with `is_government = true` | Yes, free through CISA's registrar ([get.gov](https://get.gov/domains/eligibility)), but only the government can request it |

**Count before sizing.** The owner's count of 2026-12-09 is in the issue. Town websites aren't matched yet (#2577,
still open), so the "no website" count for towns/townships is inflated. Interim read-only counts taken 2026-12-19
(matching `api/routes/community_sites.py`'s `ELIGIBLE_WHERE`) are recorded in
[Candidate counts and pilot recommendation](#candidate-counts-and-pilot-recommendation-2026-12-19-pre-2577-3914) below;
they should be re-measured once #2577 closes.

## What the page shows

Only real records, each linking to its source. Where we hold nothing, the page says so. It is the
`CLAUDE.md` "No Fabricated Data" rule: no stand-in text, no sample meeting, no placeholder official.

| Section | From | Empty state |
|---|---|---|
| A banner at the top: **"This is not an official government website."** It names and links the governing body (for a community: its `governing_jurisdiction_id`; for a government: its own record and, once it has one, its official site) | `jurisdictions` | Always shown |
| Coming up: the next meetings and their agendas | `event_meeting`, agendas we hold | "No upcoming meeting posted yet." |
| What was decided: recent decisions, each quoting its record | decisions and meeting readings | "No decisions on record yet." |
| This week: a link to the place's weekly edition | `/this-week/:jurisdictionId` ([weekly edition](weekly-edition-design.md)) | Hidden when the place has no edition |
| Who represents you: officials with their office and official contact only | `contact_official` and the officials list | "No official on record. Contact [governing body]." with its official phone, when we hold one (#2481) |
| State bills and ballot measures for the place's state and districts | bills and ballot measures | "None on record." |
| Sources: where each section comes from, and when it was last updated | each table's freshness | Always shown |

For a **community**, meetings, decisions and officials are those of the **governing body** (the town or county),
labelled with that body's name ("Arlington County Board, which governs Arlington"). A community never shows a meeting
as its own.

## How it differs from the place pages we already have

- **Same data, same rules.** The site reads the same served tables (`public`) and the same API as the place's weekly
  edition and meetings pages. It adds no new data source and no new kind of claim.
- **A stable, shareable home.** One address per place, readable without the rest of the app: one plain page, fast on
  a phone, printable, with no map, filters or story screens. A link from a county newsletter or a library notice board
  lands on something a neighbour can read at a glance.
- **Not a second product.** If the page needs something the app doesn't serve, the app gets it first. The hosted page
  never computes its own figures.

**Address.** The first slice uses a path on our own site, `/community/<jurisdiction_id>`, because it needs no DNS per
place and can be tested now. A subdomain per place is a later choice for the owner (follow-up issue below); it must
never look like a `.gov` site.

## Not official, and the hand-off

- Every page carries the banner above. The page title, footer and social preview say "a CommunityOne page about
  [place]", never "[place] official website". No government seal, logo or colours are used.
- A government can ask us to **link to its official site**, to **correct** what we show, or to **take the page down**.
  Takedown is honoured at once, as with any removal request (AGENTS.md, Correction and removal).
- **Hand-off.** If a government later runs its own site, we link to it at the top, and the page stays as a plain record
  page under our name or comes down, as the government prefers. We never transfer a domain we hold to look official.

## The `.gov` path (governments only)

`.gov` is free for eligible US governments through CISA's registrar
([get.gov eligibility](https://get.gov/domains/eligibility)). The government has to make the request itself:

1. A government employee, or someone working on its behalf, signs in with login.gov.
2. They fill in the request. An **authorizing official** of that government approves it.
3. CISA checks eligibility against the Census Bureau's government criteria and registers the domain to the government.

We can explain the steps and prepare the facts the form asks for, from public records: the government's legal name,
its type and its Census code. We can't register a domain for a government or act as its authorizing official.
Communities can't get `.gov`, because they aren't governments.

### Help text for a government (draft for the help page)

> **Getting a free .gov address for your town**
>
> Only your government can ask for a `.gov` domain, and only an official of your government can approve it. We can't
> request one for you. It is free for US towns, townships, cities and counties.
>
> 1. Someone who works for your government, or for it, signs in at get.gov with a login.gov account.
> 2. They fill in the request: your government's legal name, its type (city, town, township, county), a contact, and
>    the name you want (for example `abbevilleal.gov`).
> 3. An authorizing official of your government (for a town, usually the mayor or the clerk) approves it.
> 4. CISA checks that you are a US government and registers the domain to you.
>
> From public records we can give you your legal name, type and Census code as we hold them, to check against your
> own records. When your site is live, tell us its address and we link to it at the top of the CommunityOne page.

The facts we prepare come from `public.jurisdictions` (`name`, `jurisdiction_type`, the Census geoid). Nothing is
prepared or sent for a community, which can't get `.gov`.

## Outreach

- **Only the owner contacts a government**, at its official address, by hand. No agent and no automation sends
  anything (AGENTS.md, Contact). Drafts may be prepared for the owner to send.
- A first message offers three things, none of them conditional: the free page, help with the `.gov` request, and
  the right to correct or remove the page.
- Residents are never contacted. A resident who asks for their place's page is answered; nobody is emailed unasked.
- Any later bulk message follows CAN-SPAM: who it is from, why, and how to opt out.

### Outreach draft (for the owner to send by hand)

Nothing below is sent by an agent or a job. The owner fills in the brackets from the place's page and sends it from
their own address to the government's official address only.

```text
Subject: A free page about [place] on CommunityOne, and help with a .gov address

Hello,

I run CommunityOne (https://www.communityone.com), a free, nonprofit civic website. We found that [place] has no
website, so we made a plain page that lists your public meetings and officials from public records:
[page link]

It is clearly marked as a CommunityOne page, not your official site. Three things, none of them conditional:

1. The page is free. Nothing is sold and no one pays for it.
2. If you would like a free .gov address of your own, we can explain the get.gov steps and share the public facts
   the form asks for. Only your government can request it.
3. If anything is wrong, or you would rather we take the page down, reply and we will correct it or remove it.

Thank you,
John Bowyer, CommunityOne
```

## Who can claim or edit it

- **Nobody edits the record.** The sections are copied from public records. A correction changes the record we hold,
  through the same correction flow as the rest of the site, never by typing text onto the page.
- **A government can claim its page**, through its official address only, as officials claim their profiles
  ([People in meetings, claims and privacy](people-claim-and-privacy.md)). A claimed page may add the government's own
  official links (its `.gov` site, its agenda portal, its official phone) and its own short description, shown as
  "From [government]".
- **A community's page has no owner.** A civic group can suggest a link (a library, a community association). It
  is reviewed by hand, and shown as "Suggested by [group]". Personal pages and private residents' contacts are never
  added.

## Optional donation

- Hosting is **free**, and nothing is gated on paying: no feature, no placement and no speed. Pages with and without a
  donation look the same.
- **Who can donate:** anyone, through our existing donation channel, which is kept in agile-navigator (AGENTS.md,
  "Admin pages live in agile-navigator"; donation records never go in this repository). A page shows no donor name.
- **A government donation** is a gift or a purchase under that government's own procurement and gift rules, which
  differ by state and place. We don't solicit one. If a government asks, we tell it the service is free, and that any
  donation is voluntary and changes nothing we show.
- **A donation never changes what we show**: not the record, not the order, not the wording. A donor who asks for a
  change uses the correction flow like anyone else.

## Privacy limits

Everything in [Privacy and data ethics](privacy-and-data-ethics.md) applies unchanged:

- Officials and staff in their role: name, office, official contact, votes and statements.
- Residents who spoke at a meeting: "First L." only, never enriched (no address, workplace, family or social accounts).
- No minors or students named or quoted (school boards, FERPA).
- No sensitive trait tied to a private person.
- The page has no comment box, no sign-up and no resident directory. Reader analytics follow the existing events
  rules, with no identity attached ([Analytics events](analytics-events.md)).

## Risks

- **Mistaken for official.** The banner, wording and the absence of seals are the guard. A government's complaint is
  answered with a takedown, not an argument.
- **Thin pages.** Many candidate places have few records, and an empty page helps nobody. A page goes live only where
  at least one section has real records, and that threshold is measured after #2577.
- **Wrong governing body.** A community shown under the wrong town misleads. Pages for communities wait on the
  reviewed governing-body rule (#2753, closed) and its known exceptions.

## Follow-up issues

Filed after the owner's go and linked on #2754:

1. The first page: API route and web page from existing `public` tables, the not-official banner and empty states
   (the first slice, no dbt change).
2. Expose the Census FUNCSTAT and LSAD in `public.jurisdictions`, so the rule can drop inactive and fictitious places
   ([#3911](https://github.com/getcommunityone/open-navigator/issues/3911)).
3. Government claim, the "From [government]" links, and edits through the correction flow
   ([#3912](https://github.com/getcommunityone/open-navigator/issues/3912)).
4. Hosting and addresses: a subdomain per place or not, sitemap and social preview, and the `.gov` help page with the
   owner's outreach draft ([#3913](https://github.com/getcommunityone/open-navigator/issues/3913)).
5. Re-measure the candidates after #2577, by kind and state, and pick a pilot state
   ([#3914](https://github.com/getcommunityone/open-navigator/issues/3914)). The donation link from the existing channel
   waits for that pilot.

## Candidate counts and pilot recommendation (2026-12-19, pre-#2577, #3914)

Read-only measurement against the local `dev` warehouse on **2026-12-19** (`public.jurisdictions`
`max(published_at) = 2026-12-16`), using the exact `ELIGIBLE_WHERE` rule from `api/routes/community_sites.py` joined to
`public.body_membership` (`is_current OR end_date >= current_date - 365`) and `public.meeting_body` (via
`public.governing_body`). For communities (`is_government = false`), records are checked on `governing_jurisdiction_id`.
**`#2577` is still open**, so these are interim pre-`#2577` numbers and should be re-measured after `#2577` closes.

### Overall totals

| Kind | Eligible | With member | With meeting | With any record | Share with any record | Notes |
|---|---:|---:|---:|---:|---:|---|
| **Government** (`is_government = true`) | `13,244` | `0` | `8` | `8` | `0.06%` | `9,285` townships, `3,911` municipalities, `48` counties |
| **Community** (`is_government = false`) | `12,431` | `40` | `791` | `807` | `6.5%` | `12,401` CDPs, `30` non-gov counties; `130` have no `governing_jurisdiction_id` |
| **All eligible** | **`25,675`** | **`40`** | **`799`** | **`815`** | **`3.2%`** | `0` hidden takedowns; `42` inactive/fictitious municipalities and `7` consolidated-city counties excluded; `0` null `funcstat` |

**Why the government count is inflated (pre-`#2577`):**

| `jurisdiction_category` | `is_government` | Total rows | With `website_url` | Share with website |
|---|---|---:|---:|---:|
| `county` | `true` | `3,146` | `3,098` | `98.5%` |
| `municipality` | `true` | `19,474` | `15,561` | `79.9%` |
| `township` | `true` | `16,203` | `6,918` | **`42.7%`** |
| `municipality` | `false` | `12,859` | `424` | `3.3%` |
| `county` | `false` | `76` | `8` | `10.5%` |
| `township` | `false` | `20,218` | `10` | `0.05%` |

The `9,285` townships missing `website_url` make up **70.1%** of all eligible governments (`IL` `1,205`, `MN` `1,399`,
`ND` `1,294`, `KS` `1,248`, `SD` `894`, `IN` `852`, `OH` `769`).

The **8** eligible governments with at least one meeting record (all municipalities, `0` with roster members) are:
`washington_0573370` (AR, 30 meetings), `edina_2921322` (MO, 5), `fontana_dam_3723980` (NC, 3),
`forest_city_1726753` (IL, 2), `chilo_3914226` (OH, 2), `richmond_3966824` (OH, 1), `tamaqua_4276032` (PA, 1), and
`dermott_0518520` (AR, 1).

### Eligible places and record coverage by state / territory (51)

| State | Total | Govs | Comms | Any record | % with record | With member | With meeting | Gov w/ rec | Comm w/ rec | Gov twps |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AK | 201 | 0 | 201 | 0 | 0.0% | 0 | 0 | 0 | 0 | 0 |
| AL | 221 | 95 | 126 | 37 | 16.7% | 0 | 37 | 0 | 37 | 0 |
| AR | 349 | 226 | 123 | 2 | 0.6% | 0 | 2 | 2 | 0 | 0 |
| AZ | 364 | 0 | 364 | 167 | 45.9% | 0 | 167 | 0 | 167 | 0 |
| CA | 1,071 | 0 | 1,071 | 36 | 3.4% | 0 | 36 | 0 | 36 | 0 |
| CO | 216 | 16 | 200 | 22 | 10.2% | 0 | 22 | 0 | 22 | 0 |
| CT | 200 | 19 | 181 | 8 | 4.0% | 1 | 7 | 0 | 8 | 19 |
| DE | 19 | 0 | 19 | 0 | 0.0% | 0 | 0 | 0 | 0 | 0 |
| FL | 534 | 10 | 524 | 87 | 16.3% | 0 | 87 | 0 | 87 | 0 |
| GA | 215 | 83 | 132 | 33 | 15.3% | 9 | 33 | 0 | 33 | 0 |
| HI | 154 | 0 | 154 | 0 | 0.0% | 0 | 0 | 0 | 0 | 0 |
| IA | 392 | 307 | 85 | 5 | 1.3% | 0 | 5 | 0 | 5 | 0 |
| ID | 69 | 33 | 36 | 2 | 2.9% | 0 | 2 | 0 | 2 | 0 |
| IL | 1,760 | 1,596 | 164 | 1 | 0.1% | 0 | 1 | 1 | 0 | 1,205 |
| IN | 1,367 | 959 | 408 | 0 | 0.0% | 0 | 0 | 0 | 0 | 852 |
| KS | 1,554 | 1,440 | 114 | 0 | 0.0% | 0 | 0 | 0 | 0 | 1,248 |
| KY | 227 | 93 | 134 | 1 | 0.4% | 0 | 1 | 0 | 1 | 0 |
| LA | 283 | 99 | 184 | 1 | 0.4% | 0 | 1 | 0 | 1 | 0 |
| MA | 192 | 0 | 192 | 1 | 0.5% | 1 | 0 | 0 | 1 | 0 |
| MD | 373 | 10 | 363 | 1 | 0.3% | 0 | 1 | 0 | 1 | 0 |
| ME | 202 | 71 | 131 | 0 | 0.0% | 0 | 0 | 0 | 0 | 71 |
| MI | 383 | 177 | 206 | 0 | 0.0% | 0 | 0 | 0 | 0 | 139 |
| MN | 1,611 | 1,552 | 59 | 1 | 0.1% | 0 | 1 | 0 | 1 | 1,399 |
| MO | 800 | 670 | 130 | 8 | 1.0% | 0 | 8 | 1 | 7 | 282 |
| MS | 230 | 105 | 125 | 5 | 2.2% | 0 | 5 | 0 | 5 | 0 |
| MT | 387 | 24 | 363 | 42 | 10.9% | 0 | 42 | 0 | 42 | 0 |
| NC | 270 | 53 | 217 | 41 | 15.2% | 0 | 41 | 1 | 40 | 0 |
| ND | 1,494 | 1,443 | 51 | 0 | 0.0% | 0 | 0 | 0 | 0 | 1,294 |
| NE | 498 | 434 | 64 | 11 | 2.2% | 0 | 11 | 0 | 11 | 318 |
| NH | 89 | 3 | 86 | 0 | 0.0% | 0 | 0 | 0 | 0 | 3 |
| NJ | 364 | 0 | 364 | 37 | 10.2% | 15 | 23 | 0 | 37 | 0 |
| NM | 416 | 13 | 403 | 36 | 8.7% | 0 | 36 | 0 | 36 | 0 |
| NV | 86 | 0 | 86 | 2 | 2.3% | 0 | 2 | 0 | 2 | 0 |
| NY | 710 | 47 | 663 | 8 | 1.1% | 0 | 8 | 0 | 8 | 38 |
| OH | 1,310 | 972 | 338 | 2 | 0.2% | 0 | 2 | 2 | 0 | 769 |
| OK | 532 | 285 | 247 | 19 | 3.6% | 0 | 19 | 0 | 19 | 0 |
| OR | 188 | 10 | 178 | 28 | 14.9% | 0 | 28 | 0 | 28 | 0 |
| PA | 1,674 | 697 | 977 | 7 | 0.4% | 0 | 7 | 1 | 6 | 487 |
| PR | 297 | 20 | 277 | 0 | 0.0% | 0 | 0 | 0 | 0 | 0 |
| RI | 32 | 0 | 32 | 0 | 0.0% | 0 | 0 | 0 | 0 | 0 |
| SC | 244 | 43 | 201 | 7 | 2.9% | 0 | 7 | 0 | 7 | 0 |
| SD | 1,206 | 1,032 | 174 | 6 | 0.5% | 0 | 6 | 0 | 6 | 894 |
| TN | 220 | 64 | 156 | 27 | 12.3% | 0 | 27 | 0 | 27 | 0 |
| TX | 754 | 135 | 619 | 41 | 5.4% | 14 | 41 | 0 | 41 | 0 |
| UT | 85 | 11 | 74 | 6 | 7.1% | 0 | 6 | 0 | 6 | 0 |
| VA | 459 | 21 | 438 | 59 | 12.9% | 0 | 59 | 0 | 59 | 0 |
| VT | 162 | 24 | 138 | 2 | 1.2% | 0 | 2 | 0 | 2 | 11 |
| WA | 363 | 14 | 349 | 15 | 4.1% | 0 | 15 | 0 | 15 | 0 |
| WI | 494 | 297 | 197 | 1 | 0.2% | 0 | 1 | 0 | 1 | 256 |
| WV | 238 | 30 | 208 | 0 | 0.0% | 0 | 0 | 0 | 0 | 0 |
| WY | 116 | 11 | 105 | 0 | 0.0% | 0 | 0 | 0 | 0 | 0 |
| **ALL** | **25,675** | **13,244** | **12,431** | **815** | **3.2%** | **40** | **799** | **8** | **807** | **9,285** |

### Pilot state recommendation (for owner decision)

- **Recommended community-site pilot: Arizona (`AZ`).** Highest count **and** highest share with real records
  (**`167 / 364` = `45.9%`**), zero township noise, and every eligible place is a community governed by a county with
  meetings on file.
- **Runner-ups if the owner wants member rosters on the pilot pages:**
  - **Georgia (`GA`)**: `33 / 215` (`15.3%`), all `33` have meetings and **`9` also have member rosters**; `0`
    townships.
  - **New Jersey (`NJ`)**: `37 / 364` (`10.2%`), **`15` with member rosters** (most of any state); `0` townships.
  - **Texas (`TX`)**: `41 / 754` (`5.4%`), **`14` with member rosters** and all `41` with meetings; `0` townships.
  - **Alabama (`AL`)**: `37 / 221` (`16.7%`; **`29.4%`** of its `126` communities have county meetings; `0` townships).
- **Small-government pilot: wait on `#2577`.** Only `8 / 13,244` (`0.06%`) eligible governments have any record today
  (at most `2` in any single state).

### Empty-page recommendation (for owner decision)

Because **`24,860 / 25,675` (`96.8%`)** eligible places currently have neither a governing-body member nor a meeting:

- **Recommended:** leave zero-record pages **out of the `community` sitemap and default `GET /api/community-sites`
  list** so search engines and readers don't land on empty pages, while keeping direct `/community/:jurisdictionId`
  links working with their existing explicit empty states (`"No official on record."`, `"No meetings on record yet."`)
  and `noindex` until at least one record exists. (No behavior changed here; awaits the owner's decision.)

## Built: takedown (2026-12-16, #3912)

A takedown request hides a place's page at once. Claim and "From [government]" links are not built yet.

- **Table:** `public.community_site_takedown`, app-owned and created on first use (the `public.donation_action`
  pattern). One row per request. Columns: `takedown_id` bigserial **primary key**; `jurisdiction_id` text not null,
  checked against `public.jurisdictions` by the route before any row is written (no database foreign key:
  `public.jurisdictions` is a view over `gold` in the default serving mode, and a view can't be a foreign-key target); `reason` text not null (1 to 500 characters);
  `status` text (`hidden` or `restored`, default `hidden`); `requested_at` timestamptz; `restored_at` timestamptz null.
  A unique partial index allows only one `hidden` row per jurisdiction, which makes a repeat request a no-op.
- **Route:** `POST /api/community-sites/{jurisdiction_id}/takedown`, body `{"reason": "..."}`. The id may be the
  `jurisdiction_id` or the Census geoid. Answers 200 `{jurisdiction_id, hidden: true, already_hidden, requested_at}`,
  404 for an unknown place, 422 for a missing, blank or over-long reason.
- **Effect:** `GET /api/community-sites/{id}` answers **410** with `{"detail": {"hidden": true, "message": ...}}` and
  no page content, and the page drops out of `GET /api/community-sites`. Other pages are untouched.
- **Page:** on that 410, `/community/:jurisdictionId` shows a plain "Page taken down" state: the API's message and a
  link to the home page, with no place name, banner or section. It is shown at once, with no retry (a 410 is an
  answer, not a failure). Any other error still shows "This page could not be loaded." Tests:
  `web_app/src/pages/CommunitySite.test.tsx`.
- **Data minimisation:** only the reason and the time are stored. No name, email or contact is collected, and the
  reason is never logged. Anyone can ask; the review needs nothing more.
- **Restore:** an admin sets `status = 'restored'` and `restored_at`. The admin screen belongs in agile-navigator and is
  not built here.
- **Limits:** no sign-in is needed, so one address can send 3 requests at once and 5 an hour, and all addresses
  together 20 an hour (per API process). Over that the answer is a 429 that points to the contact page, so nobody can
  hide every page with a script.
- Tests: `tests/test_api_community_site_takedown_3912.py`.

## Built: a government claims its page (2026-12-16, #3912)

`POST /api/community-sites/{jurisdiction_id}/claim` (signed in) claims a government's page;
`GET /api/community-sites/{jurisdiction_id}/claim` returns the signed-in user's own claim, or null
(`api/routes/community_site_claims.py`, tests in `tests/test_api_community_site_claim_3912.py`).

- **The check is the person-claim check** ([People in meetings, claims and privacy](people-claim-and-privacy.md)). The
  user's sign-in email is hashed (sha256 of the trimmed, lower-cased address) and compared with `email_sha256` of the
  government's **current** officials in `person_government`. A match makes the claim `verified`
  (`verified_via = official_email`); anything else is `pending`, for review by hand. A `rejected` claim stays rejected.
  The email and the hashes are never returned, stored on the claim or logged.
- **Why an official's address and not the website's domain:** a page is hosted only for a government with no website
  (Eligibility rule), so there is no domain to match. An official's address on record is the government's own
  address for this purpose.
- **Only a government's page can be claimed.** A community's page has no owner: it answers 409. An unknown place is a
  404, and a page that was taken down a 410, as its detail route answers.
- **Table `community_site_claim`** (app-owned ORM table, `api/models.py`, created by `create_all`): one row per
  (`jurisdiction_id`, `user_id`); `community_site_claim_id` integer primary key; `user_id` foreign key to `user`;
  `status` `pending` | `verified` | `rejected`; `verified_via`; `person_id` (the matching official, kept for review);
  `created_at`, `updated_at`. `jurisdiction_id` has no database foreign key, for the same reason as the takedown table
  (`public.jurisdictions` is a view). It is a runtime table: in `RUNTIME_WRITTEN_TABLES`, `RUNTIME_OWNED`, the
  Makefile's `PII_EXCLUDE_TABLES` and migration 119's revoke list, so the read-only role, the cache hash and the
  shareable dumps all leave it out.
- **A claim changes nothing on the page yet.** The government's own links and short description, shown as "From
  [government]", are the next slice; review of pending claims belongs in agile-navigator (AGENTS.md, "Admin pages live
  in agile-navigator").

**Decision (cloud worker 1, 2026-12-16):** a claim can be made only by a current official's address. A former
official's address on record doesn't verify, because it no longer speaks for the government.

## Built: "From [government]" (2026-12-16, #3912)

A government that has claimed its page through an official's address can add its own short description and links.
The page shows them in their own section, headed "From [government]" and marked "Written by [government], not by
CommunityOne". They sit under the page heading and never replace or edit a section built from the record.

- `PUT /api/community-sites/{jurisdiction_id}/statement` (signed in) takes `{description, links}`. Only a user whose
  claim on that place is `verified` may write (403 otherwise). A community's page answers 409 and a taken-down page 410,
  as the claim route does.
  - `description`: plain text, at most 400 characters.
  - `links`: at most 5, each `{label, url}`, a label of at most 60 characters and an `https://` address.
  - An empty description with no links removes the statement.
- `GET /api/community-sites/{jurisdiction_id}` returns it as `from_government` (`government_name`, `description`,
  `links`, `updated_at`), or null. It shows only while the claim it was written under is still verified, so rejecting
  the claim hides it at once. A takedown hides the whole page, statement included.
- Table `community_site_statement`: app-owned, one row per `jurisdiction_id` (unique). Primary key
  `community_site_statement_id`; foreign key `community_site_claim_id` → `community_site_claim` (delete cascades). No
  email, name or user id is stored on it. It is listed as a runtime table everywhere the claim table is (the cache hash
  exclusions, the Neon sync, the backup exclusions and migration 119's revoke list).
- Tests: `tests/test_api_community_site_statement_3912.py`, `web_app/src/pages/CommunitySite.test.tsx`.

**Decision (cloud worker 1, 2026-12-16):** any `https://` address may be linked, because a hosted page exists only for
a government with no website of its own, so there is no domain to hold the links to. The links carry
`rel="nofollow"`.

Not built yet: the form a verified claimant uses on the page (the API is ready), suggested links from civic groups
("Suggested by [group]"), and the admin review of pending claims in agile-navigator.

## Built: the claimant form (2026-12-19, #3912)

On `/community/:jurisdictionId` for a government's page, a signed-in reader sees an "Official of this government?" panel. Nothing shows for signed-out readers, community pages or taken-down pages.

- No claim yet: a **Claim this page** button (`POST /api/community-sites/{id}/claim`).
- Pending: plain words that the claim waits for review; rejected: that it was not accepted. No form.
- Verified: a form with a description (at most 400 characters) and up to 5 labelled https links, saved with `PUT /api/community-sites/{id}/statement`. The form checks the same limits the API does (`checkStatementDraft` in `web_app/src/lib/communitySites.ts`). Saving with nothing filled in removes the statement. After a save the page reloads and shows "From [government]".

Still left: suggested links reviewed by hand, and admin review of pending claims and restore of a taken-down page (agile-navigator).
