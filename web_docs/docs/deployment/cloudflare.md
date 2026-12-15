---
title: Cloudflare in front of the Space
sidebar_position: 6
---

# Cloudflare in front of the Space

:::note[Status, 2026-12-14]
Not done. DNS for communityone.com is still at GoDaddy (`ns33`/`ns34.domaincontrol.com`), and that is fine: nothing
on Azure needs Cloudflare. This page is an optional step for bot protection and edge caching. The records email needs
are added at GoDaddy: [Azure services, DNS at GoDaddy](../development/azure-services.md#dns-at-godaddy-what-the-owner-adds-for-email).
If you do move DNS here later, copy every record from that page, the email ones included.
:::

**Why** ([#2385](https://github.com/getcommunityone/open-navigator/issues/2385)). In the 30 days to 7 Dec 2026, Google
Analytics counted 15,000 active users from Singapore, 3,000 from China and 2,000 from the United States, at about one page
each. That's bots running the site's JavaScript. Their API calls used up Neon's 5 GB of monthly network transfer, and
Neon suspended the database ([#2371](https://github.com/getcommunityone/open-navigator/issues/2371)).

Everything we have so far runs inside the Space: nginx limits and the blocklist, and the API's rate limits
([Rate limits](../development/rate-limits.md)). The response cache runs there too. So every bot request still reaches
the Space. Cloudflare's free plan sits in front and can turn traffic away, or answer it from its own cache, before
it gets here.

This page is the owner's checklist. Every step says how to check it worked and how to undo it.

## Before you start: the risk

The Space serves `www.communityone.com` as a Hugging Face custom domain. Hugging Face checks that the name is a CNAME to
`hf.space` and issues the site's certificate itself. With Cloudflare's proxy on (the orange cloud), lookups return
Cloudflare's addresses instead. Hugging Face doesn't document whether its domain check and certificate renewal still
work then. The plan is to keep the record **DNS only** (grey cloud) until the domain is settled, then turn the proxy on
and watch the domain's status on the Space for a few days. **Undo at any time:** set the record back to DNS only. It
takes effect within minutes.

## 1. Move the domain's DNS to Cloudflare (free plan)

1. Create a free Cloudflare account and **Add a site**: `communityone.com`.
2. Cloudflare scans the current records. **Compare them line by line with your registrar's DNS before going on.**
   Email depends on them:
   - every `MX` record;
   - the `TXT` records for SPF (`v=spf1 …`) and DMARC (`_dmarc`);
   - the DKIM records (`…._domainkey`, CNAME or TXT);
   - any verification `TXT` records (Google, Microsoft).

   Add anything the scan missed. Set every mail-related record to **DNS only**: mail can't go through the proxy.
3. Make `www` a **CNAME** to `hf.space`, **DNS only** for now. Leave the apex (`communityone.com`) as it is today.
4. At the registrar, change the nameservers to the two Cloudflare gives you. Wait for Cloudflare to say the site is
   active (usually under an hour; up to a day).

**Check:** mail still arrives at the CommunityOne mailbox (send one from outside). On the Space's Settings → Custom
domain, `www.communityone.com` still reads READY. `https://www.communityone.com/` loads.

**Undo:** set the registrar's nameservers back to the old ones.

## 2. SSL

SSL/TLS → Overview: **Full (strict)**. The Space already has a valid certificate for `www.communityone.com`, so
Cloudflare can check it. Don't use Flexible: it talks plain HTTP to the Space.

## 3. Turn the proxy on

DNS → `www` → switch to **Proxied** (orange cloud).

**Check:**
- `https://www.communityone.com/` loads.
- `curl -sI https://www.communityone.com/api/health` shows `server: cloudflare` and a `cf-ray` header.
- After a deploy that includes #2333, the nginx access log shows many client IPs (Cloudflare passes the visitor's
  address on in `X-Forwarded-For`).
- Over the next days, the Space's Custom domain status stays READY.

**Undo:** switch back to DNS only.

**If Hugging Face shows the domain as pending or failing** while the proxy is on, switch to DNS only, wait for READY,
and record it in #2385. Then we keep Cloudflare for DNS only and rely on the in-Space limits.

## 4. Challenge visitors outside the US and Canada

Security → WAF → Custom rules → Create rule (the free plan allows five):

- **Name:** Challenge outside US and Canada
- **Expression** (Edit expression):

  ```
  (not ip.src.country in {"US" "CA"} and not cf.client.bot)
  ```

- **Action:** Managed Challenge

A real person abroad gets a brief check, usually just a click and often nothing at all, and then browses normally.
Their API calls carry Cloudflare's clearance cookie. A script calling the API directly from Singapore or China can't
pass the check. `cf.client.bot` exempts verified crawlers such as Googlebot and Bingbot, so search indexing is unaffected.

We use a challenge rather than a block because people abroad do follow US local news. If the challenge isn't enough,
change the action to **Block** for the countries that keep showing up (for example `ip.src.country in {"SG" "CN"}`).

**Check:** Security → Events shows the rule's challenges, and their countries match Analytics. Load the site from a US
connection and confirm that no challenge appears.

## 5. Cache the API's public answers at the edge

The API marks cacheable public answers with `Cache-Control: public, max-age=60, s-maxage=300`
([#2383](https://github.com/getcommunityone/open-navigator/issues/2383)). By default Cloudflare doesn't cache JSON, so
add a rule. Caching → Cache Rules → Create rule:

- **When:** Hostname equals `www.communityone.com` **and** URI Path starts with `/api/topics`. Add `/api/browse` and
  `/api/data-centers` as more "Or" conditions on the path. Leave out `/api/stance`: its results carry the reader's own
  answer, so the API doesn't cache them or send `Cache-Control` (#3538), and an older rule that still lists it bypasses
  them anyway.
- **Then:** Eligible for cache. Edge TTL: **Use cache-control header if present, bypass cache if not.** Browser TTL:
  respect origin.

"Bypass if not" is what keeps private answers out of the cache. The API sends `Cache-Control` only on answers it would
cache itself, never on a request with a sign-in token.

**Check:** request the same URL twice. The second answer shows `cf-cache-status: HIT`.

## 6. Leave Bot Fight Mode off at first

On the free plan, Bot Fight Mode can't be skipped for particular paths, and it can challenge the site's own API calls,
which breaks pages. The country rule in step 4 does the job without that risk. Revisit Bot Fight Mode only if bots
from allowed countries become a problem.

## What this doesn't change

- The database still needs the quota reset or a Neon upgrade (#2371).
- The in-Space limits stay: nginx and the API keep limiting per address behind Cloudflare.
- Google Analytics will still count some bots that pass the challenge. Watch Neon's network transfer on the billing page
  as the measure that matters.

Sources: [Hugging Face custom domains](https://huggingface.co/docs/hub/spaces-custom-domain).
