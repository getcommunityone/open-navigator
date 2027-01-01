---
title: Research and partners
description: The research CommunityOne uses, the /research page for academics, and how researchers, local officials and legislatures can partner with us, verify a profile and send feedback that reaches GitHub and Jira.
---

# Research and partners

Issue [#4762](https://github.com/getcommunityone/open-navigator/issues/4762) (story CIV-3.2). Decided by the owner on
2026-12-19.

## The decision

CommunityOne gets a second, quiet section for academics: a page at `/research`, linked only from the footer on computers ("For
researchers"; phones have no link to it since #6028), so it never crowds the main site. It lists every piece of academic research we use or cite and highlights
it: what we use it for, where it shows on the site, and how to cite it. From there we invite the authors to partner with
us. Local officials and legislatures get partner offers of their own, built on the profile claims that already work.

The work is split into five parts, each with its own issue and pull request:

| # | Part | Issue |
|---|---|---|
| 1 | The research catalogue and the `/research` page | [#4762](https://github.com/getcommunityone/open-navigator/issues/4762) |
| 2 | The partner offers page for researchers, local officials and legislatures | [#4768](https://github.com/getcommunityone/open-navigator/issues/4768) |
| 3 | Researcher claims (ORCID and the verification fee) and legislator claims | [#4769](https://github.com/getcommunityone/open-navigator/issues/4769) |
| 4 | The partner feedback loop into GitHub and Jira | [#4770](https://github.com/getcommunityone/open-navigator/issues/4770) |
| 5 | Outreach to the authors and legislatures, drafted for the owner | [#4771](https://github.com/getcommunityone/open-navigator/issues/4771) |

## What each partner is offered

| Who | Partner offer | Profile |
|---|---|---|
| **Researchers** (authors of a work we list) | Data access (exports and an API key with higher limits); a review of how we use their method, shown as "Method reviewed by" once they have reviewed it | A researcher profile listing their works and where the site uses them, with a **Verified** badge |
| **Local officials and their governments** | A review of their place's pages (meetings, decisions, summaries), with fixes through [Corrections](./people-claim-and-privacy.md); data access | The official's profile claim that already works (#1062), unchanged |
| **Legislatures and legislators** | A review of their legislature's bill pages; data access | Legislators (`public.legislator`) claim through the same check officials use: a hash of their official email |

Joint studies are not offered for now.

## Verification

- **A researcher is Verified when both are true:** their ORCID sign-in lists the DOI of a work we serve, **and** they have
  paid a **$1 verification fee** with a real receipt. ORCID proves they wrote the work; the paid receipt proves a real,
  accountable person stands behind the account. Neither alone is enough.
- **A work with no DOI**, or an author with no ORCID match, verifies with the fee and a review by hand.
- **It is a fee, never a donation.** It pays for the verification. It is never called a donation, earns no donation
  receipt and goes through PayPal (whose webhook signature check already works, #4484), not Zeffy or Every.org, which
  only take donations. The card and billing details stay with PayPal: we store only the payment id, amount, date and
  receipt link. An accountant confirms how the fee is booked before it goes live.
- **The same fee for everyone, waived on request.** Anyone may ask for the fee to be waived (students, researchers
  outside the US, anyone), with no means test.
- **Against card testing:** the fee can be paid only by a signed-in account, once per account, with PayPal's fraud
  screening on.
- **Officials and legislators pay nothing and get no badge.** Their official email is the verification, and a fee would
  look like paying to be shown.
- **"Verified" is not an endorsement.** It says who someone is. A verified profile is not a ranking or a recommendation.

## Neutrality (#4310)

- No "partner" badge on any official, legislator or candidate. A partnership is recorded against the office or the
  government, not shown on a person, and every official and legislature gets the same offer in the same words.
- A claimed profile's edits can't carry campaign content: no election, vote-for or fundraising language.
- Pages for officials and legislatures show the neutral line (`NEUTRAL_LINE`).

## Partner offers (part 2, built in #4768)

- `/partners` (`web_app/src/pages/PartnersPage.tsx`, footer-only link and sitemap route) describes the same offer in plain
  neutral words for researchers, local officials, and legislatures, carries `NEUTRAL_LINE`, and states that a partnership
  is not an endorsement.
- Data-access keys are stored hashed in the app-owned `partner_api_key` table via `POST /api/partners/api-key`
  (`api/routes/partners.py`, returning the plaintext key once).
- `/research` links directly to `/partners`.

## Feedback loop (part 4, built in #4770)

Feedback from a partner (a wrong figure, a concern about how we use a method, a data request) goes to a review queue
first, never straight to a public issue: the repository is public, and a partner's words may name people.

1. The partner sends feedback from their profile (`PartnerFeedbackSection` on `web_app/src/pages/Profile.tsx`).
   `POST /api/partners/feedback` stores it in the app-owned `partner_feedback` table (`api/models.py`: PK
   `partner_feedback_id`, FK `user_id` → `user`, `partner_kind`, `about_path`, `body`, `status` in
   `received` / `logged` / `fixed` / `rejected`, nullable `github_issue_number`, `created_at`). Nothing is published on
   submit.
2. The partner checks their own submissions and statuses through `GET /api/partners/feedback`.
3. Moderators triage via `GET /api/admin/partner-feedback` and `POST /api/admin/partner-feedback`
   (`api/routes/partners.py`), rejecting, marking fixed, or accepting feedback. Accepting opens a GitHub issue with a
   `Story:` line and the `partner-feedback` label using the reviewed feedback text only — never the partner's email or
   name.
4. The triage screen lives in `agile-navigator` (#3248), which runs `tracker_sync.py attach --apply` to attach the Jira
   subtask.

## The research catalogue (part 1, built)

Four `public` tables, from hand-checked dbt seeds (`dbt_project/seeds/research_*_seed.csv`):

| Table | One row per | Primary key | Foreign keys |
|---|---|---|---|
| `research_work` | paper, dataset, codebook or research group | `research_work_id` | |
| `research_author` | author or founder, by published name only | `research_author_id` | |
| `research_work_author` | author on a work, in the work's order | (`research_work_id`, `research_author_id`) | both |
| `research_work_use` | way we use a work: `data`, `method` or `cited` | `research_work_use_id` | `research_work_id` |

- **Only real, checked entries.** Every title, author list, year, venue and DOI was checked on 2026-12-19 against
  Crossref, DataCite, OpenAlex or the publisher's own page. A work we couldn't confirm is left out: the 2014 Policy
  Frames Codebook conference paper is not in any registry we could read, so we list the peer-reviewed Media Frames
  Corpus paper (ACL 2015) that annotates the same frames.
- **Only works we use.** A work with no use is not served (`tests/test_research_catalogue_4762.py`), and every
  `used_on_path` must be a public route in `web_app/src/data/seo/routes.json`.
- **Authors' privacy.** We store an author's published name only. `orcid` stays empty until the author verifies; no
  personal email, ever.
- **The citation is built, not typed.** `GET /api/research` builds a `@misc` BibTeX entry from the served fields, so it
  never disagrees with the page and never calls a conference paper a journal article.
- `citations.md` keeps the long-form credits for every source, and points to `/research` for the academic ones.

`GET /api/research` → `{available, works: [{research_work_id, title, work_type, year (string), venue, doi, url, license,
bibtex, authors: [{research_author_id, display_name, orcid, author_role}], uses: [{use_kind, how_we_use,
used_on_path}]}]}`. While the tables aren't published it answers `{available: false, works: []}` and the page says the
list isn't available.

**Adding a work:** add rows to the four seeds, checking every field against a registry or the publisher's page, then run
`dbt seed` and `dbt run` for the four `research_*` models.
