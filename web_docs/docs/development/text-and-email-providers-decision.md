---
title: Text and email providers
description: We launch on Azure email, move email to Resend in early 2027, and add text alerts through Twilio. Why, when, what it costs, and what the owner does.
---

# Text and email providers

Issues: [#3766](https://github.com/getcommunityone/open-navigator/issues/3766) (move email off Azure, story CIV-6.8) and
[#3783](https://github.com/getcommunityone/open-navigator/issues/3783) (text alerts, story CIV-6.9). Decided by the owner
on 2026-12-15.

## Decision

1. **Launch on Azure email.** It works today, and nothing changes before January 1, 2027.
2. **Move email to Resend in February 2027.**
3. **Add text alerts through Twilio in March 2027,** for readers who ask for them.

Nothing has been signed up for or paid.

## Why

- **Azure's email ends.** Microsoft retires Azure Communication Services email and texts on September 30, 2028
  ([Microsoft's guide](https://learn.microsoft.com/en-us/azure/communication-services/acs-retirement-and-breaking-changes-guide)).
  Moving in 2027 leaves time to fix problems.
- **Resend** gives registered nonprofits 50% off and works with the email code we have. SendGrid costs more, and Twilio's
  nonprofit discount doesn't cover it. Amazon SES costs a little less but takes more setup. Microsoft's High Volume
  Email sends only inside an organization.
- **Twilio** has a program for 501(c)(3) nonprofits and handles STOP replies itself.
- **Texts suit alerts, and email suits the weekly paper.** A text is seen quickly, but costs far more than an email.

## What it costs

Checked 2026-12-15. "To confirm" means the figure came from another website, or the vendor's page didn't open.

| Item | Cost in dollars | Source |
| --- | --- | --- |
| Resend, up to 3,000 emails a month (100 a day) | free | [Resend pricing](https://resend.com/pricing) |
| Resend, up to 50,000 emails a month | 20 a month, or 10 with the nonprofit discount | [Resend pricing](https://resend.com/pricing) |
| One short text | about 0.013, carrier fees included | To confirm |
| Twilio's nonprofit offer | about 25% off Twilio's share of each text, and 100 in credit once | To confirm |
| Registering with the phone carriers | roughly 20 to 60 once, then about 3 a month as a charity | To confirm |
| Phone number | 1 to 2 a month | To confirm |

Example: 1,000 readers getting one text a week is about 4,300 texts a month, or roughly 56 dollars before the discount.

## Email: the move to Resend

`core_lib.email` sends over standard SMTP, so the move should need settings only:

| Setting | Azure (now) | Resend |
| --- | --- | --- |
| `SMTP_HOST` | `smtp.azurecomm.net` | `smtp.resend.com` |
| `SMTP_PORT` | `587` | `587` |
| `SMTP_USER` | the long Azure name | `resend` |
| `SMTP_PASSWORD` | the app's client secret | a Resend API key |
| `EMAIL_FROM` | `support@communityone.com` | an address on `updates.communityone.com` |
| `EMAIL_REPLY_TO` | not set | `support@communityone.com` |

Host, port and user name are from [Resend's SMTP page](https://resend.com/docs/send-with-smtp).

A unit test proves it: `test_resend_needs_settings_only` in `packages/core-lib/tests/test_email.py` builds the
sender from these settings alone and checks it connects to `smtp.resend.com:587`, starts TLS, signs in as `resend`, sends
from the subdomain and keeps the `Reply-To` and one-click unsubscribe headers. No code change is needed. What it can't
show is a real sign-in: that waits for the owner's Resend key in February.

- **Send from a subdomain.** [Resend recommends one](https://resend.com/docs/dashboard/domains/introduction). It also
  keeps the new DNS records apart from the ones Google Workspace uses.
- **Unsubscribe stays the same.** Resend accepts our `List-Unsubscribe` headers over SMTP.
- **Stay on a paid plan for the weekly paper.** The free plan stops at 100 emails a day.
- **Keep Azure as the way back** until Resend has sent four weekly emails without a problem. Going back means restoring
  the old settings. The owner then decides when to remove the Azure service.

## Texts: the rules

- **Off until asked for.** A signed-in reader turns texts on, sees what they will get and how to stop, and confirms the
  number with a code. [Twilio requires consent](https://www.twilio.com/en-us/legal/messaging-policy) before the first
  alert, and proof of when and how it was given.
- **Only confirmed items.** A text uses the same rule as the email alerts: a listed agenda item or official notice on a
  topic the reader follows, in a place they follow. It links to the record.
- **At most one a day,** between 9 am and 8 pm in the place's time zone. This limit is our choice.
- **STOP ends everything at once.** Twilio blocks the number by default, and we delete it from our database.
- **No fundraising by text.** Twilio asks for stronger, written consent for promotional messages.
- **The number is private.** It is used only for texts the reader asked for, never sold or shared beyond delivery, and
  never written to a log or analytics. No resident is named in a text.
- **A monthly limit set by the owner** stops the job when it is reached.

The tables, routes and settings are in [#3783](https://github.com/getcommunityone/open-navigator/issues/3783). The
email alerts they build on are in [Weekly email and alerts](weekly-email-and-alerts-design.md).

## When

| When | What | Who |
| --- | --- | --- |
| January 1 | Launch on Azure email | — |
| January 4 to 15 | Apply for both nonprofit discounts | Owner |
| January 18 to 29 | Register CommunityOne and its texts with the phone carriers, through Twilio | Owner, with the wording drafted by an agent |
| February 1 to 12 | Verify the sending address, test in Gmail and Outlook, and switch email to Resend | Owner adds DNS and keys; agent does the rest |
| March 1 to 12 | Test text alerts on the owner's phone. They were built early, on December 15 and 16, 2026 (#3783) | Owner sends the test |
| After the test | Turn texts on for readers | Owner decides |

The carriers have to approve us before texts can go out. The wording to submit, and the pages that must be live first, are
in [Text alerts carrier registration](text-alerts-carrier-registration.md).

## What the owner does

1. Apply for Resend's discount at [resend.com/nonprofits](https://resend.com/nonprofits).
2. Open [Twilio's Impact Access Program](https://www.twilio.org/en-us/support-and-resources/impact-access-program) and
   click **Unlock your benefits today**. Twilio says it answers in 2 to 5 business days.
3. Have ready the tax ID (EIN), the 501(c)(3) letter and the address used in our email footer.
4. Choose the monthly limit for texts.
5. Put the keys in the key vault. They never go in an issue, a chat or the repository.

Agents never send a real email or text, sign up for a service, or accept its terms.
