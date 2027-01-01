---
title: Rate limits, IP blocking and IP logging
description: Per-IP limits on the public API and MCP server (nginx outer guard plus friendly per-route limits in the API), how to block an IP, what is logged, and every setting.
---

# Rate limits, IP blocking and IP logging

The public API (`/api/...`) and the MCP server are free to use. Limits keep them fast for everyone: a normal
visitor, app or AI assistant never meets them, and a runaway script gets a clear `429` telling it when to retry.

## The limits

Each limit is per client IP address.

| Path | Friendly limit (the API) | Outer guard (nginx) |
|---|---|---|
| `/api/*` (default) | 120 requests a minute, bursts of 120 | 20 a second, bursts of 100, 30 open connections |
| `/api/search` | 60 a minute, bursts of 30 | 5 a second, bursts of 20 |
| `/api/document/proxy` | 30 a minute, bursts of 15 | 5 a second, bursts of 20 |
| `/api/chat/meetings` | 20 a minute, bursts of 5 | 5 a second, bursts of 20 |
| `/api/contact/submit` | 10 a minute, bursts of 3 | as `/api/*` |
| `/api/obituaries/submit` | 5 a minute, bursts of 2 | as `/api/*` |
| `/mcp` (when deployed) | set by the MCP server (`MCP_RATE_LIMIT_*`) | 5 a second |

These are never limited: `/health`, `/api/health`, `/api/ready`, page loads, static files, and callers inside the container
(loopback), such as the MCP server reading the API.

### What a client sees

Every API response carries the limit that applied:

```
RateLimit-Policy: 120;w=60;burst=120
RateLimit-Limit: 120
RateLimit-Remaining: 117
```

Over the limit, the response is `429 Too Many Requests` with a `Retry-After` header (seconds) and a JSON body:

```json
{"error": "rate_limited", "detail": "Too many requests. Limit 60 per 60 s; retry in 2 s.", "retry_after": 2}
```

A well-behaved client waits `Retry-After` seconds and tries again. The MCP server does this itself.

## How it is built

We use what is already in the container rather than adding a gateway:

1. **nginx** (`.huggingface/nginx.conf`) is the front door of the Hugging Face Space. It is a standard open-source
   gateway with rate limiting (`limit_req`, `limit_conn`), IP blocking (`geo`) and access logs built in. It is
   the outer flood guard: its limits are high, and it refuses floods before they reach Python.
2. **The API middleware** (`core_lib.http.ratelimit`, wired in `api/main.py`) applies the friendly per-route
   limits above, adds the `RateLimit-*` headers, and is the only guard when the API runs without nginx (local
   development, tests, another host). It has no dependencies beyond the standard library.

### Why not Kong, APISIX, Tyk or KrakenD?

They are good open-source API gateways, but each is another service to run, configure and upgrade. Our API is one
FastAPI process behind one nginx in one container. What they would add (API keys, quotas per key, a developer
portal, analytics) only matters once we issue API keys. If we do, Kong or APISIX (both built on nginx) are the
natural next step, and the nginx limits move into their config. A CDN or WAF in front (Cloudflare and similar)
is the other option, for attacks bigger than one container can absorb. The steps for Cloudflare's free plan, with a US and Canada
challenge and edge caching, are in [Cloudflare in front of the Space](../deployment/cloudflare.md) (#2385).

### The client IP

The Space is reached only through Hugging Face's proxy, so the address nginx sees is the proxy's. nginx takes the
real caller from `X-Forwarded-For`, trusting only private ranges and reading right to left, so a client cannot
pretend to be someone else by sending its own `X-Forwarded-For`. nginx then passes just the resolved IP to the
API, which trusts `X-Forwarded-For` only from loopback (`API_TRUSTED_PROXIES`).

**If that goes wrong,** every visitor shares one limit and the site starts answering `429`. The quick fix is
`API_RATE_LIMIT_ENABLED=false` in the Space's variables (it restarts with the API limits off); then add the proxy's
range with `set_real_ip_from` and redeploy.

**Check after each deploy that changes this:** the nginx access log should show many different client IPs. If
every line shows the same private address, Hugging Face's proxy connects from a range nginx does not trust, and
everyone shares one limit. Add that range with `set_real_ip_from`.

## Blocking an IP

Add the address or range to `.huggingface/ip-blocklist.txt`, with the date and the reason:

```
198.51.100.0/24   # 2026-12-07 scraper ignoring 429s
```

Both nginx and the API refuse it with `403` on every path. nginx reads the file when the container starts; the
API re-reads it within 30 seconds of a change. For a block that must apply without a rebuild, set
`API_IP_BLOCKLIST` (comma separated) in the Space's variables; the Space restarts with it.

Block a range only after the limits have failed: they already stop most abuse, and a blocked range can hold
innocent people (a school, a library, a mobile carrier).

## IP logging

- **nginx** writes `/app/logs/nginx-access.log`: client IP, time, method and path (never the query string, which
  can hold what a visitor typed, such as an address), status, bytes, response time, whether a
  limit applied (`limit=PASSED|DELAYED|REJECTED`), user agent, the proxy's address (`peer=`), the raw
  `X-Forwarded-For` and the request id.
- **The API** logs each request with the client's network only (`/24` for IPv4, `/48` for IPv6). Set
  `API_LOG_CLIENT_IP=full` for the full IP or `off` for none. nginx keeps the full IP, which blocking needs.
- Refusals (`429`, `403`) are logged at most once a minute per IP, so a flood cannot flood the log.

An IP address is personal data in many places. We keep IPs only to stop abuse, only in these logs, and they go
when the container restarts (the Space's disk is not persistent). Do not copy them into the warehouse,
analytics or issues. If logs are ever shipped somewhere that keeps them, set a retention limit there.

## The response cache

Rate limits cap how fast one address can call the API, but every visitor still asked Neon the same national questions,
and Neon's Free plan suspends the database once a month's network transfer is used up (5 GB; it ran out on 7 Dec 2026,
[#2371](https://github.com/getcommunityone/open-navigator/issues/2371)). So the API keeps public JSON answers in memory
for a few minutes ([#2383](https://github.com/getcommunityone/open-navigator/issues/2383),
`core_lib.http.response_cache`):

- **What is cached:** a `GET` on a public data route (the list is below) with no `Authorization` header, answered `200`
  with JSON, no `Set-Cookie`, and a body of 4 MB or less. The key is the path and the query string, with its parameters
  sorted.
- **Never cached:** sign-in, addresses, geocode, search, chat, contact, batch jobs, admin, live vote counts, and anything
  sent with a token. A looked-up address is never stored ([privacy rules](privacy-and-data-ethics.md)). The stance game (`/api/stance`) is
  not cached either (#3538): its results carry the reader's own answer (`player_id`) and tallies that change with each
  answer, and its packs come from memory, so caching saves no database read.
- **One reader per answer:** when many requests miss the same answer at once, one goes to Neon and the rest wait for
  it, so a burst on a cold page doesn't stampede the database.
- **Bounded:** at most `API_RESPONSE_CACHE_MAX_MB` of bodies; the least recently used go first.
- **Headers:** `X-Cache: HIT` or `MISS`. A cacheable answer without its own `Cache-Control` gets
  `public, max-age=60, s-maxage=300`, so a CDN in front can cache it too.
- **Where it sits:** innermost, inside the rate limiter, so cached answers still count against a client's limit, and CORS
  and gzip are worked out per request. Each worker process keeps its own copy.

- **Kept until the data version moves (#3532, #3551):** while the API knows a data version, an answer is kept for
  `API_RESPONSE_CACHE_VERSIONED_TTL_S` (6 hours); with no version, answers keep the plain five minutes. Browsers and
  CDNs can't see the version, so their header keeps `s-maxage=300`. The cached answers in the shared store are filed
  under the version, so a new version never reads the old ones.
- **Where the version comes from (#3551, #4183):** never from the database. At boot it is `API_DATA_VERSION`, or the
  stamp file (`API_DATA_VERSION_FILE`, else `data_version.txt` in `API_RESPONSE_CACHE_SHARED_DIR`). Every request
  checks the stamp file (a `stat`, no query); when its text changed, the worker drops its memory answers and its inner
  caches. The version moves only when `POST /api/admin/cache-version` is called (with `API_CACHE_ADMIN_SECRET`) or the
  stamp file is rewritten; `python -m hosting.warm_api` does one of the two before warming (see
  [API warm-up](api-warm-up.md#pushing-a-new-data-version-3551)). A hit makes no database call, so a sleeping Lakebase
  (it bills for every hour it is awake) stays asleep, and a restart does not move the version: the stamp file and the
  shared store outlive it.
- **What the database version counts (#3538):** `api.data_version.served_data_version` is no longer on the request
  path (#3551), but it still hashes only the served tables. It leaves out the tables the API writes while it runs that
  no cached route reads (`api.data_version.RUNTIME_WRITTEN_TABLES`: `user`, whose `last_login` changes on every
  signed-in request, stance answers, donations, contact forms, follows, claims, alerts and saved feed settings).
  Counting them dropped the whole cache on every sign-in, so each answer was read from the database again. Two tables
  the API writes are read by cached routes, so they stay in the hash (`RUNTIME_WRITTEN_SERVED_TABLES`): the
  meeting-document gap cache, which the Raised Eyebrows lens on `/api/lenses` shows, and the job application links on
  `/api/data-centers/application-links`, which admins edit. Both change rarely. A left-out table must feed no cached
  answer, because a hit never checks the version and would serve the old answer for the 6 hours.
  `tests/test_data_version_3538.py` fails when an ORM model or an `INSERT INTO public.<table>` under `api/` is on
  neither list, when a cached `GET` route's module reads a left-out table, and when a stance results answer is stored.

A dbt rebuild or a publish shows once the version moves: run `python -m hosting.warm_api` after it. Against a local
API it rewrites the stamp file when `API_CACHE_ADMIN_SECRET` isn't set; against any other API without the secret it logs
a WARNING naming `API_CACHE_ADMIN_SECRET`, and that API keeps its old answers for up to the 6 hours (#4183). Restarting
the API does not help, because the stamp file and the shared store outlive it. Measured on
14 Dec 2026 with 4 workers after `python -m hosting.warm_api`: 30 of 32 repeat calls to outcomes, `yoy` and timeline were
hits in about 0.005 s, where a miss took 1.5 to 4.6 s.

The test, `tests/test_api_response_cache_2383.py`, adds a probe route under `/api/topics` to the real app and puts it
first in the route list. When a built frontend is present (`api/static/index.html`), the app's last route is the SPA
catch-all, which answers any unmatched `/api/*` path with 404, so a probe added after it would never be reached
([#2883](https://github.com/getcommunityone/open-navigator/issues/2883)).

### Which routes are cached

The allowlist is in `api/main.py` (`response_cache_config`). A route is cached when its path starts with one of the
prefixes or equals one of the exact paths, and matches none of the exclude patterns
([#3540](https://github.com/getcommunityone/open-navigator/issues/3540)).

**Prefixes, from #2383:** `/api/topics`, `/api/browse`, `/api/data-centers`, `/api/trending`,
`/api/trends`, `/api/rankings`, `/api/news` (exact path, so `/api/newsletter` is never cached, #4251), `/api/lenses`, `/api/money-flow`, `/api/short-term-rentals`.

**Prefixes added in #3540.** A code audit on 14 Dec 2026 read each of these routes, and a second reader checked it. Each
reads only served tables, and its answer is the same for every visitor until the next publish:

| Prefix | Routes |
|---|---|
| `/api/legislation` | the list and `/facets` |
| `/api/benchmark/` | `/{metric}` |
| `/api/editions` | the list, `/sample` and `/{jurisdiction_id}/{week_start}` |
| `/api/officials/` | `/contacts`, `/county-contacts` |
| `/api/local-finance` | the summary, `/property-tax-rate`, `/sales-tax-rate`, `/combined` |
| `/api/organizations/` | `/{master_org_id}` and its `/funding` |
| `/api/coverage/` | `/recorded-meetings` and `/by-state` |
| `/api/cpi/` | `/annual` |
| `/api/funding/` | `/grants` |
| `/api/bills` | the list, `/sessions`, `/map`, `/filter-options`, `/versions`, `/{bill_id}`, `/{bill_uid}/meetings` |
| `/api/decision/` | `/map`, `/{id}`, `/{id}/related`, `/{id}/thread` (the slash keeps `/api/decisions` out) |
| `/api/grants/` | `/top`, `/{grant_id}` |
| `/api/event-bill/` | `/{event_bill_id}` |
| `/api/job-resources/` | `/points` |
| `/api/jurisdiction/` | `/{id}/documents`, `/{id}/meeting-documents` (the slash keeps `/api/jurisdictions/*` out, and `/api/jurisdiction-mapping/*`, which is for admins only and must never be cached, #4146) |
| `/api/meeting/by-video/` | `/{video_id}` |
| `/api/meetings/bodies` | the list of bodies |
| `/api/alpr-cameras/states`, `/api/alpr-cameras/counties` | camera counts by state and county |
| `/api/health/center-` | `/api/health/center-clusters`, `/api/health/center-states` (not `/api/health` or `/api/ready`) |
| `/api/openpublica/meetings/by-video/` | `/{video_id}` |

**Prefixes added in #5947 (top public pages):**

| Prefix | Notes |
|---|---|
| `/api/reels` | `/api/reels`, `/api/reels/overview`, `/api/reels/towns/{id}`, `/api/reels/meetings/{id}`. `POST /api/reels/near` is never cached. `GET` requests with `block`, `block_group`, `tract`, or `q` bypass the cache before `cache_key()` is built (`bypass_query_params`) and return `Cache-Control: no-store`. |
| `/api/meeting/` | `/api/meeting/{id}`, `/api/meeting/{id}/turns`, `/api/meeting/{id}/transcript`, `/api/meeting/{id}/bills`, `/api/meeting/by-video/{video_id}`. Excludes `/api/meeting/{id}/comparison` (reads runtime-written `meeting_document_gap_cache`). |
| `/api/jurisdictions/` | `/api/jurisdictions/{id}/council-districts`, `/api/jurisdictions/county-of`. `/api/jurisdictions/{id}/bodies` is on the short tier below. |

**Short-TTL tier (#5947).** Public lists that depend on today's date (`current_date`, `recent_transcribed_meeting`) stay on
the plain `API_RESPONSE_CACHE_TTL_S` (default 300 s) even when a data version is known: `/api/meetings`,
`/api/meetings/next`, `/api/meetings/topics`, `/api/decisions`, `/api/meetings/platform/`, and
`/api/jurisdictions/{id}/bodies` (the last 365 days of meetings, and who is mayor today).

**Query-parameter bypass (#5947).** Any `GET` carrying `block`, `block_group`, `tract`, or `q` is bypassed before the
cache key is computed, so reader Census areas and free-text searches never enter memory or the shared disk cache.
A `GET` with more than one `place` (`bypass_repeated_params`) is bypassed too: one place is a town's public page, several
are a reader's own list. `/api/reels` and `/api/reels/overview` also answer those with `Cache-Control: no-store`, so
nginx and the browser keep no copy.

**When the data version moves (#5947).** The officials list, which decides whose full name may be shown, is emptied with
the other inner caches. The first answer waits for the new list; if it can't load, every name is shortened. An answer
that was being read when the version moved goes to its own reader and is not stored. Between publishes the list is
refreshed hourly in the background, and a list older than 6 hours is dropped rather than used.

Default cacheable responses carry `Cache-Control: public, max-age=60, s-maxage=<ttl>, stale-while-revalidate=300`. nginx
follows it: a copy it keeps is never served more than 5 minutes after `s-maxage` runs out
([The nginx response cache](../deployment/huggingface-spaces.md#the-nginx-response-cache)).

**Exact paths (#3540),** where a prefix would also catch a route that must never be cached:

| Path | Why not a prefix |
|---|---|
| `/api/stats` | `/api/stats/search` takes free text |
| `/api/search/special-district-functions` | `/api/search` and `/api/search/suggest` take free text |
| `/api/meeting-quotes/home` | Home's quotes (#5492), the same for every reader of a state (#5633) until the next publish |
| `/api/meeting-quotes` | One topic's quotes (#5567), by topic, state and number of quotes: the same for every visitor until the next publish |
| `/api/homeless-resources/shelter-points` | `/api/homeless-resources` takes the visitor's latitude and longitude |
| `/api/policy-question/` | the list only; `/{id}`, `/instances` and `/meetings` depend on today's date |

**Excluded (#3540):** `^/api/stance/packs/[^/]+/(results|choice-results)$`. These are live reader votes and the
reader's own answers. `/api/stance` is no longer a cached prefix (#3538); the exclude stays as a guard in case it is
added back.

Not cached yet, from the same audit: meeting detail (`/api/meeting/{id}`) waits on an exclude for
`/comparison`, which changes when a reader asks for document gaps; people (`/api/person/`) waits until the instance
serves the `public` schema only, since `gold` holds private persons' contact details; `/api/decisions` waits until a
database error stops answering an empty `200`. Several routes under today's prefixes depend on today's date or answer
errors as `200`, which matters once answers are kept until a publish.

`tests/test_response_cache_allowlist_3540.py` walks the real app's routes. It fails if any `GET` route the audit marked
never-cache (sign-in, admin, search, addresses, live votes and so on) matches the allowlist, if an entry added in #3540
catches a route the audit marked short-lived, or if an added entry matches no real route.

### Which browser calls carry the sign-in token

The cache skips any request with an `Authorization` header, so the web app sends the token only to routes that read the
user ([#3542](https://github.com/getcommunityone/open-navigator/issues/3542)). A signed-in reader's other calls are the
same as a guest's and share the cached answers.

- **The rule:** `needsAuth(path)` in `web_app/src/lib/api.ts`. The shared `api` client adds `Authorization: Bearer`
  only when it says yes, and never to another host. The list, `AUTH_PATH_PREFIXES`, matches whole path segments under
  `/api`: `/auth`, `/feed`, `/social`, `/alerts`, `/people/claim`, `/admin`, `/chat`, `/batch-jobs`, `/deployments`,
  `/data-requests`, `/donations` and `/contact`. They cover every route in `api/` with a `get_current_user`,
  `require_auth` or `require_admin` dependency, and the meeting chat, which reads the token itself. `/donations` and
  `/contact` read no user today; they stay on the list from the issue and are never cached anyway.
- **A new route that reads the user** adds its prefix to that list in the same pull request. Without it the route gets
  no token and answers as a guest, or with `401`. `web_app/src/lib/needsAuth.test.ts` holds the list.
- **Direct `fetch` calls** that set the header themselves (`authHeaders()` for batch jobs and deployments, the profile
  save, the meeting chat) go only to routes on the list.
- **A `401`** signs the reader out only when the call carried the token.
- **The signed-in user:** `/api/auth/me` is kept in `sessionStorage` for up to an hour, tied to the token
  (`web_app/src/lib/authUserCache.ts`), and dropped on sign-in, sign-out and a `401`. A page that changes the profile
  calls `refreshUser()`, which always asks the API.
- **React Query defaults** (`web_app/src/main.tsx`): an answer stays fresh for 60 minutes and is kept for 120, with no
  refetch on window focus or reconnect. Public data changes only when a rebuild is published.
- **Admin polls** (deployments, data sources, website lookup, Facebook meetings) run only while a job is live and never
  in a background tab.

## Settings

All are environment variables. `API_` is the web API; the MCP server reads the same names with `MCP_`.

| Variable | Default | Meaning |
|---|---|---|
| `API_RATE_LIMIT_ENABLED` | `true` | `false` turns the API limits off (the blocklist still applies) |
| `API_RATE_LIMIT_DEFAULT` | `120/minute burst 120` | the default limit: `<n>/<second\|minute\|hour>[ burst <n>]` |
| `API_RATE_LIMIT_RULES` | the table above | per-path limits: `/api/search=60/minute burst 30;/api/x=10/minute`; replaces the built-in rules |
| `API_RATE_LIMIT_EXEMPT` | health, page shell, static | path prefixes never limited, comma separated |
| `API_IP_BLOCKLIST` | none | IPs/CIDRs refused with 403, comma separated |
| `API_IP_BLOCKLIST_FILE` | `.huggingface/ip-blocklist.txt` in the image | file of IPs/CIDRs, one per line |
| `API_IP_ALLOWLIST` | loopback | IPs/CIDRs never limited |
| `API_TRUSTED_PROXIES` | loopback | peers whose `X-Forwarded-For` is believed |
| `API_RESPONSE_CACHE_ENABLED` | `true` | turns the response cache off with `false` |
| `API_RESPONSE_CACHE_TTL_S` | `300` | seconds a cached answer is kept while the data version is unknown |
| `API_RESPONSE_CACHE_VERSIONED_TTL_S` | `21600` | seconds a cached answer is kept while the data version is known (#3532) |
| `API_RESPONSE_CACHE_MAX_MB` | `128` | memory for cached bodies, per worker |
| `API_RESPONSE_CACHE_SHARED_DIR` | `<tempdir>/open-navigator-response-cache-api` | shared on-disk second-level cache read by every worker (`X-Cache: SHARED`); empty string turns it off (#3537) |
| `API_RESPONSE_CACHE_SHARED_MAX_MB` | `256` | byte cap for the shared on-disk cache; oldest files are evicted when full (#3537) |
| `API_RESPONSE_CACHE_PREFIXES` | public data routes | comma separated path prefixes; replaces the built-in list |
| `API_RESPONSE_CACHE_EXACT` | the exact paths above | comma separated exact paths; replaces the built-in list (#3540) |
| `API_RESPONSE_CACHE_EXCLUDE` | the stance results pattern | comma separated regexes searched against the path; added to the built-in list, never replacing it. A bad regex turns the cache off (#3540) |
| `API_LOG_CLIENT_IP` | `masked` | `masked`, `full` or `off` |

The API limits are kept in memory in each process. The Space runs one API process, so that is exact; with more
processes or replicas, each keeps its own count (nginx still limits the total per container).
