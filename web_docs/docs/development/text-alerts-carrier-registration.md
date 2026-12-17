---
title: Text alerts carrier registration
description: The wording the owner submits to Twilio so the phone carriers approve CommunityOne's text alerts, and what must be live first.
---

# Text alerts carrier registration

Issues: [#4290](https://github.com/getcommunityone/open-navigator/issues/4290) (the public page and this wording) and
[#3783](https://github.com/getcommunityone/open-navigator/issues/3783) (the alerts). Provider and dates:
[Text and email providers](text-and-email-providers-decision.md).

US phone carriers approve each sender before it can text people from an ordinary 10-digit number (called A2P 10DLC). The
owner submits the registration in Twilio. An agent never submits it or accepts Twilio's terms.

## Before submitting

Each of these must open in a private browser window, without signing in:

- [communityone.com/text-alerts](https://www.communityone.com/text-alerts), with the four sign-up steps and the consent
  wording.
- [Privacy Policy](https://www.communityone.com/docs/legal/privacy-policy), with "Mobile Numbers and Text Message
  Consent" (section 6.5).
- [Terms of Service](https://www.communityone.com/docs/legal/terms-of-service), with "Text Alerts" (section 2.1).

They go live with the next site and docs deploy after #4290 merges.

## The organization (the "brand")

Twilio's [nonprofit guide](https://www.twilio.com/docs/messaging/compliance/a2p-10dlc/onboarding-for-government-and-non-profit-agencies)
asks for business type **Non-profit corporation**, industry **Not for profit** and company type **US Non Profit**. Use the
legal name, tax ID (EIN) and address exactly as they appear on the IRS letter. Website: `https://www.communityone.com`.

## The texts (the "campaign")

Paste these as written. Field limits are from Twilio's
[campaign fields page](https://www.twilio.com/docs/messaging/compliance/a2p-10dlc/collect-business-info), read 2026-12-17.

**Use case:** Charity / 501(c)(3), if Twilio confirms it fits. See "Ask Twilio first".

**Description**

> CommunityOne, a 501(c)(3) nonprofit, sends CommunityOne Navigator text alerts to people who sign up for them on
> communityone.com. Each alert is an informational notice, taken from public records, that a public meeting or hearing is
> coming up on a topic the person follows, in a place they follow. A person gets at most one alert a day. We also text a
> one-time code to confirm the person's number. The texts contain no fundraising, marketing or advocacy, and never ask
> anyone to support or oppose a candidate, party or measure.

**How people sign up (message flow)**

> People opt in on our website only. They sign in at https://www.communityone.com, open Settings, then Following, and turn
> on "Text alerts", which is off by default. They type their US mobile number and read this wording directly above the
> button: "By choosing "Agree and text me a code", you agree to get automated texts from CommunityOne Navigator at this
> number: a code to confirm it, then alerts about public meetings and hearings on the topics and places you follow, up to
> one alert a day. Agreeing is not a condition of using the site. Message and data rates may apply. Reply STOP to stop,
> HELP for help. US numbers only. See our Terms of Service and Privacy Policy." They choose "Agree and text me a code" and
> enter the 6-digit code. No alert is sent until the number is confirmed. Because this step is behind sign-in, every screen
> is shown publicly at https://www.communityone.com/text-alerts. Terms:
> https://www.communityone.com/docs/legal/terms-of-service. Privacy:
> https://www.communityone.com/docs/legal/privacy-policy.

**Sample messages** (square brackets mark the parts that change)

1. `CommunityOne Navigator, [topic]: [meeting or hearing], [town], [state], [date and time]. https://[official notice or agenda] Reply STOP to end`
2. `CommunityOne Navigator, [topic]: [meeting or hearing], [town], [state], [date]. https://[official notice or agenda] +[number] more. Reply STOP to end`
3. `CommunityOne Navigator: your code is [code]. It expires in 10 minutes. Reply STOP to stop texts, HELP for help.`

**Other fields**

| Field | Answer |
| --- | --- |
| Privacy policy URL | `https://www.communityone.com/docs/legal/privacy-policy` |
| Terms URL | `https://www.communityone.com/docs/legal/terms-of-service` |
| Messages contain links | Yes. They go to the government's own agenda or notice, so the website differs by place. We use no link shortener. |
| Messages contain phone numbers | No |
| Opt-in keywords | None. Nobody can sign up by text. |
| STOP reply | Twilio's default. We also delete the number from our database. |
| HELP reply | `CommunityOne Navigator: texts when something you follow is coming up. Reply STOP to stop texts. Manage texts at https://www.communityone.com` |

## Ask Twilio first

Two things Twilio's pages don't settle. Ask its support team before paying for the registration:

1. **Does the Charity use case fit?** Twilio describes it as messages "aimed at providing help and raising money for those
   in need". Ours are public notices and raise no money. If it doesn't fit, ask which standard use case does.
2. **Do notices about public meetings count as political?** Twilio's Political use case isn't open to 501(c)(3) groups. Our
   alerts name meetings and hearings, never a side.

Suggested question:

> We're a 501(c)(3) nonprofit. People sign up on our website to get a text when a public meeting or hearing is coming up on
> a topic they follow. The texts are informational, with no fundraising and no advocacy. Should we register under Charity /
> 501(c)(3), or a standard use case?

## Keep it true

- **The wording follows the code.** The consent wording is `CONSENT_TEXT` in
  `web_app/src/components/settings/TextAlertsPanel.tsx`. The samples follow `compose_text`
  (`packages/core-lib/src/core_lib/notify/text_alerts.py`) and `code_text` (`packages/core-lib/src/core_lib/sms/confirm.py`).
  Change one, and change this page and the registration in Twilio.
- **Today's alerts are agenda items and official hearing notices.** If texts ever carry ballot measures or bills, update
  the description with Twilio before the first one goes out. Don't describe them vaguely to get past review.
- **If the registration is refused,** edit it and resubmit. Don't delete it and start again.

## Decisions (2026-12-17, #4290)

- **The public page draws the real Settings view, switched off,** instead of holding screenshots. It can't go out of date,
  and nothing on it can take a number.
- **The page stays out of the sitemap until texts are on,** so readers aren't sent to a feature they can't use yet. Anyone
  with the link can open it. When texts are turned on, set `sitemap` to true for `/text-alerts` in
  `web_app/src/data/seo/routes.json`, and remove the line on the page that says
  sign-up isn't open yet.
