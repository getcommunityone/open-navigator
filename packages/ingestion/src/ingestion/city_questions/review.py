"""Review the replies readers send in from "Ask the city" (#4060).

A reply comes from someone we can't identify, so nothing in it is shown until it is checked. A figure is confirmed only
when (a) a page on the place's own government site shows it, read here, or (b) the owner decides it. A reply reaches the
owner only through a failed check or an ``owner`` verdict, so no single step can skip the page check. Confirmed figures land in ``bronze.bronze_place_license_count``, which ``place_law_area`` reads next to the seed
``place_license_count``.

Two databases: ``site`` holds the replies (the API's own database) and ``warehouse`` holds the counts. On this machine
they are the same one unless ``CITY_REPLY_DATABASE_URL`` is set. Nothing is deleted. Design:
``web_docs/docs/development/ask-the-city.md``.
"""

from __future__ import annotations

import html
import ipaddress
import os
import re
import uuid
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import date
from typing import Any
from urllib.parse import urljoin, urlsplit

import psycopg2
import psycopg2.extras

USER_AGENT = "open-navigator (https://www.communityone.com)"
VERDICTS = ("confirmed", "rejected", "owner")
#: Statuses still waiting for someone.
OPEN = ("pending", "owner")
MAX_PAGE_BYTES = 3_000_000
MAX_REDIRECTS = 3
#: A figure counts only this close (in characters) to words about rentals in use.
NEAR = 200
_RENTAL = re.compile(r"short[- ]term rental|\bSTRs?\b", re.IGNORECASE)
_IN_USE = re.compile(r"\b(active|issued|current|currently|in use|licensed)\b", re.IGNORECASE)
#: Longest reply or link handed to the model.
MAX_SHOWN = 2000

DDL = """
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS bronze.bronze_place_license_count (
    jurisdiction_id text NOT NULL,
    topic_slug text NOT NULL,
    area_kind text NOT NULL,
    counted_on date NOT NULL,
    license_count integer NOT NULL CHECK (license_count >= 0),
    what_counted text NOT NULL,
    source_url text NOT NULL,
    source_note text NOT NULL,
    city_question_reply_id uuid NOT NULL,
    confirmed_by text NOT NULL CHECK (confirmed_by IN ('page_check', 'owner')),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (jurisdiction_id, topic_slug, area_kind, counted_on)
);
"""

QUEUE_SQL = """
    SELECT city_question_reply_id::text AS reply_id, jurisdiction_id, topic_slug, question_key, reply_text, source_url,
           replied_on, status, created_at::date AS received_on
    FROM city_question_reply WHERE status = ANY(%s) ORDER BY created_at LIMIT %s
"""
PLACE_SQL = "SELECT name, state_code, website_url FROM jurisdictions WHERE jurisdiction_id = %s"
#: The page we copied the topic office's address from: the place's own, read by us, and sometimes a newer domain.
OFFICE_SQL = "SELECT source_url FROM place_topic_contact WHERE jurisdiction_id = %s AND topic_slug = %s"
HELD_SQL = """
    SELECT area_kind, counted_on, license_count, city_question_reply_id::text AS reply_id
    FROM bronze.bronze_place_license_count WHERE jurisdiction_id = %s AND topic_slug = %s
"""
CAPS_SQL = """
    SELECT DISTINCT area_kind, area_label, license_cap, license_cap_scope, license_count
    FROM place_law_area WHERE jurisdiction_id = %s AND topic_slug = %s AND license_cap IS NOT NULL
"""
INSERT_SQL = """
    INSERT INTO bronze.bronze_place_license_count
        (jurisdiction_id, topic_slug, area_kind, counted_on, license_count, what_counted, source_url, source_note,
         city_question_reply_id, confirmed_by)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON CONFLICT DO NOTHING
"""


class ReviewError(ValueError):
    """A verdict that can't be recorded, in words for the person reading the chat."""


@contextmanager
def connections() -> Iterator[tuple[Any, Any]]:
    """(site, warehouse), each committed only when the whole review step worked."""
    warehouse_url = os.environ.get("OPEN_NAVIGATOR_DATABASE_URL")
    if not warehouse_url:
        raise ReviewError("OPEN_NAVIGATOR_DATABASE_URL is not set")
    site_url = os.environ.get("CITY_REPLY_DATABASE_URL") or warehouse_url
    warehouse = psycopg2.connect(warehouse_url)
    site = warehouse
    try:
        if site_url != warehouse_url:
            site = psycopg2.connect(site_url)
        yield site, warehouse
        # The counts first: a reply marked confirmed with no count behind it would never be looked at again.
        warehouse.commit()
        if site is not warehouse:
            site.commit()
    finally:
        warehouse.close()
        if site is not warehouse:
            site.close()


def ensure_tables(warehouse: Any) -> None:
    with warehouse.cursor() as cur:
        cur.execute(DDL)


def _all(conn: Any, sql: str, args: Sequence[Any]) -> list[dict[str, Any]]:
    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
        cur.execute(sql, args)
        return [dict(r) for r in cur.fetchall()]


def _iso(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in row.items()}


def queue(site: Any, warehouse: Any, *, limit: int = 20) -> dict[str, Any]:
    """Replies waiting, oldest first, each with its place and the caps the question was about."""
    items = []
    for r in _all(site, QUEUE_SQL, (list(OPEN), limit)):
        place = _all(warehouse, PLACE_SQL, (r["jurisdiction_id"],))
        caps = _all(warehouse, CAPS_SQL, (r["jurisdiction_id"], r["topic_slug"]))
        # Anyone can send a reply: it is marked as a stranger's words, and cut to a length no one needs to exceed.
        r["reply_text_from_a_stranger"] = r.pop("reply_text")[:MAX_SHOWN]
        items.append({**_iso(r), "place": place[0] if place else None, "caps": caps})
    return {"waiting": len(items), "replies": items}


def own_host(url: str, website_url: str | None) -> bool:
    """Whether ``url`` is on the place's own website: the same host, or one under it ("www." aside)."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    own = (urlsplit(website_url or "").hostname or "").lower().removeprefix("www.")
    if not host or "." not in own or parts.scheme not in ("http", "https") or parts.username or parts.port:
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        return host == own or host.endswith("." + own)


def on_own_site(url: str, sites: Sequence[str | None]) -> bool:
    return any(own_host(url, s) for s in sites)


def government_sites(website_url: str | None, office_pages: Sequence[str]) -> list[str]:
    """The sites whose pages may confirm a figure: the place's website when it is on a government domain, and the site
    of an office page we read ourselves. A website on a shared host (a Facebook or Google Sites page) never counts,
    because anyone can publish there."""
    host = (urlsplit(website_url or "").hostname or "").lower()
    own = [website_url] if website_url and host.endswith((".gov", ".us")) else []
    return [*own, *office_pages]


def page_text(url: str, sites: Sequence[str], client: Any) -> str:
    """The page's words. A redirect off the place's own site, a refusal or a file that isn't a web page is an error."""
    for _ in range(MAX_REDIRECTS + 1):
        if not on_own_site(url, sites):
            raise ReviewError("the link is not on a government site we hold for this place")
        with client.stream("GET", url, headers={"User-Agent": USER_AGENT}, follow_redirects=False, timeout=20) as r:
            if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                url = urljoin(url, r.headers["location"])
                continue
            if r.status_code != 200:
                raise ReviewError(f"the page answered {r.status_code}")
            if "html" not in r.headers.get("content-type", ""):
                raise ReviewError("the link is not a web page we can read")
            body = b""
            for chunk in r.iter_bytes(65_536):
                body += chunk
                if len(body) > MAX_PAGE_BYTES:
                    raise ReviewError("the page is too large to read")
        words = re.sub(r"(?is)<(script|style)\b.*?</\1\s*>", " ", body.decode("utf-8", "replace"))
        return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", words)))
    raise ReviewError("the page redirects too many times")


def shows(text: str, n: int) -> bool:
    """The figure stands as its own number (87 is not found in 1,087 or 87.5), with words about short-term rentals and
    words saying it counts ones in use now, all close together."""
    for f in {str(n), f"{n:,}"}:
        for m in re.finditer(rf"(?<![\d.,$]){re.escape(f)}(?![\d%]|[.,]\d)", text):
            near = text[max(0, m.start() - NEAR) : m.end() + NEAR]
            if _RENTAL.search(near) and _IN_USE.search(near):
                return True
    return False


def _figures(raw: Sequence[Mapping[str, Any]], caps: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """The figures, checked: an area this place has a cap for (or the whole place), a whole number and a past date."""
    if not raw:
        raise ReviewError("a confirmed reply needs at least one figure")
    labels = {c["area_kind"]: c["license_cap_scope"] for c in caps}
    out = []
    for f in raw:
        kind, n = f.get("area_kind"), f.get("license_count")
        if not isinstance(kind, str) or (kind != "everywhere" and kind not in labels):
            raise ReviewError(f"area_kind {kind!r} has no cap here; use everywhere or one of {sorted(labels)}")
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise ReviewError("license_count must be a whole number")
        try:
            on = date.fromisoformat(str(f.get("counted_on")))
        except ValueError:
            raise ReviewError("counted_on must be a date like 2026-12-16") from None
        if on > date.today():
            raise ReviewError("counted_on is in the future")
        what = str(f.get("what_counted") or "").strip()
        if kind == "everywhere" and not what:
            raise ReviewError("say what an everywhere count counts, such as 'active short-term rentals'")
        out.append({"area_kind": kind, "license_count": n, "counted_on": on, "what_counted": what or labels[kind]})
    return out


def record(
    site: Any,
    warehouse: Any,
    reply_id: str,
    verdict: str,
    *,
    reason: str,
    figures: Sequence[Mapping[str, Any]] = (),
    owner_said: bool = False,
    client: Any = None,
) -> dict[str, Any]:
    """Record one verdict. ``confirmed`` without the owner reads the reply's link and needs every figure on it; when
    that fails the reply goes to the owner instead. ``owner_said`` works only on a reply already with the owner. A reply
    already confirmed or rejected is left as it is."""
    if verdict not in VERDICTS:
        raise ReviewError(f"verdict must be one of {', '.join(VERDICTS)}")
    if not reason.strip():
        raise ReviewError("give a reason")
    try:
        reply_id = str(uuid.UUID(reply_id))
    except ValueError:
        raise ReviewError("no reply has that id") from None
    found = _all(
        site,
        "SELECT jurisdiction_id, topic_slug, source_url, status FROM city_question_reply "
        "WHERE city_question_reply_id = %s::uuid FOR UPDATE",
        (reply_id,),
    )
    if not found:
        raise ReviewError("no reply has that id")
    reply = found[0]
    if reply["status"] not in OPEN:
        raise ReviewError(f"this reply is already {reply['status']}")
    if reply["status"] == "owner" and not owner_said:
        raise ReviewError("this reply is waiting for the owner's answer")
    if owner_said and reply["status"] != "owner":
        raise ReviewError("the owner decides only replies already sent to them; record it without the owner first")

    jid, topic, url = reply["jurisdiction_id"], reply["topic_slug"], reply["source_url"]
    landed, kept = 0, []
    by = "owner" if owner_said else "agent"
    if verdict == "confirmed":
        caps = _all(warehouse, CAPS_SQL, (jid, topic))
        good = _figures(figures, caps)
        place = _all(warehouse, PLACE_SQL, (jid,))
        website = place[0]["website_url"] if place else None
        sites = government_sites(website, [o["source_url"] for o in _all(warehouse, OFFICE_SQL, (jid, topic))])
        held = {(h["area_kind"], h["counted_on"]): h for h in _all(warehouse, HELD_SQL, (jid, topic))}
        # A run that stored the counts but not the verdict: the same reply and figures need no second check.
        mine = all((h := held.get((f["area_kind"], f["counted_on"]))) and h["reply_id"] == reply_id and h["license_count"] == f["license_count"] for f in good)
        clash = [f for f in good if (h := held.get((f["area_kind"], f["counted_on"]))) and h["license_count"] != f["license_count"]]
        if clash and owner_said:
            raise ReviewError("we already hold a different count for that area and date; use the date of the newer count")
        if not owner_said and not mine:
            try:
                if clash:
                    raise ReviewError("we already hold a different count for that area and date")
                if {f["license_count"] for f in good} & {c["license_cap"] for c in caps}:
                    raise ReviewError("a figure equals a cap, so the page may be showing the limit and not the count")
                if not url:
                    raise ReviewError("the reply has no link to check")
                text = page_text(url, sites, client or _client())
                missing = [f["license_count"] for f in good if not shows(text, f["license_count"])]
                if missing:
                    raise ReviewError(f"the page does not show {', '.join(map(str, missing))}")
            except Exception as e:  # noqa: BLE001 - any failed check means the owner decides
                why = str(e) if isinstance(e, ReviewError) else f"the page could not be read ({type(e).__name__})"
                _set_status(site, reply_id, "owner", "page_check", f"{reason.strip()} ({why})")
                return {"reply_id": reply_id, "status": "owner", "why": why, "counts_recorded": 0}
        source = url if url and on_own_site(url, sites) else website
        if not source:
            raise ReviewError("we hold no website for this place to cite; add one first")
        by = "owner" if owner_said else "page_check"  # the page was read and shows every figure
        note = "The city's reply to a reader, confirmed by the owner" if owner_said else "Shown on the government's own page"
        with warehouse.cursor() as cur:
            for f in good:
                cur.execute(INSERT_SQL, (jid, topic, f["area_kind"], f["counted_on"], f["license_count"], f["what_counted"], source, note, reply_id, by))
                landed += cur.rowcount
                if not cur.rowcount:
                    kept.append(f"{f['area_kind']} {f['counted_on']}")
    _set_status(site, reply_id, verdict, by, reason.strip())
    out: dict[str, Any] = {"reply_id": reply_id, "status": verdict, "counts_recorded": landed}
    if kept:
        out["already_held"] = kept
    if landed:
        out["next"] = "Build place_law_area with hosting.dbt_guard to show it."
    return out


def _set_status(site: Any, reply_id: str, status: str, by: str, reason: str) -> None:
    with site.cursor() as cur:
        cur.execute(
            "UPDATE city_question_reply SET status = %s, reviewed_by = %s, review_reason = %s, reviewed_at = now() "
            "WHERE city_question_reply_id = %s::uuid",
            (status, by, reason, reply_id),
        )


def _client() -> Any:
    import httpx

    return httpx.Client()


def report(site: Any, warehouse: Any) -> dict[str, Any]:
    """Asks, replies and confirmed counts by place. Opened questions, not emails known to be sent."""
    rows = _all(
        site,
        """
        SELECT jurisdiction_id, sum(asks)::int AS asks, sum(replies)::int AS replies, sum(waiting)::int AS waiting
        FROM (
            SELECT jurisdiction_id, ask_count AS asks, 0 AS replies, 0 AS waiting FROM city_question_ask
            UNION ALL
            SELECT jurisdiction_id, 0, 1, (status = ANY(%s))::int FROM city_question_reply
        ) u GROUP BY 1 ORDER BY 2 DESC, 1
        """,
        (list(OPEN),),
    )
    counts = _all(warehouse, "SELECT jurisdiction_id, count(*)::int AS n FROM bronze.bronze_place_license_count GROUP BY 1", ())
    held = {c["jurisdiction_id"]: c["n"] for c in counts}
    places = [{**r, "confirmed_counts": held.get(r["jurisdiction_id"], 0)} for r in rows]
    return {
        "totals": {k: sum(p[k] for p in places) for k in ("asks", "replies", "waiting", "confirmed_counts")},
        "places": places,
    }
