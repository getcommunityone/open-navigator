---
title: MCP server (Open Publica-compatible)
description: The CommunityOne Navigator MCP server gives AI assistants our places, governing bodies, meetings, decisions, transcripts, agendas and minutes, with the same tool names and arguments as the Open Publica MCP server, reading only the public API.
---

# MCP server (Open Publica-compatible)

`packages/mcp-server` (module `navigator_mcp`) is a read-only [Model Context Protocol](https://modelcontextprotocol.io)
server. AI assistants (Claude, ChatGPT, Cursor, VS Code, Codex, Gemini CLI and others) use it to look up a place, its
governing bodies, meetings, decisions, transcripts, agendas and minutes.

**Plug and play with Open Publica.** Its 12 meeting tools have the same names, arguments and output keys as the Open
Publica server ([`com.openpublica/civic-meetings`](https://www.openpublica.com/api-docs), v3.0.0), so a client can use
either server, or both, unchanged. A contract test (`tests/fixtures/openpublica_tools_contract.json`, read from Open
Publica's `tools/list`) fails if a name or argument drifts. Two more tools read agendas and minutes.

**Public API only.** The server calls the public CommunityOne Navigator API (`OPEN_NAVIGATOR_API_BASE`, default
`https://www.communityone.com`) and holds no database credentials, so it only ever serves public data.

## Ids: our standard first

A place is identified by our `jurisdiction_id`, `<name-slug>_<Census GEOID>` (`tuscaloosa_0177256`), so it ties to the
Census standard. Results return it as `account_id` / `government` (Open Publica's key names) and as `jurisdiction_id`,
with the `geoid` and a derived `openpublica_government_id` beside it. Every `government_id` argument accepts:

| Form | Example |
|---|---|
| Our jurisdiction_id | `tuscaloosa_0177256` |
| Census GEOID | `0177256` (place), `01125` (county) |
| Open Publica government_id | `tuscaloosa-alabama`, `sacramento_county-california` |

Bodies follow Open Publica where there is no competing standard: a meeting's body is `category` (its name) with
`category_tag` = our `governing_body_id`, and `discover_meeting_vocabulary` lists a place's bodies as its categories.

## Tools

| Tool | What it does | Reads |
|---|---|---|
| `find_governments_by_name` | Places by name | `/api/search?types=jurisdictions` |
| `find_governments_by_zip` | City and county for a ZIP | `/api/geocode/search` |
| `find_local_governments` | City and county at a coordinate | `/api/geocode/reverse` |
| `get_government_info` | Place profile and its bodies | `/api/jurisdictions/{id}/bodies` |
| `get_government_stats` | Meetings by day, meetings per body | `/api/meetings`, bodies |
| `discover_meeting_vocabulary` | Valid bodies (`category_tag`) and topics | bodies, `/api/topics` |
| `get_coverage_overview` | Totals on file | `/api/stats` |
| `list_recent_meetings` | A place's meetings, newest first, by body / topic / dates | `/api/meetings` |
| `get_meeting` | One meeting: body, decisions, money items, documents, transcript | `/api/meeting/{id}` |
| `search_meeting_transcript` | Words in one transcript, with a jump-to-time link | `/api/meeting/{video}/transcript` |
| `search_meeting_content` | Meetings and agenda/minutes text by keyword | `/api/search` |
| `search_meetings_semantic` | Same keyword search (no semantic index yet; the result says so) | `/api/search` |
| `search_documents` | Agenda and minutes text, with excerpt and `document_url` | `/api/search?types=meeting_documents` |
| `read_document_pages` | A page range of an agenda/minutes PDF as markdown, `## Page N` per page | `/api/document/proxy` |
| `find_help` | Places that help with one need (shelter, food, health care, women, pets, benefits), with 211/988 | `/api/homeless-resources` |
| `local_issue` | What a place said, decided and scheduled on one active topic; local groups; officials; for data centers, the sites in or near it | `/api/topics/...`, `/api/officials/contacts`, `/api/data-centers/site-points` |
| `get_service` | Official page, steps, documents and fees for a public service (311, boat registration, local code, permits, business license, trash, short-term rental, property tax); for emergency room, urgent care or doctor, the 911 notice and each facility's links to check a wait or book a visit | `/api/public-services`, `/api/help/care-links` |
| `get_directions` | Google Maps directions link to a place (name and address, or coordinates) | none (built locally) |
| `contact_script` | Standard call, text or email script to an official on a topic, with follow-up links | `local_issue`'s sources |
| `list_script_roles` | The roles scripts are written for, with channels and sources | none |
| `get_script` | A script for a role: resident to official, family member to a loved one, self support, helping someone homeless, a loved one in prison, talking politics with family | `local_issue`, `find_help` |

### Help tools (#2294)

The help tools follow the [help agent design](help-agent-design.md). They never file, pay or submit anything.

- **`find_help(place, need, latitude?, longitude?, limit?)`:** each item has its name, kind, phone, website, city,
  source, source link and date. Every answer adds 211; `mental_health` and `addiction` put 988 first and, like
  `dental` and `jobs`, have no local listings yet (`available: false`). A point sorts by distance within 25 miles
  and is used for that call only. Domestic violence shelters come back with phone and city only.
- **`local_issue(place, topic, limit?, latitude?, longitude?)`:** `topic` is one of the active topics in
  `dbt_project/seeds/topic_activation.csv`. Sections `said` (meetings, with the matched passage and a timed video
  link), `decided` (on-topic decisions only), `next` (upcoming meetings and hearings, with the agenda link),
  `groups` and `who_decides` (officials at official contact only). Each has `available`, `total` and `items`; a
  failing section says so and the others still answer. Speakers' names are left out. To comment, the answer points
  to the next agenda.
  - For `data-centers` it adds `sites` (#2523), from `/api/data-centers/site-points` for the place's state. Each item
    has `name`, `operator`, `status`, city, county, address, `directions_url` (to the site's coordinates), `source`,
    `license`, `source_url` and `credit` (for example "Epoch AI, CC BY 4.0"; the sources are in
    [citations](../data-sources/citations.md), "Facility inventories").
  - Without coordinates it lists the sites whose city (or county, for a county) is the place, by name. With
    `latitude` and `longitude` it lists the sites within 50 miles nearest-first, with `distance_miles`. The point is
    used for that call only: it isn't sent to the API, stored or returned.
  - With no site in the place, the section says how many the state has and asks for a point.
- **`get_service(place, service)`:** `service` is `311`, `boat_registration`, `local_code`, `permits`, `business_license`,
  `trash`, `short_term_rental` or `property_tax` (the last six since #5588). It returns the official portal, the
  steps and documents in the official page's words, the page's fee wording, the phone, `source_url` and
  `checked_date`, from `public_service_link` ([Public service links](../data-sources/public-services.md), #2357). A
  state service says it is the same everywhere in the state; a row checked over a year ago says to confirm on the
  official site. A row that holds only a link says there are no steps or fees here. With no checked source it says so
  (`available: false`) and never guesses a link or fee.
  - `service` may also be `emergency_room`, `urgent_care` or `doctor` (spaces and hyphens are accepted, #2897). These
    call `GET /api/help/care-links` with `kind` `er`, `urgent` or `clinic` and return `emergency_notice` and
    `not_medical_advice` first, then `facilities`, each with its `links` (`link_kind`, `label`, `url_or_phone`,
    `publisher`, `checked_on`, in the API's order) and the phone `fallback`. The notice is returned even when the API
    has no links or fails. Links only, never a live wait number; nothing about the person is sent or kept.
- **`get_directions(name?, address?, city?, state?, latitude?, longitude?, travel_mode?)`** (#2522): returns
  `directions_url` in Google's public Maps URLs format (`https://www.google.com/maps/dir/?api=1&destination=...`,
  free, no key), plus `destination`, `travel_mode` (driving, walking, bicycling or transit) and a note. Coordinates win
  over an address, and a name alone is not routed. No origin is sent: the person's device starts from where it is.
  `find_help` items and `local_issue` upcoming meetings carry the same `directions_url` when they have an address;
  `location_withheld` shelters never do.
- **`contact_script(place, topic, channel, official?)`** (#2522): `channel` is `call`, `text` or `email`. It reads
  `local_issue` and returns:
  - `to`: the official's name, office, phone, email and contact page, from `contact_official`;
  - `script`, with `[your name]`, `[your street or neighborhood]` and `[what you want them to do]` left for the person;
  - `next_meeting`, with its `directions_url`;
  - `call_url` (`tel:`) for calls, and `text_url` (`sms:`) or `email_url` (`mailto:`) for the other two.
  A call also returns `follow_up.text_url` and `follow_up.email_url` to the same office. Missing contacts or meetings
  are written in `notes`, never invented. Nothing is sent.
- **`list_script_roles()`, `get_script(role, channel?, place?, topic?, need?, official?, include_guidance?)`** (#2526): script templates
  live in `navigator_mcp.scripts` as versioned data (`SCRIPTS_VERSION`), keyed by role.
  - `resident_to_official` renders the `contact_script` call, text and email scripts.
  - `family_member` (channel `conversation`) returns SAMHSA's five steps, its four "what to say" lines quoted word for
    word, the helplines (SAMHSA National Helpline 1-800-662-4357, 988, FindTreatment.gov), the credit, and, with a
    place, `find_help` results for `mental_health` or `addiction` with `directions_url`. Until #2354 loads treatment
    locations, it says so in `notes`.
  - The person's own words stay `[bracketed]`, and the family role asks nothing about the loved one.
  - `self_seeking_support` (channel `text`, #2530): how to reach Crisis Text Line, what to expect, an opening text.
    `family_member` also has a `text` check-in and Crisis Text Line's steps. Every template's words, generated from
    the code: [Script templates](script-templates.md).
  - Three roles follow outside training resources (#2540), each returning `script`, `source`, `credit`, `notes` and
    a `guidance` block. Their guidance is in our words, with links
    ([citations](../data-sources/citations.md#conversation-and-action-scripts)):
    - `helping_someone_homeless` (Homeless Training): with a place, it adds `find_help` shelters nearby.
    - `family_of_incarcerated` (Prison Fellowship, NRCCFI): `conversation` or `text`.
    - `talking_politics_with_family` (Braver Angels), for local disputes such as data centers or license-plate
      cameras: `conversation` or `text`.
  - **Script and guidance are kept apart (#2573).** `script` is only the words to send or say: no tips, training,
    organization names or links, and a test checks every template for this. Steps, the "what to say" lines and
    training links come in a separate `guidance` block (`title`, `steps`, `what_to_say`, `learn_more`), which an
    assistant shows in its own panel. The panel is titled by channel: "Know before you call", "Know before you text",
    "Know before you email", or "Know before you talk" for a conversation.
  - **Do and avoid (#2582).** Every role's guidance, `resident_to_official` included, has `do` and `avoid` lists of
    `{what, how}`, where `how` is a specific instruction. Each conversation role covers listening and patience. A
    `note` says the lists are general practice in our words, so nothing is credited to a source that didn't say it.
    "Know before you go" has them too.
  - **Where inside (#2581).** Each `find_help` place has `where_inside`, the suite or floor its source wrote ("Suite
    201"), or null.
  - **Know before you go (#2573).** Travel to a meeting or an appointment gets its own `know_before_you_go` block
    (`title`, `tips`): from `get_directions(..., purpose="meeting" | "appointment")`, from `local_issue` when there is
    an upcoming meeting, and from `find_help` with its places. The tips are general, in our words, and point to where
    the real details are (the agenda, the place itself). `include_guidance=false` leaves the block out, and `guidance_available` says whether the role has
    one. A text meant to be forwarded never carries guidance.

Nothing is invented: fields CommunityOne Navigator does not hold (`coordinates`, `duration_minutes`, Open Publica's semantic
score) are null, and gaps are written in a result's `notes`. Every result carries an attribution line.

## Run it

```bash
uv pip install -e packages/mcp-server
python -m navigator_mcp.server                      # stdio (clients that launch the server)
python -m navigator_mcp.server --transport http     # Streamable HTTP at http://127.0.0.1:8765/mcp
```

Bound to `127.0.0.1` (the default), the server accepts only localhost `Host` headers (the MCP SDK's DNS-rebinding
guard). Behind a reverse proxy that forwards the public host name, run it with `--host 0.0.0.0` inside the
container, or have the proxy send `Host: 127.0.0.1`.

**Scope of meeting lists.** The API filters meetings by place name, loosely. The server keeps only rows that name the
government asked about, so "Tuscaloosa" never collects "North Tuscaloosa". A county lists only meetings filed under
the county itself, not its cities' (often none yet). One call takes at most 10 `government_ids`.


## Install in a client

Hosted (once `https://www.communityone.com/mcp` is deployed; see "Not yet" below), clients add the URL:

- **Claude Code:** `claude mcp add --transport http open-navigator https://www.communityone.com/mcp`
- **Claude (web or desktop):** Settings → Connectors → Add custom connector → paste the URL.
- **ChatGPT:** add a custom MCP server with the URL.
- **Codex:** `codex mcp add open-navigator --url https://www.communityone.com/mcp`
- **Most other clients** (Cursor `~/.cursor/mcp.json`, VS Code `.mcp.json`, JetBrains, Kiro, Junie):

```json
{ "mcpServers": { "open-navigator": { "type": "http", "url": "https://www.communityone.com/mcp" } } }
```

Locally, over stdio:

```json
{ "mcpServers": { "open-navigator": { "command": "python", "args": ["-m", "navigator_mcp.server"] } } }
```

Using both servers side by side:

```json
{ "mcpServers": {
    "open-navigator": { "type": "http", "url": "https://www.communityone.com/mcp" },
    "civic-meetings": { "type": "http", "url": "https://api.openpublica.com/mcp" } } }
```

## Registry

`packages/mcp-server/server.json` is the entry for the [official MCP Registry](https://registry.modelcontextprotocol.io)
as `com.communityone/open-navigator`; directories that list servers read their install steps from it. Publishing it
needs the hosted URL live and the `communityone.com` domain verified with the registry's `mcp-publisher` tool; the owner
decides when.

## Rate limits

**Callers of the HTTP endpoint:** 60 requests a minute per IP, bursts of 30 (one tool call is one request).
Over the limit the server answers `429` with `Retry-After`; a blocked IP gets `403`. Set with `MCP_*` variables,
the same names the API uses with `API_*`: `MCP_RATE_LIMIT_DEFAULT`, `MCP_IP_BLOCKLIST`, `MCP_IP_BLOCKLIST_FILE`,
`MCP_TRUSTED_PROXIES` and the rest (see the rate limits page in these docs). The limiter is `core_lib.http.ratelimit`;
a copy of this package installed without core-lib runs unlimited and says so in its log, so put it behind a
gateway that limits. stdio has no limits: it serves one local client.

**The server's own API calls:** it waits at least 0.2 s between calls and backs off on `429` (`Retry-After`) and
`5xx`. Hosted in the same container as the API, point it at `OPEN_NAVIGATOR_API_BASE=http://127.0.0.1:8000`:
loopback callers are exempt from the API's limits, which would otherwise count every assistant as one IP.

## Not yet

- **Hosted endpoint:** `https://www.communityone.com/mcp` is not deployed yet.
- **API gaps found while building it** (follow-up issues): `/api/search` ignores `jurisdiction_id` for meetings and
  documents (the server filters by `state` + `city`); `/api/bodies/{id}` answers 500 in production; the document
  proxy answers 502 for the Legistar and dead SuiteOne PDFs tried, so `read_document_pages` reports the original
  `document_url` instead; `/api/meetings` has no body or date filter, so `category_tag` matches the body's name in
  meeting titles and dates are filtered after fetching.
- **Semantic search:** no embedding index, so `search_meetings_semantic` runs the keyword search and says so.
