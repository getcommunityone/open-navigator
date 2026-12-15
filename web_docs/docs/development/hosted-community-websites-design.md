---
title: Free hosted websites for places with none (design)
description: Design for a free, simple website for each Census community or small government with no website of its own, built only from records we hold, clearly marked as not official, with the .gov path, outreach, claiming, an optional donation and privacy limits (#2754).
---

# Free hosted websites for places with none (design)

Issue [#2754](https://github.com/getcommunityone/open-navigator/issues/2754). This is the owner's idea of 2026-12-09,
scoped further the same day. This page is a **design for a go / no-go decision**. Nothing here is built, and no
government or person is contacted because of it.

**Status: waiting for the owner's go / no-go.** Written 15 Dec 2026 by a cloud session. The follow-up issues at the end
are filed only after a go.

## The question

Some places have no website: residents there can't find, in one place, what their local government decided, when it
meets, and who represents them. Can we give each such place one simple page, built from records we already hold?

## Who it serves

Two kinds of place, with different rules:

| Kind | What it is | Candidates | Can it get `.gov`? |
|---|---|---|---|
| **Census community** | A census-designated place or other place with no government (`jurisdictions.is_government = false`), governed by a town, township or county ([Communities and the government that runs them](community-governing-body.md), #2753) | `jurisdictions` where `is_government = false` and `website_url` is null | No: it isn't a government. The site stays ours, labelled not official |
| **Small government** | An active city, town, township or county (`is_government = true`) with no website on file | `jurisdictions` where `is_government = true` and `website_url` is null | Yes, free through CISA's registrar ([get.gov](https://get.gov/domains/eligibility)), but only the government can request it |

**Count before sizing.** The owner's count of 2026-12-09 is in the issue. Town websites aren't matched yet (#2577), so
the "no website" count for towns is far too high. The candidate counts are measured again after #2577, and only then
put on this page. No estimate is written here before that.

## What the page shows

Only real records, each linking to its source. Where we hold nothing, the page says so. It is the
`CLAUDE.md` "No Fabricated Data" rule: no stand-in text, no sample meeting, no placeholder official.

| Section | From | Empty state |
|---|---|---|
| A banner at the top: **"This is not an official government website."** It names and links the governing body (for a community: its `governing_jurisdiction_id`; for a government: its own record and, once it has one, its official site) | `jurisdictions` | Always shown |
| Coming up: the next meetings and their agendas | `event_meeting`, agendas we hold | "No upcoming meeting posted yet." |
| What was decided: recent decisions, each quoting its record | decisions and meeting readings | "No decisions on record yet." |
| This week: a link to the place's weekly edition | `/this-week/:jurisdictionId` ([weekly edition](weekly-edition-design.md)) | Hidden when the place has no edition |
| Who represents you: officials with their office and official contact only | `contact_official` and the officials list | "No official on record. Contact <governing body>." with its official phone, when we hold one (#2481) |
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

**Address: decision for the owner at go.** The options are a path on our own site (`/p/<state>/<place-slug>`) or a
subdomain per place. A path is simpler and needs no DNS per place. A subdomain looks more like a town website, but it
must never look like a `.gov` site.

## Not official, and the hand-off

- Every page carries the banner above. The page title, footer and social preview say "a CommunityOne page about
  <place>", never "<place> official website". No government seal, logo or colours are used.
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

## Outreach

- **Only the owner contacts a government**, at its official address, by hand. No agent and no automation sends
  anything (AGENTS.md, Contact). Drafts may be prepared for the owner to send.
- A first message offers three things, none of them conditional: the free page, help with the `.gov` request, and
  the right to correct or remove the page.
- Residents are never contacted. A resident who asks for their place's page is answered; nobody is emailed unasked.
- Any later bulk message follows CAN-SPAM: who it is from, why, and how to opt out.

## Who can claim or edit it

- **Nobody edits the record.** The sections are copied from public records. A correction changes the record we hold,
  through the same correction flow as the rest of the site, never by typing text onto the page.
- **A government can claim its page**, through its official address only, as officials claim their profiles
  ([People in meetings, claims and privacy](people-claim-and-privacy.md)). A claimed page may add the government's own
  official links (its `.gov` site, its agenda portal, its official phone) and its own short description, shown as
  "From <government>".
- **A community's page has no owner.** A civic group can suggest a link (a library, a community association). It
  is reviewed by hand, and shown as "Suggested by <group>". Personal pages and private residents' contacts are never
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

## Follow-up issues (filed only after a go)

1. Re-measure the candidates after #2577, by kind and state, and pick a pilot state.
2. The page itself: route, sections, empty states and the not-official banner, with tests that every section links to
   its record.
3. Government claim and the "From <government>" links.
4. The `.gov` help page (steps and the facts we can prepare), and the owner's outreach draft.
5. The donation link, from the existing channel, with the rule that it changes nothing shown.
