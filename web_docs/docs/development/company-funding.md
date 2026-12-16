---
title: Company funding
description: How companies we track are linked to the nonprofits their foundations fund (IRS 990 grants), and the options for linking companies to contributions to leaders.
---

# Company funding

Issue: [#1073](https://github.com/getcommunityone/open-navigator/issues/1073).

The question: which nonprofits and which leaders does a company support with money? This page records what is
linked today (company foundations → nonprofits, from IRS 990 grants we already hold) and compares the sources that
could link companies to leaders (campaign contributions and lobbying). None of the leader sources is loaded yet.

## What is linked: company → foundation → grantee

Companies mostly give to nonprofits through a foundation, which files its own IRS return. We load 990
Schedule I grant lines into the `grant` mart (grantor EIN → grantee, cash amount, purpose, tax year, filing URL).
What was missing was the step from a company to its foundation.

| Layer | Object | Grain | Keys |
|---|---|---|---|
| Seed | `company_foundation` | one row per (company, foundation) | (`company_key`, `foundation_ein`) unique; `foundation_ein` unique |
| Mart | `company_grant` | one row per 990 grant line from a linked foundation | PK `grant_id`; FKs `grant_id` → `grant`, `master_org_id` → `mdm_organization`, `foundation_master_org_id` → `mdm_organization`, `grantee_master_org_id` → `mdm_organization` (nullable) |
| API | `GET /api/organizations/{id}/funding` | `funds[]` (grantees), `funded_by[]` (companies) | — |
| UI | `/organizations/:masterOrgId` | **Funds** and **Funded by** sections | — |

### Rules for a seed row

A foundation is added to `company_foundation` only when both hold:

1. its EIN is a `grantor_ein` in the `grant` mart, and
2. a public page ties it to the company. The row keeps that page (`source_url`), the verbatim sentence
   (`source_excerpt`) and the date it was read (`verified_on`).

EINs are never guessed. `relationship` says how the two are tied:

- `founded_by_company`: the company started it, and it is a separate 501(c)(3).
- `governed_by_company`: its board is made up of the company's executives.
- `controls_company`: the nonprofit controls the company.

The company's `master_org_id` is not stored in the seed. `company_grant` looks it up by `company_key` in
`topic_company` (data center companies, short-term rental platforms and the topic companies from #1052). That way the
link survives an MDM rebuild that changes the hash. A company without a `master_org_id` can't be linked: the
mart's FK to `mdm_organization` needs one.

### Linked today (local warehouse, 2026-11-26)

| Company | Foundation (EIN) | Relationship | Grant lines | Total reported | Tax years |
|---|---|---|---|---|---|
| Airbnb | Airbnb.org (83-3135259) | founded by Airbnb; a separate 501(c)(3) (kept as its own org in MDM, #1015) | 56 | $18,528,372 | 2020–2023 |
| Oracle | Oracle Health Foundation, formerly First Hand Foundation (43-1725294) | governed by Oracle executives | 86 | $18,385,477 | 2021–2023 |
| OpenAI | OpenAI Foundation, formerly OpenAI Inc (81-0861541) | the nonprofit that controls OpenAI Group | 25 | $12,683,542 | 2019–2023 |

Totals are SQL sums of the amounts on the 990s. Some caveats:

- **Oracle Health Foundation** was Cerner's foundation before Oracle bought Cerner (2022). Its 2021 lines were filed
  as "First Hand Foundation". `company_grant.grantor_name_on_filing` keeps the name used on each filing. The page shows
  every grant under the foundation's EIN, including those from before Oracle owned it.
- The OpenAI Foundation is not a corporate giving arm. It is the nonprofit parent that controls the company. It is
  linked because its grants are money that comes from the OpenAI organization, and `relationship` says which kind of
  tie it is.
- A grant to a donor-advised fund (for example Oracle Health Foundation's 2023 transfer to National Philanthropic
  Trust) is shown as the 990 reports it. Where the money went after that is not in the 990.

### Why the big names are still missing from `company_foundation`

The `grant` mart now has two kinds of line, told apart by `filing_form` (#1074):

| `filing_form` | Source | Years | Notes |
|---|---|---|---|
| `990` | Schedule I Part II of a public charity (GivingTuesday `ScheduleIPart2Grants`) | as loaded | recipient EIN is often present |
| `990-PF` | Part XV grants paid by a private foundation (GivingTuesday datamart `990PFPart14Grants3A`, snapshot 2026-10-30) | tax years 2023, 2024 and 2025 (2025 is still being filed) | no recipient EIN, so the grantee is carried by name, city and state; the recipient's foundation status lands in `irc_section` |

The 990-PF lines are loaded by `python -m ingestion.givingtuesday.load --datamart pf_grants` into
`bronze.bronze_990pf_grants` (every source column kept as text), and replaced by tax year on a re-run. The loader takes
the three most recent tax years with at least 100,000 grant lines. `stg_grants_gt990pf__grants` types the columns and the
`grant` mart unions it with the Schedule I staging model. A foundation's lines only reach `grant` when its EIN resolves to
an `mdm_organization_nonprofit` record (`grantor_master_org_id` is NOT NULL).

What is still not done: linking the corporate foundations (Google, Microsoft, Motorola Solutions, Expedia and others) to
their companies in `company_foundation`. Each link needs a public page that ties the foundation to the company, and
several tracked companies (Smith & Wesson, Axon, Motorola Solutions and other `topic_companies`) have no `master_org_id`
in `topic_company`. That is a follow-up; the 990-PF grants are now in the mart for it to build on.

### What `grant` leaves out (owner decision, 2026-12-09)

Two kinds of line are not grants in the sense the site means, and the first 990-PF load showed them at the top of the
amount ranking (a single $8.1B line). Both stay in bronze and staging; only the marts treat them differently.

1. **Transfers within the same charity are left out of `grant`.** Grantor and grantee have the same core name: uppercase,
   punctuation dropped, the words THE, TRUST, FOUNDATION, FUND, INC, INCORPORATED, CORP, CORPORATION, CO, LLC, OF and
   AND removed, spaces squeezed, at least 4 characters. `GATES FOUNDATION TRUST` to `GATES FOUNDATION` is the case that
   motivated it. The staging models carry the flag `is_same_charity_transfer` on both forms. The rule is applied to
   **990-PF lines only**: it flags 535 lines there (about $13.9B, mostly the two Gates trust transfers) but 35,872 lines
   ($82B) on Schedule I, where it mostly catches a university or hospital foundation paying the institution it supports
   (UC Berkeley Foundation to UC Berkeley, a hospital foundation to its hospital). Those are separate legal entities and
   real grants, so they stay in `grant`.
2. **Free medicine is tracked in `patient_assistance_grant`, not in `grant`.** Patient assistance programs (Sanofi Cares,
   Genentech Patient Foundation, Johnson & Johnson Patient Assistance Foundation, Bayer, GSK, Teva Cares, Boehringer
   Ingelheim Cares and others) file a 990-PF whose "grants" are the value of the drugs given to patients, with the
   grantee as a description ("Eligible Patients", "HIPAA regulations prevent the listing of names"). Owner: free medicine
   is a huge part of health care and belongs in the health care part of the app. The mart is one row per line (PK
   `grant_id`, FK `grantor_master_org_id` to `mdm_organization`, nullable) with the grantor, tax year, amount, grantee as
   filed, purpose, `filing_form`, `source_url` and the rule that classified it (`matched_rule_id`, `matched_field`,
   `matched_pattern`). It is a public serving view. A UI for it is a separate follow-up.

   **API (#2945).** `GET /api/health/free-medicine?state=&tax_year=&limit=` (`api/routes/free_medicine.py`) returns
   `{available, as_of, state_code, tax_year, attribution, how_valued, state_note, items: [{grantor_ein, grantor_name,
   company_name, tax_year, amount, grant_lines, source_url}]}`: one item per program (EIN) and tax year, the amount
   summed as filed, largest first, `tax_year` as a string. `how_valued` is the ⓘ text: amounts are the value of the
   medicine as filed, usually at drug prices, never ranked with cash grants. `state` filters on the recipient state as
   filed; most lines name patients rather than a place, so a state view carries `state_note` saying it is partial.
   `company_name` is null until a served table links each program to its drug company (it is never guessed from the
   program's name). Not published yet: 200 with `available: false`.

   **Panel (#2945).** The Access to health care story's "What you can do" screen shows a Free medicine block
   (`web_app/src/components/stance/FreeMedicinePanel.tsx`, helpers in `utils/freeMedicine.ts`): the first five programs,
   each once at its latest tax year, with the medicine it reported giving, as filed, the tax year and a link to the return. Its ⓘ holds `how_valued`,
   the `state_note` on a state and the source with its date. The scope label follows the filter the route applies: the
   state, else National (the route has no city filter, so a town scope reads its state). A program with no company link
   shows none; a missing amount reads "No amount filed"; no rows, a table not published yet, or a failed load each say
   so in words. Still to build: the program → drug company link.

The classification is the seed `patient_assistance_pattern` (pattern, field = grantee | purpose | grantor, and an optional
`also_grantee` pattern). A line takes the lowest `pattern_id` it matches. Two choices keep it from catching ordinary
giving: a bare "Cares" in the grantor name is not enough (7-Eleven Cares, JCPenney Cares and many more are ordinary
corporate foundations), so the Cares rule names the drug makers; and the purpose patterns ("provide ... medication",
"pharmaceutical products") only count when the grantee is a description such as "See attached" or "Various patients",
because a community funder's grant to a named clinic for a "Medication Assistance Program" is a grant to that clinic.
`int_grants__line` holds the shared decisions so both marts read the same classification.

### Amended returns: latest filing only (#3791)

An organization that amends its return files a second 990 or 990-PF for the same tax year, and both filings list the
same grants. Before #3791 both reached `grant`, because `grant_id` hashes `source_url`: on 2026-12-15, 633,474 of
10,165,131 lines belonged to a grantor and tax year with more than one filing, and up to 123,236 (1.2%) were repeats,
inflating grant totals and rankings. `int_grants__line` now keeps, for each grantor, tax year and form, only the lines
of the latest filing: the one with the highest IRS e-file object id in `source_url` (object ids rise with the date the
IRS processed the return; a line with no object id loses to one that has it). So `grant` and
`patient_assistance_grant` follow the same rule. Identical lines within one filing still collapse to one `grant_id`,
as before, and the bronze rows stay. The dbt test `assert_grant_line_one_filing_per_grantor_year` fails if any
grantor, tax year and form has lines from two filings; it has no reviewed exceptions yet (a short-year return would be
the first to add there).

### Serving

`company_grant` is in the public serving list (`publish_public_serving.sql`) and in the Neon mirror list
(`sync_public_to_neon.py`). It is about 0.2 MB (167 rows), and it carries the grantee's name and location itself, so it
doesn't need `grant` or `mdm_organization` on Neon. The organization page itself
404s on Neon for an organization that is only in `mdm_organization` (not served there). So **Funded by**
shows on the hosted site only for grantees that have a served company or nonprofit record.

## Contributions to leaders: options

Nothing below is loaded. Loading is a follow-up issue. For each source the table says who it covers, what it would tell
us about the companies we track, and what it would tell us about Tuscaloosa officials.

| | FEC (OpenFEC API) | Alabama FCPA (Secretary of State) | Federal lobbying (Senate LDA API) |
|---|---|---|---|
| Covers | Federal candidates (President, Senate, House), party committees and PACs | State and county candidates and political committees in Alabama | Registered federal lobbyists and the clients they lobby for |
| Access | Free REST API (`api.open.fec.gov`) with a free key from api.data.gov; bulk files on fec.gov | Electronic filing search and data download on the Alabama FCPA reporting site; terms to be checked before loading | Free REST API (`lda.senate.gov/api`); registering for a key raises the rate limit |
| Company link | A corporation can't give to a federal candidate directly. Its PAC (separate segregated fund) can, and that PAC is a committee in the FEC data. Individual contributions over $200 are itemized with employer and occupation, so "employees of X" can be grouped by the employer text (messy, not an org link) | Contributions are reported by contributor name. Corporate contributors appear by name and would need matching to `mdm_organization` | LD-1/LD-2 reports name the client company, the issues lobbied and the quarterly spend. LD-203 reports list the contributions that lobbyists and registrants made to federal candidates |
| Tuscaloosa officials | Only officials who run for federal office, or who give to federal candidates themselves. Useful for the members of Congress who represent Tuscaloosa and the company PACs that give to them | State legislators and county officials for Tuscaloosa; any city official who has run for state office. **Municipal candidates (mayor, city council) file with the city clerk under the FCPA, mostly on paper**, so the council members' campaign reports are not in the state system | No local officials. It shows which tracked companies lobby Congress, on what issues, and how much they spend |
| Effort | Low: clean API, stable IDs (candidate_id, committee_id) | Medium: name matching. City-level data would need records requests or scanning paper filings from the clerk | Low to medium: clean API; client names need matching to `mdm_organization` |

### Recommendation

1. **FEC first** for the company → federal leader link: load the tracked companies' PACs (by committee name and
   connected organization) and their Schedule B contributions to candidates. This connects money to people with
   stable IDs.
2. **Senate LDA second**: the client name of each tracked company → lobbying spend and issues. This answers "what does
   this company want from government", and the issue codes match our topics (for example data centers and energy).
3. **Alabama FCPA third**, for the state legislators and county officials who represent Tuscaloosa. For the city
   council, ask the Tuscaloosa city clerk for the municipal campaign finance reports. Don't scrape scanned filings
   without a decision on OCR quality and privacy (contributor home addresses are on the forms).

All three show money given, not influence. A page that shows a contribution must show the filing it came from and
must not suggest a contribution caused a vote.
