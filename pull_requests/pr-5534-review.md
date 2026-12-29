---
pr: 5534
branch: feat/5532-home-first-screen
title: "feat(home): Home follows the prototype: picture card, quotes by topic, tiles, and a feed with two tabs"
author: jcbowyer
reviewed_at: 2026-12-29
reviewer: claude
head_sha: b5beed00513d14fdf3311606d3fe68c8bebbea1e
verdict: approve-with-nits
---

# PR Review: Home follows the prototype (#5532)

## Summary

Home is rebuilt on the ChatGPT prototype: a picture card, quotes grouped by topic, three tiles and a feed with two tabs. A
signed-in reader with a town lands on their feed. An independent review read the first version. Its one blocking finding is
fixed, with a test. **#5533 has to merge first**: this branch is built on it.

## What the independent review found, and what changed

| Found | Now |
|---|---|
| Blocking: a press on a card's picture above the words did nothing. The headline's hit area was measured from the box of words | Measured from the whole picture. Checked in a browser at three points on the picture, at 390 and 1440 px |
| When the reader's town couldn't be read, or we hold no record of it, Home showed National and didn't say why | A line over the list says so (`nationalInstead`) |
| With a place in the address, the My town tab opened the town picker while the town was still being looked up | It opens the reader's list |
| Home counted a followed school district as a second town; the menu and Reels don't | All three go by the menu's count |
| A meeting we hold no page for lost its Share button | It is back, and shares the government's own page |

## 🔴 Blocking

None.

## 🟡 Should fix

None.

## 🟢 Nits

- From 768 to 1359 px the header has two rows, and Tab goes from the logo to the tabs in the second row before the search box
  in the first. On a phone the bottom bar comes right after the logo. Every control is reached and has a visible ring.
- Signed in on a new device, a reader sees the picture card for a moment, until their account's town has been read.
- A signed-in reader with a town has no nonprofit strip under the header (#5516). They have an **Our mission** link beside
  the feed, and the footer's line. Below 1024 px their Saved link is in the account menu and in the My Town card, as on every other page.
- At 320 px, signed in, the search box has room for its type list and no words. Other pages were already like that.
- The site's own Follow button reads "Following" and is labelled "Unfollow", which axe reports. It isn't changed here.

## Checks run

- Related vitest files and the seven guard tests: 506 passed, 0 failed; after the fixes, the files they touch: 162 passed, 0
  failed. Scoped `tsc` and eslint: no errors.
- Local browser, 320, 390, 768, 1200 and 1440 px, as three readers: no sideways scroll, one search box, one main heading, no
  page errors. Keyboard order through the cards. axe at 390 and 1440 px: nothing new.
- A town we hold no record of, and a failed lookup: the line over the list shows, with the right words for each.

## Rules

- **Neutrality:** a topic's card always holds one speaker for and one against, with the same plain chip.
- **Privacy:** speakers are never named, and the row says a picture isn't of the speaker. Nothing new is stored or sent.
- **No fabricated data:** the one count (Reels) is the API's own, from one request for both places that show it.
- **Charts:** the Maps tile is an outline of the states in one colour. It shows no figure, so it has no legend.
- **Docs:** the navigation guide, the header decision page and the site map are updated.
- **Content safety:** the feeds and their filters are unchanged. A problem in "Latest meetings" that was there before is #5535.
