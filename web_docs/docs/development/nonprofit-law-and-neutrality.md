---
title: Nonprofit law and neutrality
description: Why everything we publish is for information and research only, with no position on legislation, ballot measures, candidates, parties or religion, and the nonprofit laws behind the rule.
sidebar_label: Nonprofit law and neutrality
---

# Nonprofit law and neutrality

**Decision (owner, 17 December 2026, [#4310](https://github.com/getcommunityone/open-navigator/issues/4310)):**
CommunityOne is a 501(c)(3) nonprofit. Everything we publish is for information and research only, and we take no position
on legislation, ballot measures, candidates, parties or religion. The binding rules are in `AGENTS.md` under "Nonprofit and
neutral", and the review check is in `.claude/review-rubric.md`. This page gives the reasons.

This page is a working summary for people and agents who build the site. It is not legal advice, and following it does not
prove we meet every law. The last section lists what a lawyer should confirm.

## What the law says, and what we do

| Subject | The law | Our rule |
| --- | --- | --- |
| Candidates | A 501(c)(3) is "absolutely prohibited" from taking part in a campaign for or against a candidate, directly or indirectly. Voter education is allowed only when it shows no bias ([IRS](https://www.irs.gov/charities-non-profits/charitable-organizations/restriction-of-political-campaign-intervention-by-section-501c3-tax-exempt-organizations)). | Nothing for or against a candidate or party. Every candidate in a race is shown the same way. |
| Legislation | Some lobbying is allowed, but too much can cost the exemption. Urging the public to contact lawmakers about a bill, or calling for a bill to pass or fail, is lobbying. Educational material is not ([IRS](https://www.irs.gov/charities-non-profits/lobbying)). | **Stricter than the law:** we don't take a side at all. |
| Ballot measures | They count as legislation, and the voters count as the legislature ([26 CFR 56.4911-2(b)(1)(iii)](https://www.ecfr.gov/current/title-26/section-56.4911-2)). | Same as legislation. |
| Places of worship | Churches that meet the 501(c)(3) tests are exempt without applying, and don't have to file a yearly return ([IRS](https://www.irs.gov/charities-non-profits/churches-integrated-auxiliaries-and-conventions-or-associations-of-churches)). "Church" here covers every faith. | A missing IRS listing or return is never shown as a fault. |
| Asking for gifts | Many states require registration before asking their residents for money ([IRS](https://www.irs.gov/charities-non-profits/charitable-organizations/charitable-solicitation-state-requirements)). | Our own form and the $1 a year card show only in the states listed under [Where we may ask for gifts](#where-we-may-ask-for-gifts). Elsewhere the Donate link opens PayPal Giving Fund ([why](#does-paypal-handle-this-for-us)). A new way to give waits for the owner's yes and a written check. |
| Helping others raise money | California requires charitable fundraising platforms to register, and to raise money only for charities in good standing ([California Attorney General](https://oag.ca.gov/charities/pl)). | We link to a payment service and never hold another organization's money. Whether our give links make us a platform is an open question below. |
| Receipts | A donor needs a written acknowledgment for a gift of $250 or more ([IRS](https://www.irs.gov/charities-non-profits/charitable-organizations/charitable-contributions-written-acknowledgments)). | The organization that receives the gift, or its payment service, sends it. For gifts to CommunityOne, that is us. |

## Where we may ask for gifts

**Decision (owner, 17 December 2026, [#4339](https://github.com/getcommunityone/open-navigator/issues/4339)):** CommunityOne
asks for its own $1 a year only in Alabama, or in a state we are sure about. The list is `ASK_STATES` in
`web_app/src/utils/givingStates.ts`. Each source below was read on 17 December 2026.

| State | What the state says | What we must do |
| --- | --- | --- |
| Alabama | A charity located in Alabama, or asking in or from Alabama, files with the Attorney General "prior to any solicitation" unless it has an exemption ([Code of Alabama 13A-9-71](https://www.alabamaag.gov/wp-content/uploads/2026/05/File-Consumer-Alabama-Charitable-Code.pdf)). | **File the exemption form before the ask goes live.** See the steps below. |
| Idaho | "ICAPA does not require charitable organizations and those who solicit contributions on their behalf to register with the Attorney General." Only selling by unsolicited phone calls is covered by another law ([Attorney General, FAQ 2.7](https://www.ag.idaho.gov/content/uploads/2020/05/ICAPA-Frequently-Asked-Questions.pdf)). | Nothing to file. Added 18 December 2026 (#4610). |
| Iowa | "Charitable organizations that do not utilize the services of a professional fundraiser to raise funds are not required to register under this chapter of the Iowa Code" ([Attorney General](https://www.iowaattorneygeneral.gov/for-businesses/charities-nonprofits-fundraising-information)). | Nothing to file, as long as nobody is paid to raise money. Added 18 December 2026 (#4610). |
| Missouri | "Any organization recognized as exempt from taxation under §§ 501(c)(3), (c)(7) or (c)(8) of Internal Revenue Code is not required to register" ([Attorney General](https://ago.mo.gov/get-help/programs-services-from-a-z/charity/for-nonprofits/registration-faqs/)). | Nothing to file. |
| Nebraska | "Because charities are no longer required to register with our office, we do not have a current database of information" ([Secretary of State](https://sos.nebraska.gov/licensing/information-charitable-solicitors)). | Nothing to file. Added 18 December 2026 (#4610). |
| South Dakota | "South Dakota does not have licensing or registration requirements for non-profit or charitable organizations" ([Consumer Protection](https://consumer.sd.gov/fastfacts/charity.aspx)). | Nothing to file. |
| Texas | "Most charities or nonprofit organizations are not required to register with the State." The exceptions are some law enforcement, public safety and veterans groups ([Attorney General](https://www.texasattorneygeneral.gov/divisions/charitable-trusts/registration-and-filings)). | Nothing to file. |

Alabama's law covers asking **from** Alabama as well as in it. CommunityOne was formed there, so the Alabama filing comes
first for every state on the list.

**Not on the list yet.** Delaware and Wyoming have no charity registration either, but their pages say an out-of-state
corporation doing business there must register as a foreign corporation and file every year
([Delaware](https://revenue.delaware.gov/business-tax-forms/fundraisers-and-charitable-solicitations),
[Wyoming](https://sos.wyo.gov/faqs.aspx?root=BUS)). Whether a website ask counts as doing business is a question for a
lawyer. Arizona, Indiana, Montana, Vermont and Wisconsin may also be free, but we couldn't read their official pages
on 18 December 2026.

### Alabama: the steps

This is the only filing the four states need: Missouri, South Dakota and Texas need none. It is one form, signed once.

**Online, with no notary (the easier way).** The Attorney General's
[Exempt Charity Application](https://ago.igovsolution.net/online/Initialapplication/AGO_ExemptCharity.aspx) takes it online
(linked from the [charitable organizations page](https://www.alabamaag.gov/consumer-protection/charitable-organizations/),
read 18 December 2026). The page shows no fee.

1. Enter the addresses, phone, email, website, EIN, fiscal year-end, and the state and date of incorporation.
2. Tick the exemption for a charity that takes in no more than $25,000 in a fiscal year and pays nobody to raise money
   (box G on the paper form). In the space for why we qualify, say both of those things, if they are true.
3. Sign by typing your name and title, which affirms the answers are true, and submit.
4. Keep the confirmation, and add its date here. Questions: (334) 242-7335. The exemption is one-time: the approval says
   it needs no annual filings (see below).

**On paper, with a notary.** The same questions are on the
[paper form](https://www.alabamaag.gov/wp-content/uploads/2026/05/File-Consumer-AL-Charitable-Organization-Exemption.pdf),
which is signed in front of a notary and mailed to the Attorney General's Consumer Protection office, 501 Washington Avenue,
PO Box 300152, Montgomery, AL 36130-0152.

**If gifts pass $25,000 in a fiscal year**, register within 30 days. If anyone is paid to raise money, box G no longer
applies.

**Filed:** 18 December 2026, online, claiming the exemption for a charity that takes in no more than $25,000 a year and
pays nobody to raise money.

**Approved:** received 18 December 2026 (#4631). The Office of the Alabama Attorney General approved the exemption. Its
letter says this "is a onetime application, and does not require additional annual filings", and that we have no further
obligation to the Attorney General unless CommunityOne changes its structure in a way that ends the exemption. The owner
keeps the letter. The two limits above still apply: if gifts pass $25,000 in a fiscal year, or anyone is paid to raise
money, we register within 30 days.

### Does PayPal handle this for us?

Not on its own. Zeffy, our first choice, pays CommunityOne directly, so the ask is ours and the state rules above apply
to us.

Since 18 December 2026 (#4622) our PayPal link (`PAYPAL_DONATE_URL` in `DollarAsk.tsx`) opens CommunityOne's
[PayPal Giving Fund page](https://www.paypal.com/us/fundraiser/charity/5964215). There the donor gives to PayPal Giving Fund, a
charity of its own, which then grants the money to us
([its donor terms](https://www.paypal.com/us/webapps/mpp/givingfund/policies/donor-terms-of-service), read 18 December 2026).
Whether our own request to give that way still counts as our solicitation in a state is question 6 for a lawyer, so the
$1 a year card stays in the states listed above.

**Decision (owner, 29 December 2026, [#5572](https://github.com/getcommunityone/open-navigator/issues/5572)):** the plain
Donate link shows to every reader, in every state. It was in the header, the account menu and the footer; since #5628 (owner,
the same day) it is at the bottom of the About page and in the footer (on computers only since #6028). In the states listed above it
opens our own Zeffy form. Everywhere else, and when we don't know the reader's town, it opens the PayPal Giving Fund page. The
owner decided this knowing that question 6 is still open and that many states want a charity to register before it asks their
residents for money. If a lawyer answers that the link counts as our own request, take it off in the states where we haven't
registered: `useGiveHref` in `web_app/src/hooks/useGiveHref.ts` is the one place that decides.

### Adding a state

1. Find the state's own page that says whether a 501(c)(3) must register before asking for gifts. The state regulators'
   [survey map](https://www.nasconet.org/survey-map) is a good place to start.
2. If it must register, the owner files first.
3. Add a row to the table with the state's words and the link, and the state's code to `ASK_STATES`, in one pull request.

A state whose own page we haven't read stays off the list.

## No church or political giving

**Decision (owner, 17 December 2026):** the site offers no way to give to a religious or political organization. Changing
that takes a lawyer's written answer, recorded on this page, and then the owner's yes: we have to be 100% sure.

- **Religious:** the IRS classes it as a church (foundation code 10), its activity code starts with X, or its name says it
  is a place of worship.
- **Political:** a candidate, a party, a PAC, a ballot measure campaign, or any group that is not a 501(c)(3). A 501(c)(4)
  can lobby without the limits a 501(c)(3) has, and gifts to one are generally not tax-deductible.
- **Unknown:** when our record doesn't say which kind it is, there is no give link.

We can still list these organizations for information.

## What a places of worship page may show

**Decision (owner, 17 December 2026):** show how places of worship work on our topics, and point readers to their events
about a topic. Don't point readers to worship.

| Show | Leave out |
| --- | --- |
| A food pantry, shelter, clinic or other help open to the public | Anything that asks for money |
| What was said about the topic in a public meeting, with its source | A person's faith |
| An event about a topic: a job fair, a health screening, a town hall on housing | Worship services, religious classes, fundraisers |
| | An event for a candidate, party or ballot measure |
| | An event we can't classify |

## Why neutral words matter next to a contact button

Under [26 CFR 56.4911-2(b)(2)](https://www.ecfr.gov/current/title-26/section-56.4911-2), a message to the public is grass
roots lobbying when it does all three of these:

1. It refers to specific legislation.
2. It reflects a view on that legislation.
3. It encourages the reader to act. Giving a lawmaker's phone number is enough to count.

Our bill pages name the bill, and many show who to contact. So the second part is the one that keeps them informational: we
never show a view. A single slanted headline beside a contact button can change what the page is.

The same regulation protects "nonpartisan analysis, study, or research", which means an independent and objective account
with the facts laid out fully and fairly. It can't be aimed only at people on one side.

## Words to use

| Instead of | Write |
| --- | --- |
| "Tell your council to stop this rezoning" | "The council votes on this rezoning on March 3. Here is how to comment." |
| "A good bill for renters" | "The bill would cap yearly rent increases. Here is who spoke for and against it." |
| "Churches near you we recommend" | "Places of worship in Tuscaloosa, A to Z" |
| "This church hasn't filed with the IRS" | "Not required to file a yearly return" |
| "America hates Flock cameras" | "In 70 of the 90 meetings we've read, residents who spoke opposed the cameras." |
| "America mostly wants limits on short-term rentals" | "What residents said about short-term rentals, from the meetings we've read" |
| "Communities are saying no." | "Where residents spoke against a data center" |
| "Projects are being stopped." | "Where a data center was tabled, denied or paused" |
| "The prevailing view" (with no vote that went that way) | "One view" |
| "Gun control" (one side's name for the topic) | "Firearms", with both sides named: "favored gun limits", "favored gun rights" (#4567) |
| "Opposing views", "heated debates" | "Views raised", "differing views raised" (#4567) |
| "Minutes that differ from the video" | "Minutes compared with our video summary": the check compares the minutes with our AI summary, not with the recording (#4567) |
| "Most disputed" for a 5–0 vote | "Disputed" only for a split vote in the past two years, or, with no vote on record, at least two differing views raised (`contested_where`, `api/routes/lenses.py`, shared with `api/routes/decision_browse.py`, #4567, #4618) |

**No strong or loaded words in our own voice (owner, 2026-12-17, #4493).** "Hates", "loves", "slams", "fights",
"furious", "backlash", "saying no" and "being stopped" take a side, even when the count behind them is real. So does a
verdict for a whole place ("America wants…"): the meetings we have read are chosen by worth, not at random, so they
can't speak for a town or a country. Use neutral verbs (spoke for, spoke against, asked for, voted, approved, denied,
tabled, discussed), say how many meetings or speakers the claim rests on, and keep the measure and its limits behind the
ⓘ. The headline gates are in `web_app/src/utils/storyCaption.ts` (#4419). Four AI reviewers scored our neutrality 3 of
10 on these words in release v1.0.0-rc.1; this rule is why.

People quoted from a meeting keep their own words, strong opinions included. The rule covers our words, and which quotes
we choose: show both sides where both spoke.

## The line on the page

> For information and research only. CommunityOne is a nonprofit and takes no position on legislation, ballot measures,
> candidates, parties or religion.

The owner added ballot measures and parties on 2026-12-18 (#4570), after the release review of v1.0.0-rc.1 noted the
line left out two things the rules cover.

New and changed pages about legislation, ballot measures, candidates, places of worship or giving to others show it where a
reader will see it. The line doesn't excuse slanted words on the same page. The Flock groups screen says its list covers
groups against the cameras only, that we have no list of groups in favor on record, and shows this line (#4313).

## To confirm with a lawyer

Agents don't answer these. Until each one is answered, the cautious choice stands, except where the owner has decided
otherwise (question 6).

1. Do give links to other organizations make CommunityOne a charitable fundraising platform in California or in another
   state, or does that fall only on Every.org?
2. Is the Alabama exemption (box G) the right filing for CommunityOne, and is it enough for the states under
   [Where we may ask for gifts](#where-we-may-ask-for-gifts)?
3. Should CommunityOne make the 501(h) election, which measures lobbying by spending?
4. May we ever offer a give link to a place of worship, and under what conditions?
5. Does listing local groups on one side of an issue need more than the "not an endorsement" wording?
6. Does asking readers to give through PayPal Giving Fund count as CommunityOne's own solicitation in a state? The Donate link
   has opened that page in every state outside the list since 29 December 2026, by the owner's decision (#5572), so this one
   comes first.

See also [Donations](./donations.md) and [Privacy and data ethics](./privacy-and-data-ethics.md).
