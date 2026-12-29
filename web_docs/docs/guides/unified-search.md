---
sidebar_position: 1
---

# Unified Search Feature

LinkedIn-style search across contacts, meetings, organizations, and causes.

## Features

### Unified Search
- **Single search box** searches across all content types
- **Real-time autocomplete** suggestions as you type
- **Grouped results** by type (People, Meetings, Organizations, Causes)
- **Advanced filters** for state, NTEE codes, and content types
- **Relevance scoring** - most relevant results first

### Search Experience

The search works like LinkedIn:
1. **Type in the search box** - Recent items and recommended questions first, then matches; results show on Enter or a pick
2. **See all results** - Grouped by People, Meetings, Organizations, Causes
3. **Pick a kind of result** - They are listed under plain headings, such as Meetings and decisions, or Laws
4. **Filter** - Every filter in use is a chip you can take off, and the page's address holds them all. How it works:
   [Search keeps its filters](./site-navigation.md#search-keeps-its-filters)

## Using the Search

### From the Header
**Search** in the header, and in the bar at the bottom of a phone screen, opens `/search` in the place the header names. From a
topic's page it also starts on that topic. Each is a chip you can take off.

### Direct Access
Visit `/search` to access the full search experience.

### Example Searches

**Find People:**
```
Search: "mayor" or "city council member"
Results: Local officials, their titles, and jurisdictions
```

**Find Meetings:**
```
Search: "dental health" or "affordable housing"
Results: Meeting transcripts discussing these topics
```

**Find Organizations:**
```
Search: "food bank" + Filter: "Health"
Results: Nonprofits providing food assistance
```

**Find Causes:**
```
Search: "education"
Results: NTEE categories related to education
```

## API Endpoints

### Unified Search
```bash
GET /api/search?q=dental&types=meetings,organizations&state=AL
```

**Parameters:**
- `q` (optional): Search query; omit to browse by filters
- `types` (optional): Comma-separated types: `leaders`, `meetings`, `documents` (meeting videos), `meeting_documents`, `decisions`, `bills`, `topics`, `questions`, `causes`, `organizations`, `jurisdictions` (places), `grants`, `grant_opportunities`, `news`, `newsletters`
- `date_from` / `date_to` (optional, `YYYY-MM-DD`, both included, #4268): keep records dated in the range, in the rows and in
  `type_totals`. The types with a date are `meetings`, `decisions`, `documents`, `meeting_documents`, `bills`, `news` and `newsletters` (by week); the
  others are dropped while a range is set, and a record with no date never matches. A decision, or a bill named at a
  meeting, takes its meeting's date; a state bill takes its latest action's. An end before its start is a 422. With words
  to match, the range is kept off the date index on purpose (`text_day` in `search_postgres.py`): using it made "zoning" in
  Texas take 58 seconds in place of about 2.
- `state` (optional): 2-letter state code; `city` / `county_fips` / `jurisdiction_id` narrow further
- `ntee_code` (optional): Filter organizations by NTEE code prefix
- `org_type` (optional): Comma-separated organization sub-types, OR'd together; applies to `organizations` (see below). An unknown value returns 400.
- `facets` (optional): `org_type` adds `org_type_totals` to the response
- `counts_only` (optional, default false, #1225): skip every row search and its snippets, and return `type_totals` holding only the types a count query counted (`results` stays empty). A type with no count query in that call (`jurisdictions`, or `leaders`, `persons` and `grants` with no query or place) is left out, so its picker row shows no badge rather than a total from a capped row fetch. A count that times out (`SUBSEARCH_TIMEOUT_S`) is left out too. The home **Search in** picker uses it for both its counts calls.
- `limit` (optional): Max results per type (default: 20)

**Changed 17 Dec 2026 (#4162):** the response has a new field, `timed_out_types` (a list of type keys, empty when none). It names each requested type whose list query timed out (`SUBSEARCH_TIMEOUT_S`, default 10 s), so its rows are missing rather than none; a list that failed for another reason is not named. A timed-out count is still left out of `type_totals` (unavailable, never 0). The search page keeps the tab of a type it asked for whose count didn't come back, shows "—" in place of its number, and, when that tab's list timed out, says "This search took too long" with a **Try again** button instead of "No results found". A count of 0 still hides the tab.

**Changed 18 Dec 2026 (#4330):** the response has a new field, `unserved_types` (a sorted list of type keys, empty when none). Before dispatching sub-searches, `/api/search` checks required serving tables via one cached `to_regclass` lookup (`public.mdm_organization` and `public.mdm_organization_nonprofit` for `organizations`; `public."grant"` for `grants`; 60 s TTL). If a required table is absent — or if `persons` is explicitly requested while `PERSONS_SEARCH_ENABLED` is `False` — the type is skipped, omitted from `type_totals` (never 0), and named in `unserved_types`. `fetchTabCounts` skips the fallback `limit=1` call for unserved types. On the search page, an unserved tab shows "—" instead of 0 and displays "Not available on this site yet" with a plain explanation instead of "No results found". If the table check itself cannot reach the database, it fails open (does not cache the error) and runs as before.

**Changed 16 Dec 2026 (#4141):** a misspelled query is corrected for every type, not only transcripts. When `q` matches nothing as typed in any requested type (first page only, and no leg failed or timed out), the search maps each word to its nearest real spelling in `public.event_document_lexicon` (the same trigram lookup the transcripts leg already used) and runs once more under that spelling. If the corrected search finds anything, the response is that search, with `query` and top-level `corrected_query` set to the spelling searched and `corrected_from` to the words typed; otherwise both are `null` and the answer is the typed query's. A query with any match as typed is never changed, and a corrected query is never corrected again. The correction fields are written on a copy of the cached answer, so a later search for the corrected spelling is not marked as corrected (#4184). `counts_only` calls do the same, so the **Search in** picker's counts use the spelling the results use. The search page says "Showing results for “walt maddox”. Nothing matched “walt madddox”." under the results heading. Transcripts found only under the transcripts leg's own correction don't count as matches for the typed words.

**Changed 13 Dec 2026 (#3271):** a meeting is listed once, not once per copy. `public.meeting_source_map` gives every copy of a meeting (a YouTube video, a platform's captions, an Open Publica meeting `openpublica:<id>`) one `meeting_key` (#3218). `meetings` keeps one result per key, the main copy (YouTube or platform) first, so an Open Publica copy shows only when its main copy doesn't match; an Open Publica copy of an analysed meeting is left out, and `type_totals.meetings` counts keys. `documents` leaves out an Open Publica copy whose main copy has a transcript (that transcript is listed), and `type_totals.documents` counts the same rows. Only Open Publica rows look up the map (one primary-key probe each). If `meeting_source_map` is not published, search lists and counts every copy as before rather than failing. There is no new response field.

**Changed 5 Dec 2026 (#1941):** `news` is a result type. It reads only `public.news_story` (local-government headlines that already passed the name gate, #1838) and the same serving-time name gate as `/api/news` runs again, so a headline naming a private person is never returned. The title is full-text matched (`plainto_tsquery`), and `description` is the headline with the matched words in `<mark>…</mark>` (`ts_headline`), which the card renders with `highlightSnippet`. A result carries `url` (the publisher's link, opens in a new tab), `metadata.source` (publisher), `metadata.date`, `metadata.state_code` and `metadata.jurisdiction`. `state` filters on `state_code`; `city` matches the place name through `jurisdiction_id`; `county_fips` is not applied (news is held at state and place grain). `type_totals.news` counts the same gated rows the list returns. With no `q` the list is newest first and carries the plain headline. Podcasts are not searchable yet (a follow-up once episodes are served in `public`, #1830).

**Changed 17 Dec 2026 (#4415):** `newsletters` is a result type: past Our Town Weekly editions. One result per place and week whose own lines (`public.weekly_edition_item`, title and summary) match `q`, best match first, then newest. A line counts only in the edition of the place it comes from, so a city's line isn't found again in its county's roll-up. `description` is the best line with the words in `<mark>…</mark>`, `subtitle` says how many lines matched, and `url` is the edition's own page, `/this-week/<jurisdiction_id>/<week_start>`. `state` and `city` scope through `jurisdictions`; `date_from` and `date_to` keep `week_start`. With no `q` the list is the newest editions that had a meeting. `type_totals.newsletters` counts every edition in scope, with no cap, and a later page asks for enough editions to fill it. The match uses the GIN index on `to_tsvector('english', coalesce(title, '') || ' ' || coalesce(summary, ''))` (0.3 s for a state, 0.5 s nationwide on 2.67 million lines; 6.4 s without it); the query and the index must keep that expression the same, and a test checks it.


**Changed 18 Dec 2026 (#4634):** Meetings have three sorts: Relevance (the default), Newest first and Oldest first. Under Relevance a meeting whose title holds the searched words together, as whole words, comes first; then one whose AI summary does; then one whose place name or a decision taken at it matches; then every other match (a transcript, or a word found only inside a longer word, such as "oral health" inside "behavioral health"). Ties go to meetings we have read, then to the newest. The list of matches and its count are the same under all three sorts: each word must appear, and quotes ("oral health") ask for the words together. The transcript pool (the newest matching transcripts the search reads) now follows the sort, so Oldest first reaches the oldest transcripts, and under Relevance transcripts with the words in their title join the pool first.

**Changed 18 Dec 2026 (#4638):** The AI-read meeting leg (`search_events_pg` and `count_events`) now matches whole words (`word_pattern` with Postgres `~*` and `\m`/`\M`) on body name, place name, AI summary and city instead of substring `ILIKE '%q%'`, so a search like "oral health" no longer matches or counts "Behavioral Health Committee" meetings unless a decision or transcript matches.

### Organization sub-types (`org_type`)

Organization search reads the golden org master `mdm_organization`, left-joined to the
`mdm_organization_nonprofit` satellite for 990 and NTEE detail, so it returns every
searchable organization type, not only nonprofits (#1221).

| `org_type` | What it matches | Rows (2026-11-26, local warehouse) |
|---|---|---:|
| `nonprofit` | `org_type = 'nonprofit'` | 3,731,149 |
| `foundation` | private foundations: nonprofit `foundation_code` 02, 03 or 04 (IRS BMF) | 134,259 |
| `church` | places of worship | 251,285 |
| `government` | townships, municipalities, police, school districts, counties, agencies | 110,102 |
| `company` | `org_type` `business` + `company` (includes the curated data-center companies) | 5,864 |
| `healthcare` | mostly hospitals | 7,783 |
| `education` | schools and education organizations | 1,227 |
| `political` | parties and political committees | 101 |

`org_type = 'other'` (39,787 rows) is **never** searchable: sampled rows are private family
and living trusts from property records, so they name private persons (see AGENTS.md,
"Privacy and data ethics").

`facets=org_type` returns `org_type_totals` (one real count per sub-type for the same
query and place scope, ignoring the `org_type` narrowing itself) and `organizations_total`
(the exact total for the selected sub-types). The count reads `org_type` from
`mdm_organization` and looks up `foundation_code` and `ntee_code` by `master_org_id`,
so a state facet does not join every nonprofit row (#2148). `type_totals.organizations`,
which drives the pager, is that exact total in browse mode (no `q`). With a text query
it is clamped to `ORG_CANDIDATE_CAP` (2,000), the most rows the capped candidate scan can
return, so every page the pager offers is reachable.

The facet runs only when `organizations` survives the topic, cause and question narrowing,
and never for an `ein` lookup. It is cached for an hour and time-boxed
(`SEARCH_ORG_TYPE_FACET_TIMEOUT_S`, default 6s). On a timeout the facet is omitted, the
timeout is cached for 5 minutes, and the UI shows no count rather than a guess.

On `/search`, `?org_type=` is ignored (no chip, not sent) while the Organizations result
type is unticked.

### Search categories in the UI

The home search box's **Search in** picker and the `/search` Filters share one list,
`web_app/src/lib/searchCategories.ts`: All, Meetings, Videos, Meeting Documents, Decisions,
Bills, Topics, Questions, Causes, Leaders, **Organizations** (all types) with the sub-types
Nonprofits, Foundations, Places of worship, Government bodies, Companies & businesses,
Healthcare, Schools & education and Political groups, then **Places**, Grants and Grant
Opportunities. A sub-type is carried in the URL as `?types=organizations&org_type=<id>`.
`/search` reads it, shows an "Organization type" chip, names the Organizations tab after
it, and offers the sub-types as checkboxes under Filters. Add a category here only when the
API returns real rows for it.

**Response:**
```json
{
 "query": "dental",
 "total_results": 45,
 "results": {
 "contacts": [...],
 "meetings": [...],
 "organizations": [...],
 "causes": [...]
 },
 "filters": {
 "state": "AL",
 "ntee_code": null,
 "types": ["meetings", "organizations"]
 }
}
```

### Autocomplete Suggestions
```bash
GET /api/search/suggest?q=dent&limit=5
```

**Response:**
```json
{
 "query": "dent",
 "suggestions": [
 "dental health",
 "dental services"
 ]
}
```

## Data Sources

Search queries across:

**Contacts** (Local Officials):
- ~1,500 officials across 5 states
- Names, titles, jurisdictions
- Files: `data/gold/states/{STATE}/contacts_local_officials.parquet`

**Meetings** (Transcripts):
- ~153,000 meeting records
- Titles, bodies, dates, jurisdictions
- Files: `data/gold/states/{STATE}/meetings.parquet`

**Organizations** (all searchable types, see "Organization sub-types" above):
- `public.mdm_organization` (golden org master, ~4.1M rows) left-joined to `public.mdm_organization_nonprofit`
- Names, cities, states, org type and subtype, NTEE codes and 990 figures for nonprofits

**Causes** (NTEE Categories):
- 196 nonprofit categories
- Codes, descriptions, categories
- File: `data/gold/reference/causes_ntee_codes`

## UI Components

### Search Result Card
Each result shows:
- **Icon** - Visual indicator of type (person, calendar, building, heart)
- **Title** - Name, meeting title, organization name
- **Subtitle** - Context (location, date, category)
- **Description** - Preview snippet
- **Badge** - Type indicator with color coding

### Color Coding
- **People** (Contacts): Blue
- **Meetings**: Green
- **Organizations**: Purple
- **Causes**: Pink

### Filter Chips
Quick-toggle filters for:
- All content types (default)
- Individual types (People, Meetings, Organizations, Causes)
- State filter
- Advanced filters panel

## Example Use Cases

### 1. Find Local Health Officials
```
Query: "health"
Types: Contacts
State: AL
→ Shows health department officials in Alabama
```

### 2. Research Affordable Housing Meetings
```
Query: "affordable housing"
Types: Meetings
State: MA
→ Shows all meetings discussing affordable housing in Massachusetts
```

### 3. Discover Food Assistance Organizations
```
Query: "food"
Types: Organizations
→ Shows food banks, pantries, and meal programs
```

### 4. Explore Education Causes
```
Query: "education"
Types: Causes
→ Shows NTEE categories for schools, scholarships, tutoring
```

## Performance

- **Relevance scoring**: Text matching with position boosting
- **Limited file scanning**: Max 5 states for contacts/meetings
- **National file optimization**: 1000-row sample for orgs
- **Autocomplete**: Common terms pre-indexed
- **Real-time filtering**: Client-side type filtering

## Technical Details

### Backend (FastAPI)
- **Router**: `/api/routes/search.py`
- **Functions**:
 - `unified_search()` - Main search endpoint
 - `search_suggestions()` - Autocomplete
 - `search_contacts()` - People search
 - `search_meetings()` - Meeting search
 - `search_organizations()` - Org search
 - `search_causes()` - Cause search
 - `calculate_relevance_score()` - Scoring algorithm

### Frontend (React + TypeScript)
- **Component**: `/frontend/src/pages/UnifiedSearch.tsx`
- **Features**:
 - React Query for data fetching
 - Autocomplete with debouncing
 - URL parameter sync
 - Responsive design
 - Keyboard navigation

### Routing
- **URL**: `/search?q={query}&state={state}`
- **Header Integration**: Global search redirects to `/search`
- **Deep Linking**: Share search results via URL

## Quick Start

### Start the API
```bash
cd /home/developer/projects/open-navigator
source .venv/bin/activate
uvicorn api.main:app --reload --port 8001
```

### Start the Frontend
```bash
cd frontend
npm run dev
```

### Test the Search
1. Navigate to http://localhost:5173
2. Click the search bar in the header (any page except home)
3. Type "dental health"
4. Press Enter
5. See results grouped by type!

## Future Enhancements

Potential improvements:
- Full-text search with Elasticsearch
- Fuzzy matching for typos
- Geographic proximity scoring
- Revenue/budget filters for orgs
- Search history/recent searches
- Save searches
- Email alerts for new results
- Export results to CSV

## Troubleshooting

**No results found:**
- Check data files exist in `data/gold/`
- Try broader search terms
- Remove filters
- Check state filter matches available data

**Slow searches:**
- Reduce limit parameter
- Filter by specific types
- Specify state to limit file scanning

**Autocomplete not working:**
- Check API is running on port 8001
- Verify `/api/search/suggest` endpoint
- Check browser console for errors
