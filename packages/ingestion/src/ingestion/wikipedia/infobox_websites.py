"""Official websites from English Wikipedia infoboxes for cities, towns, townships and counties (#2758).

Many small governments' sites are named only in the Wikipedia infobox (``| website = ...``), not in Wikidata (P856),
so the Wikidata source misses them (it covers 10 townships). For each active municipality, township and county:

1. Wikidata maps its GNIS id (P590; our ``int_jurisdictions.ansicode``) to its English Wikipedia article. Exact: no
   name matching.
2. The Wikipedia API returns the articles' wikitext, 50 titles a request; the infobox ``website`` value is parsed.

Rows go to ``bronze.bronze_wikipedia_jurisdiction_website`` (PK ``gnis_id, article_title``), upserted. An empty or
missing infobox field is stored with ``website_url`` null, so a re-run knows the article was read.

Polite to Wikimedia (https://foundation.wikimedia.org/wiki/Policy:User-Agent_policy, API etiquette): identifies as
``open-navigator`` with a contact, one request at a time at least 1 second apart, ``maxlag=5``, backs off on 429/503.
A website URL is a fact; the source is cited as Wikipedia (CC BY-SA 4.0).

Run::

    python -m ingestion.wikipedia.infobox_websites --states MN --dry-run
    python -m ingestion.wikipedia.infobox_websites                 # every state
"""

from __future__ import annotations

import argparse
import re
import time
import urllib.parse
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv
from loguru import logger

ROOT = Path(__file__).resolve().parents[5]
TABLE = "bronze.bronze_wikipedia_jurisdiction_website"
SPARQL = "https://query.wikidata.org/sparql"
WP_API = "https://en.wikipedia.org/w/api.php"
GNIS_BATCH = 400
TITLE_BATCH = 50
MIN_INTERVAL_S = 1.0

DDL = [
    "create schema if not exists bronze",
    f"""create table if not exists {TABLE} (
        gnis_id text not null,
        wikidata_qid text,
        article_title text not null,
        article_url text,
        website_raw text,
        website_url text,
        fetched_at timestamptz not null,
        primary key (gnis_id, article_title)
    )""",
]

_INFOBOX_WEBSITE = re.compile(
    r"^\s*\|\s*website\s*=[ \t]*(.*)$", re.MULTILINE | re.IGNORECASE
)
_URL_TEMPLATE = re.compile(r"\{\{\s*url\s*\|\s*(?:1\s*=\s*)?([^|}]+)", re.IGNORECASE)
_BRACKET_LINK = re.compile(r"\[\s*(https?://[^\s\]]+)")
_BARE = re.compile(r"(https?://[^\s|\]}<]+)")
_DOMAIN_ONLY = re.compile(
    r"^(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/\S*)?$", re.IGNORECASE
)


def parse_infobox_website(wikitext: str) -> tuple[str | None, str | None]:
    """(raw value, URL) of the first infobox ``website`` field. ``{{official URL}}`` / ``{{official website}}`` with no
    argument read Wikidata P856, which is empty for these places, so they give no URL."""
    m = _INFOBOX_WEBSITE.search(wikitext or "")
    if not m:
        return None, None
    raw = re.sub(r"<!--.*?-->", "", m.group(1)).strip()
    if not raw or raw.startswith("|"):
        return None, None
    url = None
    for pat in (_URL_TEMPLATE, _BRACKET_LINK, _BARE):
        hit = pat.search(raw)
        if hit:
            url = hit.group(1).strip()
            break
    if url is None and _DOMAIN_ONLY.match(raw):
        url = raw
    if url and not re.match(r"https?://", url, re.IGNORECASE):
        url = "http://" + url
    return raw[:500], url


class Polite:
    def __init__(self, client: httpx.Client):
        self.client = client
        self._last = 0.0

    def get(self, url: str, **params) -> httpx.Response:
        return self.request("GET", url, params)

    def post(self, url: str, **data) -> httpx.Response:
        return self.request("POST", url, data)

    def request(self, method: str, url: str, params: dict) -> httpx.Response:
        for attempt in range(5):
            wait = self._last + MIN_INTERVAL_S - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                if method == "POST":
                    resp = self.client.post(url, data=params)
                else:
                    resp = self.client.get(url, params=params)
            except httpx.TransportError as err:
                logger.warning("{}: {}; backing off {}s", url, err, 10 * (attempt + 1))
                time.sleep(10 * (attempt + 1))
                continue
            finally:
                self._last = time.monotonic()
            if resp.status_code in (429, 500, 502, 503, 504):
                backoff = int(resp.headers.get("retry-after", "0") or 0) or 10 * (
                    attempt + 1
                )
                logger.warning("{} {}: backing off {}s", url, resp.status_code, backoff)
                time.sleep(backoff)
                continue
            if resp.status_code == 403:
                raise RuntimeError(f"{url}: 403; stopping (AGENTS.md)")
            resp.raise_for_status()
            if '"code":"maxlag"' in resp.text[:300]:
                time.sleep(5 * (attempt + 1))
                continue
            return resp
        raise RuntimeError(f"{url}: still refused after retries")


def gnis_ids(states: list[str] | None, refresh: bool = False) -> list[str]:
    from sqlalchemy import text

    from ingestion.pgutil import get_engine

    sql = (
        "select distinct ltrim(ansicode, '0') from intermediate.int_jurisdictions "
        "where jurisdiction_type in ('municipality', 'township', 'county') and funcstat in ('A','B','C','G') "
        "and nullif(ltrim(ansicode, '0'), '') is not null"
    )
    params = {}
    if states:
        sql += " and state_code = any(:states)"
        params["states"] = states
    with get_engine().connect() as conn:
        if (
            not refresh
            and conn.execute(text(f"select to_regclass('{TABLE}')")).scalar()
        ):
            # resume: skip places already read
            sql += f" and ltrim(ansicode, '0') not in (select gnis_id from {TABLE})"
        return sorted(r[0] for r in conn.execute(text(sql), params))


def articles_for(p: Polite, ids: list[str]) -> Iterator[tuple[str, str, str]]:
    """(gnis_id, qid, enwiki title) for each GNIS id that has an English article."""
    for i in range(0, len(ids), GNIS_BATCH):
        values = " ".join(f'"{g}"' for g in ids[i : i + GNIS_BATCH])
        q = (
            f"SELECT ?gnis ?item ?article WHERE {{ VALUES ?gnis {{ {values} }} ?item wdt:P590 ?gnis . "
            "?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> . }"
        )
        data = p.post(SPARQL, query=q, format="json").json()
        for b in data["results"]["bindings"]:
            title = urllib.parse.unquote(
                b["article"]["value"].rsplit("/wiki/", 1)[1]
            ).replace("_", " ")
            yield b["gnis"]["value"], b["item"]["value"].rsplit("/", 1)[1], title
        logger.info(
            "Wikidata: {:,}/{:,} GNIS ids looked up",
            min(i + GNIS_BATCH, len(ids)),
            len(ids),
        )


def wikitexts(p: Polite, titles: list[str]) -> dict[str, str]:
    """title -> wikitext for up to 50 titles (redirects followed; keys are the requested titles)."""
    r = p.get(
        WP_API,
        action="query",
        prop="revisions",
        rvprop="content",
        rvslots="main",
        format="json",
        formatversion="2",
        redirects="1",
        maxlag="5",
        titles="|".join(titles),
    ).json()
    q = r.get("query", {})
    back = {n["to"]: n["from"] for n in q.get("normalized", [])}
    for rd in q.get("redirects", []):
        back[rd["to"]] = back.get(rd["from"], rd["from"])
    out = {}
    for page in q.get("pages", []):
        revs = page.get("revisions") or []
        text = revs[0]["slots"]["main"]["content"] if revs else ""
        out[back.get(page["title"], page["title"])] = text
    return out


def upsert(conn, rows: list[dict]) -> int:
    from psycopg2.extras import execute_values

    if not rows:
        return 0
    cols = list(rows[0])
    sql = (
        f"insert into {TABLE} ({', '.join(cols)}) values %s on conflict (gnis_id, article_title) do update set "
        + ", ".join(
            f"{c} = excluded.{c}" for c in cols if c not in ("gnis_id", "article_title")
        )
    )
    with conn.cursor() as cur:
        execute_values(cur, sql, [tuple(r[c] for c in cols) for r in rows])
    conn.commit()
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--states", nargs="+")
    ap.add_argument(
        "--dry-run", action="store_true", help="fetch and parse, write nothing"
    )
    ap.add_argument(
        "--refresh", action="store_true", help="re-read places already loaded"
    )
    args = ap.parse_args(argv)
    load_dotenv(ROOT / ".env")
    from core_lib.http import honest_user_agent

    states = sorted(s.upper() for s in args.states) if args.states else all_states()
    p = Polite(httpx.Client(headers={"User-Agent": honest_user_agent()}, timeout=60))
    total = found = 0
    for (
        st
    ) in states:  # one state at a time, so a failure keeps the states already loaded
        t, f = load_state(p, st, args.refresh, args.dry_run)
        total += t
        found += f
    logger.success(
        "{:,} articles read, {:,} with an infobox website{}",
        total,
        found,
        " (dry run)" if args.dry_run else "",
    )
    return 0


def all_states() -> list[str]:
    from sqlalchemy import text

    from ingestion.pgutil import get_engine

    with get_engine().connect() as conn:
        return [
            r[0]
            for r in conn.execute(
                text(
                    "select distinct state_code from intermediate.int_jurisdictions where state_code is not null order by 1"
                )
            )
        ]


def load_state(p: Polite, state: str, refresh: bool, dry_run: bool) -> tuple[int, int]:
    ids = gnis_ids([state], refresh)
    arts = list(articles_for(p, ids))
    logger.info(
        "{}: {:,} places to read, {:,} with an English Wikipedia article",
        state,
        len(ids),
        len(arts),
    )
    conn = None
    if not dry_run and arts:
        from ingestion.pgutil import get_engine

        conn = get_engine().raw_connection()
        with conn.cursor() as cur:
            for stmt in DDL:
                cur.execute(stmt)
        conn.commit()
    found = total = 0
    try:
        for i in range(0, len(arts), TITLE_BATCH):
            chunk = arts[i : i + TITLE_BATCH]
            texts = wikitexts(p, [t for _, _, t in chunk])
            now = datetime.now(UTC)
            rows = []
            for gnis, qid, title in chunk:
                raw, url = parse_infobox_website(texts.get(title, ""))
                rows.append(
                    {
                        "gnis_id": gnis,
                        "wikidata_qid": qid,
                        "article_title": title,
                        "article_url": "https://en.wikipedia.org/wiki/"
                        + urllib.parse.quote(title.replace(" ", "_")),
                        "website_raw": raw,
                        "website_url": url,
                        "fetched_at": now,
                    }
                )
            found += sum(1 for r in rows if r["website_url"])
            total += len(rows)
            if conn is not None:
                upsert(conn, rows)
            if (i // TITLE_BATCH) % 20 == 19:
                logger.info(
                    "{}: {:,}/{:,} articles, {:,} with a website",
                    state,
                    total,
                    len(arts),
                    found,
                )
    finally:
        if conn is not None:
            conn.close()
    return total, found


if __name__ == "__main__":
    raise SystemExit(main())
