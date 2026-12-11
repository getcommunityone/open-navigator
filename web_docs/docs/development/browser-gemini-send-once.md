---
title: Browser Gemini sends each prompt once
description: How the browser Gemini runner submits a prompt without aborting its own reply, and when it retries the send.
---

# Browser Gemini sends each prompt once

Issue [#625](https://github.com/getcommunityone/open-navigator/issues/625), under the recent-meeting drip story
[#624](https://github.com/getcommunityone/open-navigator/issues/624). Code:
`packages/llm/src/llm/gemini/browser_policy_analysis.py` (`python -m llm.gemini.browser_policy_analysis`).

## The problem it fixes

The runner used to click Send twice, a second apart. Once a prompt is sent, gemini.google.com turns the Send
button into **Stop** (the same element, so `button.send-button` still matches it). The second click, or the
fallback Enter, landed on Stop, and the chat showed **You stopped this response**. The runner then waited the full
timeout for a reply that would never come. Operators running the subscription drip over CDP on WSL saw this most.

## The rule now

`_submit_prompt_once` sends the typed prompt like this:

1. **One send.** `_click_send_if_present` clicks the first visible Send control, or presses Enter when there is no
   Send button.
2. **Never Stop, never Enter while generating.** Before clicking or pressing Enter it checks for a visible Stop or
   Generating control in the chat panel (`STOP_CONTROL_SELECTORS`). It also reads the matched button's
   `aria-label`: a label with "stop" in it is not clicked. In either case it logs
   `Gemini generation running; not clicking send again` (or `Send control is showing Stop`) and sends nothing.
3. **Retry only if nothing started.** It waits up to `SEND_START_TIMEOUT_S` (8 seconds) for generation to start:
   a generating control is visible (`GENERATING_SELECTORS`) or a new model reply appears. Only if neither happens
   does it try the send once more, under the same Stop check.

The Stop check leaves out the `thinking` class matcher on purpose. A collapsed thinking block from part 1 stays in
the chat, and it must not stop part 2 from being sent in the same conversation.

## For operators

Nothing to change in how you run it. If a run stalls, look in the log for the lines above:
`not clicking send again` means the runner saw a reply streaming and left it alone;
`generation did not start after send` means the first send was swallowed and it tried once more.

Tests: `packages/llm/tests/test_browser_gemini_send_once_625.py` drives a fake Gemini page that aborts the reply
if Stop is clicked or Enter is pressed while it is generating.
