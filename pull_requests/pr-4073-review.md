---
pr: 4073
branch: feat/4059-ask-the-city
title: "feat(short-term-rentals): visitors can ask a city for a number it hasn't published, and send us the reply"
author: jcbowyer
reviewed_at: 2026-12-16
reviewer: general-purpose subagent (read-only) and coordinator
verdict: approve-with-nits
---

# PR Review: visitors can ask a city, and send us the reply

## Summary
Adds an "Ask <city>" button to the short-term rentals story and its rules map. The reader's own email or phone sends the
question; we send nothing. The reader can then paste the reply, which waits for a check and is never shown as sent.

## Scans (secrets, fabricated data, personal data, destructive data changes)
- **Secrets:** clean.
- **Fabricated data:** clean. The contact is the city's published address, with its source link.
- **Personal data:** replies are free text, so email addresses and phone numbers are removed before saving, errors log only
  their type, and migration 125 keeps the read-only role out of both tables. A name in a reply is not removed; the form
  asks readers to leave names out, and replies are never served.
- **Destructive or bulky changes:** none. Two new tables.

## Findings
### 🔴 Blocking (Critical)
None.

### 🟡 Should fix (all fixed in the branch)
1. Nothing limited how many replies could pile up: at most 5 can wait for one place.
2. Some phone and email forms got past the removal, including an address inside the link: fixed, with tests.
3. A name shared by a city and a township (Duluth, MN) gave no button: the city is now chosen.
4. Closing the form lost the text and let the same reply be sent twice: it now stays mounted.

### 🔵 Nits (left)
- `ask_city` counts opening the email or phone app or copying the question. We can't see whether it was sent, and the docs
  say so. `city_reply_sent` is counted only after the API has stored the reply.
- The button is hidden wherever `place_law_area` isn't published with its cap columns, because we can't tell what we know.

## Checked on real data (2026-12-16)
- Tuscaloosa: the question names both caps and goes to str@tuscaloosa.com, at 1400 px and 390 px. No console errors.
- Duluth, MN: the email draft, copy, reply form and analytics events worked at 1400 px, before the review fixes. After them,
  the button still shows and the API gives the right question and contact.
- Found on the way, and also on `main`: a story freezes when its window goes from phone to desktop width (#4084).

## Verdict
Approve with nits.
