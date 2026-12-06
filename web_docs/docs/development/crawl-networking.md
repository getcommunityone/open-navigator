---
title: Crawl networking and the direct-route retry
sidebar_label: Crawl networking
description: Why website crawls retry network-level failures outside the VPN, and the line the retry keeps.
---

# Crawl networking and the direct-route retry

Issue #2014. Module: `scrapers.net.direct`.

## Why

The crawl machine sends traffic through a VPN. Many government sites refuse VPN and
data-center addresses at the network level: the TLS handshake is cut off
(`UNEXPECTED_EOF_WHILE_READING`) or times out. The same request over the home line works.

## What it does

`get_with_direct_fallback(client, url)` (sync) and `aget_with_direct_fallback` (async)
call `client.get` first. Only on a connection-level failure (connect error or timeout,
TLS EOF, reset, server disconnect during the handshake) the request is retried once
through a transport bound to the non-VPN interface (`SO_BINDTODEVICE` before `connect()`).
The direct interface is the device of the default route, and only when another device
holds a `0.0.0.0/1` or `128.0.0.0/1` catch-all (a VPN). With no VPN, nothing extra happens
and the original error stands. Each host is logged once at INFO.

## The line it keeps

- **Network failures only.** An HTTP answer (403, 429, 404, 500) is never retried here.
  403 and 429 still mean stop or back off (AGENTS.md, Scraping).
- **Same identity.** The retry sends the caller's headers (`open-navigator` user agent),
  timeout and redirect setting. The per-host delay of the caller still applies.
- Google, YouTube and Gemini hosts (Gemini API generativelanguage.googleapis.com and aiplatform.googleapis.com, ai.google.dev, gemini.google.com, youtube.com, youtu.be, ytimg.com, googlevideo.com, google.com, googleapis.com and their CDNs) are never retried off the VPN (owner rule, 2026-12-05). The retry is for civic websites and meeting portals only. See `EXCLUDED_HOST_SUFFIXES` in `scrapers.net.direct`.

## Wired in

`scrapers.discovery.scrape_http.async_get_with_vpn_bypass` (so `PoliteClient`, the
discovery pipeline and social media discovery), `scrapers.platforms.doctext`,
`scrapers.meetings.doctext`, `scrapers.suiteone` (doctext, portal, pubdates).
Left out: crawlers that use `requests` (`discovery/http_fetch.py`) and the API-style
loaders in `ingestion`.

## Switches

| Variable | Effect |
| --- | --- |
| `OPEN_NAVIGATOR_DIRECT_FALLBACK=0` | Turn the fallback off (default on). |
| `OPEN_NAVIGATOR_DIRECT_IFACE=<dev>` | Use this interface instead of auto-detecting. |
