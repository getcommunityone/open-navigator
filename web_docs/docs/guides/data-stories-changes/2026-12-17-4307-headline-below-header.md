---
title: A topic button no longer hides the headline under the header
description: Clicking a topic in the header, or closing a story back to home, now stops with the whole story headline below the header.
---

# A topic button no longer hides the headline under the header

Issue [#4307](https://github.com/getcommunityone/open-navigator/issues/4307).

On the home page, clicking a topic in the header scrolls to the story headline and map. It stopped 32px too far down, so the sticky header covered the first line of the headline. Closing a story, which goes to `/#data-stories`, landed in the same place.

The 32px skipped empty space above the headline, which has since shrunk from 28px to 10px (12px on phones). The section now stops at the header's bottom edge (`scroll-margin-top: var(--site-header-h)`), at every width. If the space above the headline changes again, the scroll needs no matching change.

`web_app/e2e/home-topic-landing.check.mjs` measures both landings at three desktop widths, and the link on a phone.

Removed with the home map (#5385, 2026-12-25): `home-topic-landing.check.mjs` checked a map home no longer has.
