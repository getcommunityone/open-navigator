---
title: Voice fingerprints and biometric law
description: Why a voiceprint is biometric data, the owner's rule that only public officials may be voiceprinted, the state and federal laws that apply, and a per-state table that must be confirmed before any state is fingerprinted.
---

# Voice fingerprints and biometric law

Issue: [#3559](https://github.com/getcommunityone/open-navigator/issues/3559). Per-state confirmation:
[#3560](https://github.com/getcommunityone/open-navigator/issues/3560) (Jira
[SCRUM-2345](https://communityone.atlassian.net/browse/SCRUM-2345)). The binding rule is in `AGENTS.md` under
"Privacy and data ethics". This page gives the law behind it. See also
[Privacy and data ethics](privacy-and-data-ethics.md).

:::warning Not legal advice

This page is research from 2026-12-14, for the owner and counsel to check. It is not legal advice. Confirm a state's law
with counsel before making any voiceprint there. "Not confirmed" means the point was not checked against a primary
source.

:::

## What a voiceprint is

A voiceprint (voice fingerprint) is a measurement of someone's voice that is used to tell who is speaking. In our
pipeline that means a speaker embedding, or a speaker registry that matches a voice to a named person (#1251).

Storing meeting audio is not a voiceprint. Illinois's law lists "voiceprint" as a biometric identifier, and a recording
on its own is not one. Three cautions:

- Washington's My Health My Data Act lists "voice recordings, from which an identifier template can be extracted" as
  biometric data. Whether simply holding meeting audio brings that Act in is not confirmed.
- What makes data a voiceprint is that it identifies a person. A speaker embedding built to recognise who is talking is
  covered by every law below.
- Keep the audio store apart from any speaker-ID work, so the archive never becomes a voiceprint store by accident.

Speaker labels made from text cues ("Councilmember Smith, you have the floor") are not voiceprints (#3396).

## The owner's rule (2026-12-14)

- **Public officials only.** We make voiceprints only of public officials, elected and appointed.
- **Never anyone else.** Never residents, public speakers, staff who are not officials, or minors.
- **State by state.** No voiceprint is made in a state until that state's law is confirmed and recorded in the table
  below ([#3560](https://github.com/getcommunityone/open-navigator/issues/3560), Jira
  [SCRUM-2345](https://communityone.atlassian.net/browse/SCRUM-2345)).
- **Audio is fine.** Storing meeting audio is not a voiceprint and is allowed.

## What being a public official changes

Nothing, as far as the research found. Illinois BIPA, Texas CUBI, Washington RCW 19.375, Washington's My Health My
Data Act and the Colorado Privacy Act have no exemption for public officials or public meetings. The only hooks in the
text are Colorado's First Amendment clause and the "employment context" exclusions in several laws' definition of
"consumer" (CO, WA MHMDA, OR, MN, MD, NJ). None of them has been tested for a third party that voiceprints officials.
Plan as if they don't apply.

A meeting being public doesn't help either:

- Texas says a public image or recording is not consent unless the person posted it themselves. A city's meeting video
  was posted by the city, not by the official.
- Washington MHMDA, Maryland, Vermont, and Connecticut (from July 1, 2026) leave biometric data collected without the
  person's knowledge or consent out of their "publicly available information" exemption.
- A voiceprint is new data we derive. It was never itself made public.

## The laws that matter

### Illinois: Biometric Information Privacy Act (BIPA), 740 ILCS 14

The highest risk.

- **Covers voiceprints: yes.** Sec. 10: "'Biometric identifier' means a retina or iris scan, fingerprint, voiceprint,
  or scan of hand or face geometry." Audio recordings are not among the exclusions.
- **Who it covers:** any "private entity", meaning any individual, partnership, corporation, LLC, association or other
  group, however organized. Only State and local government agencies and the courts are left out. There is no
  nonprofit exemption and no size threshold.
- **Exemptions (Sec. 25):** court admissibility, X-Ray Retention Act and HIPAA matters, financial institutions under
  Gramm-Leach-Bliley, the Private Detective Act, and contractors or agents of a government while working for it. There
  is no exemption for publicly available information, journalism, public officials or nonprofits. We don't work for the
  governments we record, so the contractor exemption doesn't fit.
- **Before collecting (Sec. 15(b)):** tell the person in writing that the data is collected, state in writing the
  purpose and how long it is kept, and get a written release. A written release includes informed written consent or
  an electronic signature.
- **Retention (Sec. 15(a)):** a public written policy. Destroy the data when its purpose is met or within 3 years of
  the person's last interaction, whichever comes first.
- **Never sell (Sec. 15(c)):** no selling, leasing, trading or otherwise profiting from it.
- **Private right of action (Sec. 20):** $1,000 (or actual damages) per negligent violation and $5,000 per intentional
  or reckless violation, plus fees and an injunction. Since Public Act 103-0769 (2024), collecting the same identifier
  from the same person by the same method is a single violation with at most one recovery. The Seventh Circuit held
  that amendment retroactive in *Clay v. Union Pacific R.R.*, No. 25-2185 (Apr. 1, 2026).
- **Reach:** whether BIPA reaches a nonprofit outside Illinois that voiceprints Illinois officials depends on where the
  processing happens. Not confirmed.
- Text: [Sec. 10](https://codes.findlaw.com/il/chapter-740-civil-liabilities/il-st-sect-740-14-10/),
  [Sec. 15](https://codes.findlaw.com/il/chapter-740-civil-liabilities/il-st-sect-740-14-15/),
  [Sec. 20](https://codes.findlaw.com/il/chapter-740-civil-liabilities/il-st-sect-740-14-20/),
  [Sec. 25](https://codes.findlaw.com/il/chapter-740-civil-liabilities/il-st-sect-740-14-25/) (FindLaw copies, current
  to Jan. 1, 2025); [Clay v. Union Pacific (Sidley summary)](https://datamatters.sidley.com/2026/04/08/seventh-circuit-limits-potential-damages-under-bipa-holds-2024-amendment-applies-retroactively/).

### Texas: Capture or Use of Biometric Identifier Act (CUBI), Bus. & Com. Code 503.001

- **Covers voiceprints: yes.** "Biometric identifier" includes a "voiceprint".
- **Who it covers:** any person who captures one "for a commercial purpose". The statute doesn't define "commercial
  purpose", and there is no nonprofit exemption. Whether our civic use is commercial is not confirmed.
- **Public media is not consent ((b-1), effective Jan. 1, 2026):** a person has not been informed or consented based
  solely on media on the Internet or another public source, unless the person made it public themselves.
- **AI exemption ((e)(2)) doesn't help:** it excludes AI training and storage unless the system is used to uniquely
  identify a specific person. Speaker ID does exactly that.
- **No public-records, journalism or official exemption.**
- **Before capture:** inform the person and get their consent. The consent need not be written.
- **Retention:** destroy within a reasonable time, and no later than one year after the purpose ends.
- **Enforcement:** no private right of action. The Attorney General may recover up to $25,000 per violation.
- Texas's comprehensive law (TDPSA, ch. 541) exempts "a nonprofit organization" (541.002(b)(4)). CUBI is a separate
  law and has no such exemption.
- Text: [ch. 503](https://tcss.legis.texas.gov/resources/BC/htm/BC.503.htm),
  [HB 149 (2025)](https://capitol.texas.gov/tlodocs/89R/billtext/html/HB00149F.htm),
  [541.002](https://texas.public.law/statutes/tex._bus._and_com._code_section_541.002).

### Washington: biometric identifiers, RCW 19.375

- **Covers voiceprints: partly.** The definition lists "voiceprint" but excludes a "video or audio recording or data
  generated therefrom". A voiceprint made from meeting audio may fall in that exclusion. Not tested in court.
- **Who it covers:** any person, including organizations, but not government agencies. No nonprofit exemption.
- **Narrow trigger:** it only restricts enrolling an identifier for a "commercial purpose", meaning sale or disclosure
  to a third party for marketing goods or services unrelated to the first transaction. Security and law enforcement
  are excluded. Non-marketing civic use is very unlikely to be covered.
- **Enforcement:** the Attorney General only, under the Consumer Protection Act. No private right of action.
- Text: [RCW 19.375.010](https://app.leg.wa.gov/RCW/default.aspx?cite=19.375.010),
  [RCW 19.375.030](https://app.leg.wa.gov/RCW/default.aspx?cite=19.375.030).

### Washington: My Health My Data Act (MHMDA), RCW 19.373

The bigger Washington risk.

- **Covers voice: yes.** "Biometric data" includes "voice recordings, from which an identifier template can be
  extracted".
- **Who it covers:** a "regulated entity", meaning any legal entity. Only government agencies, tribal nations and their
  contractors are left out. A "small business" is not exempt. There is no nonprofit, journalism or public-official
  exemption in the definitions or in the exemption section (19.373.100).
- **Public information:** the "publicly available information" exemption does not include biometric data collected
  about a consumer without consent.
- **Who is protected:** a "consumer", which excludes "an individual acting in an employment context". Whether an
  official acting in office falls outside "consumer" when a third party collects the data is not confirmed.
- **Before collecting:** consent for a specified purpose, separate consent to share, and a consumer health data privacy
  policy linked from the homepage.
- **Private right of action: yes.** A violation is a per se unfair or deceptive act under the Consumer Protection Act
  (RCW 19.86), enforced by the Attorney General and by private suits.
- Text: [RCW 19.373.010](https://app.leg.wa.gov/RCW/default.aspx?cite=19.373.010),
  [19.373.090](https://app.leg.wa.gov/RCW/default.aspx?cite=19.373.090),
  [19.373.100](https://app.leg.wa.gov/RCW/default.aspx?cite=19.373.100),
  [Attorney General guide](https://www.atg.wa.gov/protecting-washingtonians-personal-health-data-and-privacy).

### Colorado: HB24-1130, Colorado Privacy Act (C.R.S. 6-1-1303, 6-1-1304, 6-1-1314)

Applies to us today, whatever our size.

- **Covers voiceprints: yes.** 6-1-1303(2.5) "biometric identifier" lists a voiceprint. (2.4) "biometric data" excludes
  an audio or voice recording unless the biometric data is used for identification. (24)(b) makes biometric data that
  may be processed to uniquely identify someone sensitive data.
- **Who it covers:** any controller that processes any amount of biometric identifiers or biometric data, for that data
  (6-1-1304(1)(b) from July 1 to Oct. 1, 2025; (1)(a)(II) since Oct. 1, 2025). There is no nonprofit exemption in
  6-1-1304(2).
- **Exemptions that might help, all untested:** (3)(d) leaves out third-party information believed to be protected
  speech; (3)(g), since Oct. 1, 2025, bars obligations that adversely affect First Amendment speech or press rights;
  "consumer" (6-1-1303(6)) excludes anyone acting in a commercial or employment context. (2)(o) covers the government's
  own data, not ours. "Publicly available information" (17)(b) is only government records or what the consumer made
  public.
- **Before collecting (6-1-1314):** notice of collection, purpose and retention ((4)(a)); consent ((4)(e)).
- **Retention:** a written policy. Delete at the earliest of: purpose satisfied, 24 months after the person last
  interacted with us, or 45 days (plus 45 more) after an annual review finds the data unneeded ((2)(a)(III)).
- **Never sell:** no selling, leasing or trading ((4)(b)(I)).
- **Enforcement:** no private right of action (6-1-1311(1)(b)). The Attorney General and district attorneys enforce
  it. The penalty amount is not confirmed.
- Text: [6-1-1303](https://codes.findlaw.com/co/title-6-consumer-and-commercial-affairs/co-rev-st-sect-6-1-1303/),
  [6-1-1304](https://codes.findlaw.com/co/title-6-consumer-and-commercial-affairs/co-rev-st-sect-6-1-1304/),
  [6-1-1311](https://colorado.public.law/statutes/crs_6-1-1311),
  [6-1-1314](https://codes.findlaw.com/co/title-6-consumer-and-commercial-affairs/co-rev-st-sect-6-1-1314/),
  [HB24-1130](https://leg.colorado.gov/bills/hb24-1130).

### Comprehensive state privacy laws

Most states' comprehensive privacy laws treat biometric data used to identify someone as sensitive data that needs
opt-in consent. What matters for us is whether they cover nonprofits.

- **Cover nonprofits (confirmed from the text):**
  - **Maryland** (MODPA, Com. Law 14-4701 and after): the only nonprofit exemption is for nonprofits that help law
    enforcement on insurance fraud or first responders in catastrophes. Threshold 35,000 consumers, or 10,000 plus more
    than 20% of revenue from sales. Biometric data is data "that can be used to uniquely authenticate a consumer's
    identity" and lists "a voice print"; audio is excluded unless the data is generated to identify a specific
    consumer. Sensitive data may be collected only where strictly necessary for a product or service the consumer asked
    for, and may never be sold. Consent doesn't cure this, so above the threshold voiceprinting is effectively barred.
    "Consumer" has both the broad commercial-or-employment exclusion and the narrow "role" exclusion.
  - **Oregon** (OCPA, ORS 646A.570 and after): nonprofits covered since July 1, 2025. Threshold 100,000, or 25,000
    plus 25% of revenue from selling. Exempts the noncommercial activity of publishers and reporters of publications in
    general circulation, FCC licensees and wire services ((2)(s)). Whether we qualify is not confirmed.
  - **Montana** (SB 297, Ch. 567, 2025): thresholds cut to 25,000, or 15,000 plus more than 25% of revenue from sales.
    The only nonprofit exemption left is for insurance-fraud nonprofits. The effective date is not confirmed.
  - **Delaware** (DPDPA, 6 Del. C. ch. 12D): only insurance-crime nonprofits are exempt. Threshold 35,000, or 10,000
    plus more than 20% of revenue; from Jan. 1, 2027, 10,000, or 5,000 plus 20%. Consent for sensitive data. From 2027,
    "publicly available" excludes biometric data collected without consent. Private right of action not confirmed.
  - **New Jersey** (NJDPA, P.L.2023, c.266): no nonprofit exemption at all. Threshold 100,000, or 25,000 plus sale
    revenue. Consent before processing sensitive data. No private right of action.
  - **Minnesota** (MCDPA, Minn. Stat. 325M): only insurance-fraud nonprofits are exempt. Threshold 100,000, or 25,000
    plus more than 25%. No biometric carve-out from "publicly available".
  - **Vermont** (Act 145 of 2026, S.71; signed June 16, 2026, effective Jan. 1, 2028): only insurance-fraud and
    enrollment-verification nonprofits are exempt. Threshold 35,000 consumers, or sensitive data of 3,000 or more:
    voiceprints of 3,000 Vermont officials alone would bring us in. Covers "voice prints or vocal biomarkers". Has a
    noncommercial-press exemption. No private right of action.
- **Exempt nonprofits (confirmed from the text):** Virginia (59.1-576(B)), Nebraska (87-1103(2)(d)), Iowa (715D.2),
  Texas TDPSA (541.002(b)(4)), and Connecticut, whose nonprofit exemption survived Public Act 25-113 (effective July 1,
  2026).
- **Not confirmed:** California (CCPA is reported to cover only for-profit businesses), Indiana (FindLaw's text of IC
  24-15-1-1(b)(4) exempts "any nonprofit organization"; whether a narrower definition applies is not confirmed), Rhode
  Island, Utah, Tennessee, New Hampshire, Kentucky, Florida, Louisiana, Oklahoma and Alabama.
- **Thresholds count everyone, not only officials.** Website visitors and every other state resident whose data we
  process count toward a law's threshold.

### Key cases

- **ACLU v. Clearview AI** (Cir. Ct. Cook County, IL, No. 2020-CH-04353), Aug. 27, 2021: the court denied Clearview's
  motion to dismiss, rejected its First Amendment defense under intermediate scrutiny, and held that BIPA "furthers an
  important governmental interest". The faceprints came from images available online. This was a ruling at the
  pleading stage, and it rejected the First Amendment defense generally; it did not rest on the photos being public.
  The court signed a consent order on May 11, 2022: a nationwide ban on giving most private entities access, a
  five-year ban on any Illinois entity (police included), and an opt-out for Illinois residents.
  [ACLU case page](https://www.aclu.org/cases/aclu-v-clearview-ai),
  [EFF](https://www.eff.org/deeplinks/2021/08/victory-lawsuit-proceeds-against-clearviews-face-surveillance).
  Lesson: "it's public" and "it's speech" did not end a BIPA claim early.
- **In re Otter.AI Privacy Litigation** (N.D. Cal., Judge Eumi K. Lee, order of Aug. 13, 2026): BIPA voiceprint claims
  against a meeting notetaker that tagged speakers survived dismissal. It is the case closest to speaker ID on meeting
  audio. [ID Tech Wire summary](https://idtechwire.com/otter-ai-must-face-voiceprint-claims-under-illinois-biometric-law/).
- Other voiceprint cases (Wilcosky v. Amazon, Delgado v. Meta, Carpenter v. McDonald's) appear in the research but were
  not checked in this pass. Not confirmed.

### Federal law

There is no general federal biometric or voiceprint law. The following was not checked in this pass, so it is not
confirmed:

- **FTC Act Section 5** and the FTC's policy statement on biometric information (May 18, 2023) list "voice". The FTC
  Act reaches "corporations" organized for profit ([15 U.S.C. 44](https://www.law.cornell.edu/uscode/text/15/44)), so a
  genuine nonprofit is generally outside it.
- **COPPA** (2025 amendments add biometric identifiers) and **FERPA** don't apply to recording a public meeting, but
  they back the existing rule: never voiceprint a minor.
- **Wiretap and eavesdropping laws** protect conversations with a reasonable expectation of privacy. A government's
  recording of an open meeting is outside them. They say nothing about building voiceprints.

## Per-state table

"Researched 2026-12-14, needs confirmation" means the research checked the statute text, but no person has confirmed
it yet. Every row stays blocked until [#3560](https://github.com/getcommunityone/open-navigator/issues/3560) records a
confirmed verdict: allowed, allowed with consent, or not allowed.

| State | Law that could apply | Covers voiceprints? | Applies to a nonprofit like us? | What it requires | Status |
|---|---|---|---|---|---|
| AL | Personal Data Protection Act (HB 351, 2026) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| AK | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| AZ | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| AR | None found (breach law only, not confirmed) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| CA | CCPA/CPRA (Civ. Code 1798.100 and after) | Not confirmed | Not confirmed (reported for-profit only) | Not confirmed | not confirmed - see #3560 |
| CO | Colorado Privacy Act with HB24-1130 (6-1-1314) | Yes | Yes, any amount of biometric data, no nonprofit exemption | Notice, consent, public written policy, delete by 24 months after last interaction or sooner, no sale | researched 2026-12-14, needs confirmation |
| CT | Connecticut Data Privacy Act (as amended by PA 25-113) | Not confirmed | No, nonprofits exempt | None for us while exempt | researched 2026-12-14, needs confirmation |
| DE | Delaware Personal Data Privacy Act (6 Del. C. ch. 12D) | Not confirmed (biometric data is sensitive data) | Yes, above 35,000 consumers (10,000 from Jan. 1, 2027) | Consent for sensitive data | researched 2026-12-14, needs confirmation |
| DC | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| FL | Florida Digital Bill of Rights | Not confirmed | Not confirmed (reported $1B for-profit only) | Not confirmed | not confirmed - see #3560 |
| GA | None found (SB 111 reports conflict) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| HI | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| ID | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| IL | BIPA (740 ILCS 14) | Yes | Yes, no nonprofit exemption, no threshold | Written notice, purpose and term in writing, written or electronic release, public retention policy (3 years at most), no sale; private right of action | researched 2026-12-14, needs confirmation |
| IN | Consumer Data Protection Act (IC 24-15) | Not confirmed | Not confirmed (text shows "any nonprofit organization" exempt) | Not confirmed | not confirmed - see #3560 |
| IA | Iowa Code ch. 715D | Not confirmed | No, nonprofits exempt (715D.2) | None for us while exempt | researched 2026-12-14, needs confirmation |
| KS | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| KY | Consumer Data Protection Act (KRS 367.3611 and after) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| LA | Louisiana Data Privacy Act (SB 386, 2026) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| ME | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| MD | Online Data Privacy Act (Com. Law 14-4701 and after) | Yes, "a voice print" | Yes, above 35,000 consumers (or 10,000 plus over 20% of revenue from sales) | Sensitive data only if strictly necessary for a service the person asked for; consent doesn't cure it; never sold. Effectively barred above the threshold | researched 2026-12-14, needs confirmation |
| MA | None found (bills pending, not confirmed) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| MI | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| MN | Consumer Data Privacy Act (Minn. Stat. 325M) | Yes | Yes, above 100,000 consumers (or 25,000 plus over 25%) | Consent for sensitive data | researched 2026-12-14, needs confirmation |
| MS | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| MO | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| MT | Consumer Data Privacy Act as amended by SB 297 (2025) | Not confirmed | Yes, above 25,000 consumers (or 15,000 plus over 25%); only insurance-fraud nonprofits exempt | Not confirmed (consent for sensitive data reported) | researched 2026-12-14, needs confirmation |
| NE | Data Privacy Act (Neb. Rev. Stat. 87-1101 and after) | Not confirmed | No, nonprofits exempt (87-1103(2)(d)) | None for us while exempt | researched 2026-12-14, needs confirmation |
| NV | Consumer health data law (SB 370, 2023) may cover biometrics | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| NH | RSA ch. 507-H | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| NJ | New Jersey Data Privacy Act (P.L.2023, c.266) | Yes | Yes, above 100,000 consumers (or 25,000 plus sale revenue); no nonprofit exemption | Consent before processing sensitive data | researched 2026-12-14, needs confirmation |
| NM | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| NY | None found statewide (NYC 22-1201 covers commercial establishments; S2539 not law) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| NC | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| ND | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| OH | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| OK | Enrolled SB 546 (2026) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| OR | Oregon Consumer Privacy Act (ORS 646A.570 and after) | Yes | Yes since July 1, 2025, above 100,000 consumers (or 25,000 plus 25%); press exemption may apply, not confirmed | Consent for sensitive data | researched 2026-12-14, needs confirmation |
| PA | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| RI | Data Transparency and Privacy Protection Act (R.I. Gen. Laws 6-48.1) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| SC | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| SD | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| TN | Information Protection Act; SB 1735 (2026) and ELVIS Act (2024) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| TX | CUBI (Bus. & Com. Code 503.001); TDPSA (ch. 541) | Yes (CUBI) | CUBI: yes if "commercial purpose", which is undefined; TDPSA: no, nonprofits exempt | Notice and consent before capture; public video is not consent unless the official posted it; destroy within one year after purpose ends; no sale; AG penalty up to $25,000 per violation | researched 2026-12-14, needs confirmation |
| UT | Consumer Privacy Act (Utah Code 13-61) | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| VT | Data Privacy and Online Surveillance Act (Act 145 of 2026), effective Jan. 1, 2028 | Yes, "voice prints or vocal biomarkers" | Yes from 2028, above 35,000 consumers or sensitive data of 3,000 | Consent for sensitive data | researched 2026-12-14, needs confirmation |
| VA | Consumer Data Protection Act (Va. Code 59.1-575 and after) | Not confirmed | No, nonprofits exempt (59.1-576(B)) | None for us while exempt | researched 2026-12-14, needs confirmation |
| WA | RCW 19.375; My Health My Data Act (RCW 19.373) | 19.375: excludes audio and data from it; MHMDA: yes | 19.375: only for marketing sale or disclosure; MHMDA: yes, no nonprofit exemption | MHMDA: consent for a specified purpose, separate consent to share, health data privacy policy linked from the homepage; private right of action | researched 2026-12-14, needs confirmation |
| WV | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| WI | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |
| WY | None found | Not confirmed | Not confirmed | Not confirmed | not confirmed - see #3560 |

"None found" rows rest on the 2026 privacy-law trackers. Nobody searched each state's 2026 session, so they are not
confirmed.

## Before we fingerprint a state

1. **Confirm the law.** A person, ideally counsel, confirms the state's row and records a verdict in the table and in
   [#3560](https://github.com/getcommunityone/open-navigator/issues/3560).
2. **Officials only.** The speaker registry holds only public officials, elected and appointed. It never holds
   residents, public speakers, staff who are not officials, or minors. A voice that doesn't match a known official
   stays unnamed, and no template is kept for it. Matching a voice against the registry means measuring that voice
   first, even if the measurement is thrown away. Whether that brief measurement of a resident's voice counts as
   collecting a voiceprint is not confirmed: ask counsel before any speaker-ID run touches meetings with public comment.
3. **Notice and consent where required.** Illinois needs written notice and a written or electronic release from each
   official. Texas, Colorado, Washington (MHMDA), and the comprehensive laws that cover us need notice and consent. Keep
   each official's consent record.
4. **A published retention and destruction policy.** Illinois: when the purpose ends or 3 years after last interaction.
   Colorado: 24 months after last interaction or sooner. Texas: one year after the purpose ends. Washington MHMDA: a
   health data privacy policy linked from the homepage.
5. **Never sell or share.** No sale, lease or trade of voiceprints, and no disclosure without consent.
6. **Keep audio and voiceprints apart.** The audio archive and any speaker-ID store live separately, with their own
   access rules.
7. **Honour removal.** An official who withdraws consent or asks for removal has their template deleted.

Not legal advice. Confirm with counsel before fingerprinting any state.
