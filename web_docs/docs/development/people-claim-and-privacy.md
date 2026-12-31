---
title: People in meetings, claims and privacy
description: What CommunityOne Navigator stores about people named in public meetings, how they can claim, correct or remove how we show them, and why private residents are never enriched or emailed uninvited.
---

# People in meetings, claims and privacy

Epic: [#1061](https://github.com/getcommunityone/open-navigator/issues/1061). Decided 2026-11-26. The pilot place is
Tuscaloosa, Alabama.

## The decision

People named in meetings fall into two groups, and they are treated differently.

| Group | Examples | What we store | How we reach them |
|---|---|---|---|
| **Public roles** | council members, the mayor, commissioners, city staff in their role | Name, office, official email and phone, official photo and biography, each with its source page | An invitation, drafted for the owner to send, to their **official** address, asking them to claim and correct their profile ([#1062](https://github.com/getcommunityone/open-navigator/issues/1062)) |
| **Organizations** | businesses, churches, schools, nonprofits and developers named as applicants or petitioners | The organization in MDM, linked to the meetings that name it, with the quoted evidence ([#1063](https://github.com/getcommunityone/open-navigator/issues/1063)) | Their public channels (website contact, filings) |
| **Private residents** | people who spoke during public comment | Only what the record says: the quote, the meeting, and the name shortened to "First L." | **They come to us.** Every quote offers "Is this you?" ([#1064](https://github.com/getcommunityone/open-navigator/issues/1064)) |

**We do not look up a private resident's home address, church, school, workplace or personal email, and we do not email
them uninvited.** That includes data brokers, people-search sites, social media and scraping.

## Why

- **Safety.** A record that links what a resident said about a contested project to where they live, worship or send
  their children is a dossier. If it leaked or were misused, it could be used to harass them. Their comment is already
  public; their home life is not.
- **Our own rules.** The PR rubric (`.claude/review-rubric.md`) treats private personal information added to the
  warehouse as a blocking finding. Public records (officials, meetings, votes) are fine.
- **Law and terms.** Unsolicited email to addresses found through brokers or scraping brings in CAN-SPAM and state
  privacy laws that give people rights over profiling (California, Virginia, Colorado and others). It usually breaks
  the source's terms as well.
- **Trust.** A surprise email showing we know where someone lives makes people feel watched, not invited. A person who
  finds their own quote and chooses to claim it gives us consent and better data.

## What a resident can do (#1064)

1. On any quoted comment, choose **Is this you?**. To hide their name or remove the quote, no sign-in is needed: the
   panel offers an email with the quote's id and page filled in. To show or correct a name, they sign in.
2. Verify by confirming the meeting and the gist of what was said. Approval is manual during the pilot.
3. Then:
   - add their full name or organization;
   - correct the attribution;
   - **hide** their name (the quote then reads "A resident");
   - **remove** the quote (the link to the public recording stays, because the recording is the government's record);
   - tell us how to improve.

Hide and remove take effect on the site within a day. Anything a resident adds is theirs to change or delete.

### Built so far: the request and its table (#1064, first slice)

**Endpoints** (all need a signed-in user; `api/routes/speaker_claims.py`, tests `tests/test_api_speaker_claims.py`):

| Method and path | Body | Returns |
|---|---|---|
| `POST /api/people/comments/{public_comment_id}/claim` | `{requested_action, confirms_meeting, gist?, display_name?, note?}` | 201 `{speaker_claim_id, public_comment_id, requested_action, status: pending, created_at}`; `404` when the id isn't a served comment |
| `GET /api/people/comments/{public_comment_id}/claim` | | the signed-in user's own requests on that comment, newest first |
| `DELETE /api/people/comments/claims/{speaker_claim_id}` | | 204; deletes the user's own request and everything they typed. Anyone else's id answers `404` |

`public_comment_id` is the id a quote carries on the site: a `public.public_comment` id (stance quotes) or a
`public.meeting_comment` id (the data center quotes, served as `data_center_comment_id`). The API checks it against
both and records which (`comment_source`).

| `requested_action` | What the person asks | Needs |
|---|---|---|
| `claim` | show their full name or organization | `confirms_meeting: true`, the `gist` of what they said, and `display_name` |
| `correct` | fix the attribution | `confirms_meeting: true`, the `gist`, and `display_name` or a `note` |
| `hide` | show "A resident" instead of their name | nothing more (no name accepted) |
| `remove` | take the quote down; the recording link stays | nothing more (no name accepted) |
| `feedback` | tell us how to improve | a `note` |

Hide and remove need no verification, because a removal is honoured when the risk to the person is plausible; a
moderator still decides. One user may hold at most five open requests on one comment and twenty across all comments (429 after that). The response
never echoes what the person typed, and the logs record only the ids and the action.

**Storage.** `speaker_claim`, app-owned like `person_claim` (created by `Base.metadata.create_all`, runtime-owned in
the Neon sync, outside the data-version hash, revoked from `public_reader` in migration 119): one row per request, PK
`speaker_claim_id`, FK `user_id` → `user` (deleting the account deletes a `claim`, but keeps a `hide` or `remove` with the
account cleared: [Account deletion](./account-deletion.md)). `public_comment_id` is text, not
a foreign key, because dbt drops and rebuilds the comment marts (the same reason as `person_claim.person_id`).
`status` is `pending`, `approved` or `rejected`.

### Built so far: **Is this you?** on a quote (#1064, second slice)

Every quote card that carries a served comment id shows a small **Is this you?** button
(`web_app/src/components/stance/IsThisYou.tsx`, under the quote in `SidesBlock`'s `SideColumn`). Today that is the data
center story's "Who spoke up" quotes (`PositionsBlock`, which passes `public_comment_id`). A quote with no id shows no
button.

- **Not signed in:** the button opens a short note: hiding a name or removing the quote needs no sign-in, through an
  email link ("Hide my name or remove this quote: email us") whose body carries the quote id and page; showing or
  correcting a full name needs sign-in, so only the speaker can change it; we don't look them up or contact them. Then
  the site's sign-in choices. Sign-in returns to the same page. The email goes to the contact address, never to the
  public `/contact/submit` route, which files GitHub issues and would publish the name (release review v1.0.0-rc.1).
- **Signed in:** a form with the five requests (show my full name or organization, correct who said it, hide my name,
  remove this quote, send feedback). Claim and correct ask "I spoke at this meeting" and the gist of what they said;
  hide and remove ask for nothing more and never send a name. The form checks the same rules as the API before it sends
  (`web_app/src/lib/speakerClaim.ts`) and then says a moderator will check it and nothing changes until then.
- The client sends the sign-in token to `/api/people/comments/…` (`AUTH_PATH_PREFIXES`), which the first slice's routes
  need.
- Tests: `IsThisYou.test.tsx`, `speakerClaim.test.ts`, `needsAuth.test.ts`.

**Decision (cloud worker 2, 2026-12-16):** the button shows on every quote with a comment id, not only Tuscaloosa's.
Every request is reviewed by hand during the pilot, so a wider door changes nothing on the site by itself.

**Passage-speaker names (#1281).** A hide or remove whose id is a `meeting_passage_speaker_id` or a
`meeting_speaker_intro_id` is stored with `comment_source` `passage_speaker`. That clears `speaker_display_name` and
`speaker_role` at once, while the request is pending or after it is approved. A rejected request does not. The quote
stays, with no name. This covers the topic story map (`GET /api/topics/{id}/states`), the data-center mention cards
(`GET /api/data-centers/meeting-mentions`), the meetings list for a place, and "What was said". A hide or remove on a
quoted comment (`public_comment` or `meeting_comment`) still waits for approval.

### Built so far: an approved hide or remove is served (#1064, fourth slice)

`GET /api/data-centers/positions`, which serves the quotes that carry **Is this you?**, looks up the approved `hide`
and `remove` requests on the quotes it is about to return (`speaker_claims.approved_hide_remove`) and applies them
(`speaker_claims.apply_speaker_claims`):

- **hide:** the quote stays and its name reads "A resident";
- **remove:** the quote is left out; the meeting, its recording and the counts stay;
- a comment with both approved: remove wins. Pending and rejected requests change nothing.

It runs at request time against the runtime `speaker_claim` table, not in a dbt mart, so a change shows on the next
page load after a moderator approves it, not after the nightly rebuild. A database without the table has no approved
request. If the lookup fails for any other reason, the quotes are served with no names at all, so a hidden name is never
shown because of an outage. Tests: `tests/test_speaker_claim_serving_1064.py`, `tests/test_api_data_center_positions.py`.

**Decision (cloud worker 3, 2026-12-16):** applied in the API at serve time rather than in the serving marts (the
issue's contract said marts). The table is app-owned and runtime-owned in the Neon sync, so dbt doesn't build from it,
and serving it live meets "within a day" with no rebuild.

### Built so far: the public Corrections and removals page (#1064, third slice)

`/corrections` (`web_app/src/pages/Corrections.tsx`, linked from every page's footer and listed in the sitemap) tells
anyone shown on the site how to ask: a quoted resident uses **Is this you?** under the quote; an official claims their
page with the email on their government's website; anything else goes to the contact email or Chat & Contact. It says
that hide and remove need no proof, that a person reviews every request and nothing changes until it is approved, that
we keep only what the person writes and they can delete it, and that we never contact them unasked. It names only steps
the site has today and gives no time for a change to show, because serving an approved hide or remove is not built yet.
Tests: `Corrections.test.tsx`.

### Built so far: the moderator API (#1064, fourth slice)

The review screen lives in agile-navigator (AGENTS.md, "Admin pages live in agile-navigator"); this repo keeps the
`speaker_claim` table and serves the two calls the screen needs, both admin only (`require_admin`: a signed-in user
with `is_admin` whose email is in `ADMIN_EMAILS`; 401 signed out, 403 otherwise):

- `GET /api/people/comments/claims?status=pending&limit=50` lists requests in one status (`pending`, `approved`,
  `rejected`), oldest first, with what the person typed (`gist`, `display_name`, `note`), `confirms_meeting`,
  `comment_source`, `created_at` and `reviewed_at`. `comment_source` is `public_comment`, `meeting_comment`, or
  `passage_speaker`. A self-introduction request is listed and reviewed with the others (#4299). The moderator needs
  what was typed to check it against the recording. The person's account (user id, email) is never returned.
- `POST /api/people/comments/claims/{speaker_claim_id}/review` with `{"decision": "approve" | "reject"}` sets `status`
  and stamps `reviewed_at`, and answers the updated request. A moderator may change an earlier decision; the same
  decision again changes nothing. An approved hide or remove shows on the next page load (serving above). Unknown id:
  404.

The Corrections page now says an approved hide or remove shows the next time the page loads. Tests:
`tests/test_api_speaker_claims_review_1064.py`, `Corrections.test.tsx`.

**Decision (cloud worker 3, 2026-12-16, round 8):** the moderator sees what the person typed but not who they are; a
moderator may reverse a decision (a wrong approval of a hide is undone by rejecting it).

**Not built yet:** the review screen itself, in agile-navigator, calling these two routes.

## What an official can do (#1062)

An official whose verified sign-in email matches the official address on their government's own page can claim their
profile. They can then correct the title, biography and photo, and send feedback. Edits are stored as pending and shown
once approved. The invitation email is drafted for the owner to send; nothing is sent automatically.

## Claiming a profile

Built in [#1062](https://github.com/getcommunityone/open-navigator/issues/1062). On an official's page
(`/person/<ocd-membership id>`) a signed-in visitor sees **Is this you?** and can claim the profile.

**How the check works without exposing the email.** An official's email lives only in the private warehouse (`gold`).
The public serving copy redacts it to `NULL`, but keeps `person_government.email_sha256`: the hex sha256 of
`lower(btrim(email))`, computed in `dbt_project/models/marts/person_government.sql` and carried by the
`publish_public_serving` projection. On a claim the API hashes the signed-in user's sign-in email (Google, Facebook
and GitHub give verified addresses) the same way and compares:

| Result | `status` | `verified_via` |
|---|---|---|
| Hashes match | `verified` | `official_email` |
| No match, or the official has no email on file | `pending` (manual review) | `null` |
| Reviewed and refused by the owner | `rejected` | unchanged |

Neither the email nor either hash is returned to the browser or written to logs.

**Endpoints** (all need a signed-in user; `api/routes/person_claims.py`):

| Method and path | Body or query | Returns |
|---|---|---|
| `POST /api/people/claim` | `{person_id}` (a body field, because the id contains slashes) | the claim: `person_claim_id`, `person_id`, `status`, `verified_via`; `404` for an unknown official |
| `GET /api/people/claim` | `?person_id=` | the current user's claim on that official, or `null` |
| `POST /api/people/claim/{person_claim_id}/edits` | `{field, new_value}` | the stored edit, `status: pending` |

`field` is one of `title`, `biography`, `photo_url` or `feedback`. Title, biography and photo need a `verified` claim;
feedback is accepted on a `pending` claim too. `photo_url` must be an `https://` URL, and `new_value` is at most 4,000
characters. Only the claim's own user can add edits; anyone else gets `404`.

**Storage.** Two app-owned tables, created by `Base.metadata.create_all` like `user` (not dbt, because dbt rebuilds
`person_government`): `person_claim` (one row per official and user, unique on `person_id, user_id`, FK `user_id` →
`user`) and `person_profile_edit` (one row per submission, FK `person_claim_id` → `person_claim`). `person_id` is kept
as text rather than a foreign key for the same reason.

**Nothing is published or emailed automatically.** Every edit is stored `pending` and shown on the site only after the
owner approves it. Approving edits and reviewing pending claims is an owner task; there is no screen for it yet.

## Claiming an organization's page (#4316)

An organization (nonprofit, place of worship, company) page, `/organizations/<master_org_id>`, has **Is this your
organization?**. A signed-in person can claim it, ask for a correction, or ask for it to be removed.

**How the check works.** The API reads the website we already hold for the organization (`mdm_organization.website`, or
the curated company table's `website_url`) and the domain of the signed-in user's sign-in email. The claim is `verified`
(`verified_via='website_domain'`) only when **all** of these hold:

- the sign-in email is verified (`user.is_verified`; Google, Facebook and GitHub sign-ins are);
- the email's domain equals the website's host (without `www.`) or is a subdomain of it (`mail.example.org` for
  `example.org`). A parent domain or a lookalike suffix does not match;
- neither domain is a shared one. A mailbox host (gmail.com, outlook.com, yahoo.com and similar) never verifies, and
  neither does an organization whose recorded website is itself on a shared host (a Facebook page, a Google Sites page).
  The list is `SHARED_DOMAINS` in `api/routes/organization_claims.py`.

Everything else is `pending` for review by hand (the review screen is [#1070](https://github.com/getcommunityone/open-navigator/issues/1070)).
A reviewed and refused claim is `rejected`. A claimant's name and email are never returned, shown or logged: the API
answers with ids and status only, and the public "From the organization" answer names nobody.

**Endpoints** (`api/routes/organization_claims.py`, registered before the organization page route so `claim` is not read
as an organization id):

| Method and path | Body or query | Returns |
|---|---|---|
| `POST /api/organizations/claim` | `{master_org_id}` | the claim: `organization_claim_id`, `master_org_id`, `status`, `verified_via`; `404` for an unknown organization |
| `GET /api/organizations/claim` | `?master_org_id=` | the current user's claim, or `null` |
| `POST /api/organizations/claim/{organization_claim_id}/edits` | `{field, new_value}` | the stored edit, `status: pending` |
| `GET /api/organizations/claim/from-organization` | `?master_org_id=` (public) | the newest approved `description`, `website_url` and `contact`, each `null` when none |

`field` is `description`, `website_url`, `contact`, `correction` or `removal`. The first three need a `verified` claim; a
correction or removal request is accepted on a `pending` claim too. `website_url` must be `https://`; `new_value` is at
most 4,000 characters. Only the claim's own user can add edits; anyone else gets `404`.

**Storage.** Two app-owned tables, created by `Base.metadata.create_all` (not dbt, because dbt rebuilds the organization
tables): `organization_claim` (PK `organization_claim_id`, FK `user_id` → `user`, `master_org_id` as text, unique on
`master_org_id, user_id`) and `organization_profile_edit` (PK `organization_profile_edit_id`, FK `organization_claim_id` →
`organization_claim`). Both are in `RUNTIME_OWNED` (never overwritten by a publish) and in
`RUNTIME_WRITTEN_SERVED_TABLES`, because the public from-organization read sits under the cached `/api/organizations`
prefix.

**What shows.** Nobody edits the record itself (IRS figures, meeting mentions). An approved description, website or
contact shows on the page as **From [organization]**, in its own block above the record, with the line that it is written
by the organization and is not an endorsement. The claim form repeats that a claimed page is not an endorsement and
carries the neutral line (`NEUTRAL_LINE`). Nothing is published or emailed automatically: every edit is stored `pending`.
Approving edits and reviewing pending claims is still an owner task, with no screen yet (#1070).

**Deploy note.** The Neon revoke list in migration 119 names the older runtime tables; the two new tables need the same
revoke in a later migration, which waits for the owner's publish.

## Search engines (#2224)

A person page (`/person/<id>`) is indexed by search engines only when the person is a public official on the record:
an elected or appointed role in `public.person_government`, the table the page itself reads. Every other person page,
and any page whose role can't be read at the time, is served with `noindex, follow`. Person pages are in no sitemap.
A private resident's page is never indexed. How the check works: [SEO and sitelinks](../operations/seo-sitelinks.md).

## Public commitments

- A **Corrections and removals** page, linked from every quote, says what we store about speakers and how to change it.
- Speaker names on story pages stay "First L." unless the person claims their comment and chooses otherwise.
- A removal request is honoured even when the person can't be fully verified, if the risk to them is plausible.

## Names inside served quotes (#3085)

A quote from a speaker who is not an official or staff is served only when every capitalised word in it is provably safe
(an allowlist rule, not a list of name patterns), checked in dbt in the `meeting_reading_side` model (macro
`meeting_reading_name_filter`). A word it cannot prove holds the whole quote back (nothing is served). Contact details are
removed from every served quote. Details: [Meeting reading tables](meeting-reading-tables.md).

## A resident's last name used alone (#5822)

A written summary often names a resident once in full and then by last name ("Jane Doe asked for a fence. Doe said ..."). The
name filter shortens the first to "Jane D." and, for a person the text shows to be a resident, the later ones to "D.". That is
the applicant after a zoning case number, or someone named with their home. Any other last name alone stays, because it is
often a member's recorded vote ("passed 3-2, Doe and Roe opposed") and our roll of officials can be incomplete. A list of case
numbers is never read as a name.
