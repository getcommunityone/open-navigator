---
title: Meeting chat model
description: Which model answers the meeting chat, how to change it, and what it costs (#848).
---

# Meeting chat model (#848)

The meeting chat (`POST /api/chat/meetings`, #630) makes one model call per question: it finds up to five analysed
meetings, or one meeting's transcript passages, and asks the model to answer from them.

## Which model

Claude Haiku 5.5 (`claude-haiku-5-5`) by default, through the official `anthropic` SDK
(`packages/llm/src/llm/claude/text_client.py`). Before #848 the call went to Gemini Flash-Lite.

| Setting | Values | Default |
|---|---|---|
| `CHAT_PROVIDER` | `anthropic` or `gemini` | `anthropic` |
| `CHAT_MODEL` | a model id of the chosen provider | `claude-haiku-5-5`, or the Flash-Lite default for `gemini` |
| `ANTHROPIC_API_KEY` | the Anthropic key; read by the SDK, never logged | none |
| `ant auth login` profile | used when `ANTHROPIC_API_KEY` is unset: the SDK signs in with the profile in `~/.config/anthropic` (or `$ANTHROPIC_CONFIG_DIR`). Usage is billed to that Claude Console organization, not to a claude.ai subscription (#2221) | none |

Set them in `.env` and restart the API. To go back to Gemini, set `CHAT_PROVIDER=gemini`; that path is unchanged and
needs a Gemini key with credit.

## How the call is made

- One system prompt and one user message. No tools, no conversation history.
- Thinking is left at the model's default and kept shallow with `output_config.effort = "low"`. No `temperature` is
  sent: current Claude models reject non-default sampling settings.
- `max_tokens` is 2,048. Output tokens include the model's thinking tokens, because that is how they are billed.
- If the model declines (`stop_reason` is `refusal`) the chat returns its usual 502 "answer service is temporarily
  unavailable". A refusal is never shown as an answer.

## Questions about how much we hold

The chat reads at most five meetings, so it can't count. "How many videos are on this site?" used to be answered from those
five ([#4283](https://github.com/getcommunityone/open-navigator/issues/4283)). These questions are now answered from our own
totals, with no model call and no cost (`api/chat_site_counts.py`, `mode: "site_count"`):

| Asked about | Counted from |
|---|---|
| Videos, recordings, transcripts, meetings | `recorded_meeting_year`, the same total every "share of meetings" uses: dated meetings with a transcript, each counted once |
| Towns, cities, governments | Governments with an id in `recorded_meeting_year`, so "at least" |
| Summaries | `event_meeting.meeting_summary` (ours) and `meeting_openpublica.summary` (Open Publica's), side by side |
| Decisions | `event_decision` |

- The answer names its scope: the place in the question, else the page's place filter, else the whole country.
- A question with a topic in it ("how many meetings discussed fluoride") still goes to the model. Its instructions say it
  sees only a few meetings and can't give a total.
- If a total can't be read, the chat says so. It never shows a zero or a guess. Totals are kept for an hour.

## Cost

`usage.estimated_usd` in the response is the token counts multiplied by the price in
`packages/llm/src/llm/usage/prices.yaml`: 0.10 USD per million input tokens and 0.50 USD per million output tokens,
read from Anthropic's pricing page on November 24, 2026. Those are the rates for prompts up to 100,000 tokens; the chat
caps its prompt far below that (`CHAT_PASSAGE_CHAR_CAP`). A model with no price in that file gives `null`, not a guess,
and then adds nothing to the daily total.

`CHAT_DAILY_SPEND_CAP_USD` (default 1.00) still stops the chat for the day once the estimates add up to it.

## Sign-in and limits per person

The chat requires sign-in ([#1049](https://github.com/getcommunityone/open-navigator/issues/1049)). It is a paid model
call, so the API answers a request without a valid sign-in token with 401 ("Sign in to use the meeting chat."), and it
never reaches the model. The chat page shows **Continue with Google / Facebook / GitHub** to a visitor who isn't
signed in, and sign-in returns them to the same chat URL, place filter included.

Each signed-in user is throttled as one person across all their devices. The counters are kept in the API process's
memory, so they reset when it restarts.

| Variable | Limit per signed-in user | Default |
|---|---|---|
| `CHAT_RATE_PER_HOUR` | per hour | 60 |
| `CHAT_USER_PER_DAY` | per UTC day | 200 |
| `CHAT_BURST_PER_5MIN` | per 5 minutes | 20 |
| `CHAT_MIN_INTERVAL_SECONDS` | between messages | 2 |

`CHAT_DAILY_SPEND_CAP_USD` still applies to the whole site. Telemetry doesn't record the user id.

## When it fails

The API log line `chat model call failed (<error type>): …` names the cause:

| Error type | Meaning | Fix |
|---|---|---|
| `AuthenticationError`, or a message about a missing key | `ANTHROPIC_API_KEY` is absent or wrong, or the `ant` sign-in expired | set the key in `.env`, or run `ant auth login` (check with `ant auth status`); restart |
| `RateLimitError` | the account's rate limit | wait, or raise the limit |
| `NotFoundError` | `CHAT_MODEL` is not a model the key can use | correct the id |
| `ClaudeRefusalError` | the model declined the question | nothing to fix |

### Telling "not set up" from "the model failed" (#916)

After a deploy on November 24, 2026 the live chat failed for every question that found meetings, and the page said only
"Something went wrong". Three things now make the cause visible:

- **`GET /api/chat/status`** returns `{ "provider", "model", "configured" }`. `configured` is false when the provider's
  key variable is not set. It holds no secret.
- **Before any model call**, a missing key answers **503** with "Chat is not set up on this site yet." and logs one error
  line naming the provider and the missing variable (`ANTHROPIC_API_KEY (or ant auth login)` or `GEMINI_API_KEY`), never a value. A question
  that finds no meetings still answers normally, because it needs no model.
- **A model call that fails** still answers 502, and the log line gives the provider, model, exception type and status code.

The page shows the server's own reason for a failed request (`web_app/src/utils/chatError.ts`), with separate wording
for a request that timed out after a minute and for no connection, and points to "Contact us" at the top of the panel.

## How the chat finds meetings (#922)

A question is rarely typed as a keyword. "What did councils say about data centers?" used to find nothing, because the
whole sentence was matched as one string. The search now runs in up to three steps and stops at the first that finds
meetings:

| Step | `match` in the response | What must be in the meeting |
|---|---|---|
| 1 | `exact` | the question as typed (in the body name, place, summary, or as all its words in one decision) |
| 2 | `all_terms` | every content word, all in the meeting's own text or all in one of its decisions |
| 3 | `any_term` | at least one content word; meetings matching more of them come first |

Content words are what is left after dropping question words ("what", "did", "about") and the civic words that appear in
nearly every record ("council", "meeting", "city", "board"). A phrase in double quotes is kept whole. At most eight are
used. A question with none left ("what happened?") runs step 1 only. With one content word, step 3 is skipped, since it
would repeat step 2.

Within a wider step, meetings are ordered by text-search rank against the meeting's own text, then newest first. Each term
goes to the database as its own parameter; nothing from the question is put into the SQL text. When step 3 was needed, the prompt tells the model
the match was loose and which words were searched, so it says so rather than stretching a weak meeting into an answer.

The wider steps use one combined text query (terms joined with AND, then OR), in the same shape as the typed search, so
Postgres can plan the decision lookup as a join and use its index (#926). The first version counted terms with a subquery
per meeting per term and took about a minute on the live site, longer than the page waits. On a local Postgres 16 with
15,000 meetings and 80,000 decisions the same question went from 59 seconds to about 3. The meeting's own text still has
no stored search column, so each wider step builds one per meeting when it runs; a stored `tsvector` column with a GIN
index is the next step if a few seconds is still too slow.

## Chat and Contact (#860 / #952)

"Chat & Contact" opens `/chat`. It lives in the **profile menu** (signed-in) and the **site footer**, not the
primary header nav (#952). The top of the chat panel says the chat answers from meeting records and offers a
"Contact us" email link for reaching a person. The link's address is `CONTACT_EMAIL` in
`web_app/src/utils/contact.ts`. `/support` opens `/chat` and keeps its query (#4211). The old Support page's Get involved cards (idea, volunteer, donate) are on About.

## Closing the chat (#879)

The panel's top strip has a close button, and Escape closes it too unless a message is being typed. Closing goes back
to the page the visitor came from, or to the home page when the chat was the first page opened
(`closeChatTarget` in `web_app/src/utils/contact.ts`).
