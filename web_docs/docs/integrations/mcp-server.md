---
sidebar_position: 1
title: Add CommunityOne Navigator to your AI assistant
description: Connect Claude, ChatGPT, Codex, Cursor or VS Code to the CommunityOne Navigator MCP server, so your assistant can look up local government meetings, decisions, agendas and minutes.
---

# Add CommunityOne Navigator to your AI assistant

The CommunityOne Navigator [MCP](https://modelcontextprotocol.io) server lets an AI assistant look up what local
governments are doing. You can ask it what your city council decided, what's on the next agenda, or what was said
about a topic at a meeting. It reads only public records, through the same public API as this site, and holds no
personal data.

:::info Not public yet
The hosted address (`https://www.communityone.com/mcp`) isn't live yet. Until it is, run the server on your own
computer (below). The site shows an "Add to your AI assistant" button only once the hosted address works.
:::

## What it can do

The server has 21 read-only tools, and its meeting tools match the Open Publica MCP server's names and arguments:

- **Find a place:** by name, by ZIP code, or by location.
- **List meetings:** a place's meetings, newest first, by body, topic or date.
- **Read a meeting:** its body, decisions, money items, documents, and transcript (with a link to jump to the moment).
- **Search:** meeting transcripts, agendas and minutes, by keyword.
- **Read documents:** a range of pages of an agenda or minutes PDF.
- **Get help:** places near you for shelter, food, health care and more, with 211 and 988 (`find_help`); and what
  your local government is doing about a topic, with the next meeting and who decides (`local_issue`).
- **Use a public service:** the official page for 311, boat registration, permits, trash, business licenses, short-term rentals,
  property tax or the local code where you live, with steps and fees where we have read them (`get_service`).
- **Get directions:** a Google Maps directions link to a meeting place, shelter, clinic or site, from a name and address
  or from coordinates (`get_directions`). It uses Google's public Maps URL format: free, no key, and it opens in the
  browser or the phone's Maps app. No starting point is sent, so the person's location never reaches us. Help results
  and upcoming meetings also carry a `directions_url` when they have an address. A domestic violence shelter never
  does, because its address stays private.
- **Contact an official:** a standard call, text or email script about a topic (`contact_script`). It names the next
  meeting with its directions link, and addresses the official's office phone or email from our official contacts.
  A call script ends with follow-up links to the same office: a pre-written text (`sms:`) and email (`mailto:`). The
  person's name and view stay as placeholders, and nothing is sent: the tool only returns text and links.
- **Scripts for different roles:** templates keyed by who is speaking to whom (`list_script_roles`, `get_script`). A
  resident contacting an official gets the call, text and email scripts. A family member starting a conversation with
  a loved one about mental health or substance use gets SAMHSA's five steps and its "what to say" lines, quoted and
  credited, with the SAMHSA National Helpline, 988, FindTreatment.gov and, given a place, treatment options near it
  with directions. Nothing about the loved one is asked for or kept. Someone who wants support for themselves gets
  how to reach Crisis Text Line (text HOME to 741741) and what to expect. Every template's words:
  [Script templates](../development/script-templates.md).

The full tool list and how ids work: [MCP server](../development/mcp-server.md).

## Run it on your computer

```bash
uv pip install -e packages/mcp-server
```

Then add it to your app. Most apps (Claude Desktop, Cursor, VS Code, JetBrains) read an MCP settings file:

```json
{ "mcpServers": { "open-navigator": { "command": "python", "args": ["-m", "navigator_mcp.server"] } } }
```

Claude Code:

```bash
claude mcp add open-navigator -- python -m navigator_mcp.server
```

## Once the hosted address is live

Each app takes the address:

| App | How |
|---|---|
| Claude (web, desktop or phone) | Settings → Connectors → Add custom connector, then paste the address |
| ChatGPT | Settings → Connectors (developer mode) → Create, then paste the address |
| Claude Code | `claude mcp add --transport http open-navigator https://www.communityone.com/mcp` |
| Codex | `codex mcp add open-navigator --url https://www.communityone.com/mcp` |
| Cursor, VS Code and others | `{ "mcpServers": { "open-navigator": { "type": "http", "url": "https://www.communityone.com/mcp" } } }` |

The hosted server allows 60 requests a minute per IP address.

## Turning on the site's button (maintainers)

The "Add to your AI assistant" button (#2307) appears at the end of "What you can do" on every story, and on the
Developers page, only when the web app is built with `VITE_MCP_URL` set to the hosted https address. Without it the
button is hidden, so readers are never sent to an address that doesn't answer. Going live takes three steps, each
the owner's call:

1. Deploy the server behind `https://www.communityone.com/mcp` (see [MCP server](../development/mcp-server.md), "Run it").
2. Build the web app with `VITE_MCP_URL=https://www.communityone.com/mcp`.
3. Publish `packages/mcp-server/server.json` to the MCP Registry, after verifying the `communityone.com` domain.

Copying a step fires the `add_ai_assistant` conversion ([Analytics events](../development/analytics-events.md)).
