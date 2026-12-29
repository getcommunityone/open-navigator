---
pr: 5577
branch: feat/5567-what-people-say
title: "feat(web_app): a page for what people are talking about, with both sides in their own words"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: 757e6d8c75ee568924add116f4ca78a8dbed4200
verdict: approve-with-nits
---

# PR Review: feat(web_app): a page for what people are talking about, with both sides in their own words

## Summary

A new page at `/what-people-say`: one topic, one state, how much we have read, which side speakers took, and quotes from both
sides next to each other. It uses the counts the site already serves, and links each quote to its second in the recording.

![The page on a computer](assets/5577/computer.png)

![The page on a phone](assets/5577/phone.png)

## Scope of Change

The page and its parts, its route, links and sitemap entry; two new API routes (a topic's quotes, and the meetings behind a
subject or company) and one new field on the question readings; neutral names for seven subjects; "wrong side" in Report a
mistake; tests and docs. No dbt model or table changes.

## CI Status

The checks run on the commit that adds this file.

## Findings

A second reviewer, who did not write it, read the branch and used the page in a browser. They made four fixes, which are in this
pull request: neutral subject names, reporting a wrong side, keeping the reader's place when a state is chosen, and making the
chart and the top line agree or say why not.

### 🔴 Blocking (Critical)

None.

### 🟡 Should fix (Important)

- **Only data centers have their subjects sorted.** The other seven topics say so on the page.
- **There is no Officials / Staff / Public filter.** The page shows public speakers only, which is the careful choice: an
  official's quote can hold a resident's shortened name, and no served column marks that.

### 🔵 Nit (Minor)

- On short-term rentals, "Approve the permit" is red and "Deny the permit" is green, because the topic's question is about
  restricting them. The Maps page has the same colours. The key names each one.
- On a phone the page is one long column. One of the mockups splits it into four tabs.
- Captions can mishear. The page says to check the recording.

## Neutrality, privacy and giving

- The words say what speakers did ("At 745 of 882 meetings, public speakers who took a side all took the same one"), and that it
  isn't a poll. Both sides get the same space. When we hold one side only, the other column says that.
- The neutral line is on the page.
- No speaker is named. The second reviewer read all 320 quotes the page can load and found no name, address or student.
- Quotes pass the shared privacy filter and the content safety rules that Home's quotes already use.

## Verification

- 156 web tests, 112 API tests and the type check pass.
- Headless browser at 1440 and 390 px, all states and Georgia: no sideways scroll, no page errors.
- Data centers, all states: 2,297 speakers and 149 local governments here and in the data center story.
- Playing a recording was not checked: YouTube doesn't play in the test browser.
