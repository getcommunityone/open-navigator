# Official and campaign website links: neutrality checklist (draft, #5039)

> **Status: Draft design notes — not legal advice, not cleared for public launch.**
> CommunityOne is a 501(c)(3) nonprofit. Per `AGENTS.md` and
> [Nonprofit law and neutrality](nonprofit-law-and-neutrality.md), an agent does not decide whether a feature is legal.
> This page gathers published IRS rules and free/pro-bono resources so the owner can review a conservative design
> before building any public-facing campaign comparison feature.

## Primary IRS sources (self-service reading)

- [IRS — Restriction of Political Campaign Intervention by Section 501(c)(3) Tax-Exempt Organizations](https://www.irs.gov/charities-non-profits/charitable-organizations/restriction-of-political-campaign-intervention-by-section-501c3-tax-exempt-organizations)
- [IRS Revenue Ruling 2007-41](https://www.irs.gov/pub/irs-drop/rr-07-41.pdf) — 21 concrete examples covering voter education, candidate guides, issue advocacy, and websites.

## Free nonprofit technical assistance and pro-bono options

- **Bolder Advocacy (Alliance for Justice):** free published 501(c)(3) voter-education factsheets and a free technical-assistance hotline for nonprofits.
- **Law school nonprofit clinics** and **state/local Volunteer Lawyers Programs** (for pro-bono review once a concrete mockup exists).

## Conservative safe-harbor checklist (before shipping any public feature)

- [ ] **Official `.gov` pages first.** Prefer official government bio/directory pages (e.g. city websites already used by `contact_official` and `dbt_project/seeds/official_photo_override.csv`).
- [ ] **Equal treatment of every candidate in a race.** Never show a campaign website or stated platform for an incumbent alone while omitting other candidates in the same race.
- [ ] **No ratings, scores, or verdicts.** Never grade, score, rank, or label statements as "consistent", "inconsistent", "promise kept", or "promise broken".
- [ ] **Plain sourced record only.** Show verbatim quotes, dates, and source links side-by-side and let the reader draw their own conclusions.
- [ ] **No donate/give links or fundraising totals.** Exclude donate, volunteer-signup, and fundraising pages entirely (`#4310`).
- [ ] **No endorsements or loaded words.** Follow the neutral-voice rules in `AGENTS.md` (`#4493`).
- [ ] **Visible neutrality line.** Display `NEUTRAL_LINE` (`web_app/src/utils/neutralLine.ts`, `#4570`) where readers will see it, not only behind an info icon.
- [ ] **Owner sign-off recorded** before enabling any campaign URL display in production.

## Proposed source hierarchy (when approved)

1. **Official government directories (`.gov` / city sites)** — cleanest baseline for bios, roles, and headshots.
2. **State/local candidate and campaign-finance filings** — authoritative and covers every candidate in a race equally.
3. **Structured civic registries** (e.g. Wikidata `P856` official website, Ballotpedia) — check each source's license and terms of service first.
4. **Curated CSV seed** modeled on `dbt_project/seeds/official_photo_override.csv` — smallest, verifiable way to start.

## Proposed minimal schema (not yet built)

| Column | Purpose |
| --- | --- |
| `full_name` | Person's full name matching `contact_official` |
| `state_code` | Two-letter state code |
| `url` | Policy/bio/platform page URL (**never** a donate page) |
| `source_type` | `gov`, `campaign`, or `registry` |
| `verified_date` | ISO date (`YYYY-MM-DD`) when the URL was checked |
| `source_ref` | Where the URL came from (filing, registry, or official directory) |

## Open questions for legal review

1. Does placing a sitting official's campaign platform page beside dated public-meeting statements qualify as nonpartisan voter education under Rev. Rul. 2007-41 when done identically for every candidate in a race?
2. Should campaign links be hidden entirely during active election windows unless every ballot-qualified candidate's link is populated?
