---
pr: 5583
branch: feat/5569-record-top
title: "feat(web_app): a decision's and a meeting's page open with the picture, the result, Save, Share and Follow"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 93e23d89eca1361624c89c0b6cdbb0668fe1467a
verdict: approve-with-nits
---

# PR Review: a decision's and a meeting's page open with the picture, the result, Save, Share and Follow

## Summary

Both pages open with one shared top: picture, topic, headline, town, body and date, result and vote, Watch, then Save, Share and
Follow. What was on the pages before is still there, further down.

![A decision on a computer](assets/5583/decision-computer.png)

![A decision on a phone](assets/5583/decision-phone.png)

![A meeting on a computer](assets/5583/meeting-computer.png)

## Scope of Change

A shared top and its parts (`web_app/src/components/record/`), the decision, meeting, recording and Open Publica pages, one saved
list for decisions and meetings, `api/record_place.py` and new fields on three existing routes; tests and docs. No dbt model or
table changes.

## CI Status

The checks run on the commit that adds this file.

## Findings

A second reviewer, who did not write it, read the branch and used the pages in a browser. They made six fixes, which are in this
pull request: the town's state, a wrong town when the body names another government, one result on the whole page, Back after a
jump, captions given once, and unread recordings opening with their own title, day and town. I read the API changes again.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- **118 decisions have a checked moment today.** The rest show no spoken words at the top, and Watch opens the recording from its start.

### 🔵 Nit (Minor)

- No map of the place a decision is about, which one of the mockups has.
- The photographer and licence links in a town photo's credit are about 17 px high on a phone, as before.
- An official's headline can be cut to "(address removed)", which is the privacy rule at work.

## Neutrality, privacy and giving

- The town's id is served only after the check the meeting cards use, so a reader isn't told that the wrong government decided.
- A recording's title goes through the privacy filter, with a school board's stricter rules where they apply.
- The second reviewer read all 118 quotes and found no private full name or address.
- Follow says it turns on the weekly email before it is pressed. The neutral line is on the page.

## Verification

- 125 web tests, 151 API tests and the type check pass on the branch with today's `main`.
- Headless browser at 320, 390, 768 and 1440 px: no sideways scroll; every button on a phone is at least 44 px high.
- Signed-in checks used a stubbed account, not a real sign-in.
