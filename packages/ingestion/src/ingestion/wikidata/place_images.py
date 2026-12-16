"""Each place's Wikimedia Commons photo, with its author and licence, into bronze (#2327).

The Wikidata downloader (``ingestion.wikidata.download``) already caches each place's page banner (P948) and main image
(P18) as Commons ``Special:FilePath`` links in ``data/cache/wikidata/<ST>/wikidata_enrichment_<type>.json``. This loader
picks one file per place (the banner first, then the main image), asks the Commons API for that file's author, licence,
licence URL, size and a 1600 px thumbnail, and lands one row per place in ``bronze.bronze_wikidata_place_image``.

Owner, 2026-12-07: nothing from Commons is dropped. Commons accepts only free licences and the public domain, so no
licence filter is needed; the author, licence and licence URL are stored because CC BY and CC BY-SA need a credit line,
and the credit shows on every photo. A file the Commons API doesn't have (for example a lead image hosted on English
Wikipedia, which may be non-free fair use) is left out.

Polite API use: identified as open-navigator, up to 50 files per request (the API's limit), one request at a time with
``--delay`` seconds between them (default 1), and a 403 or 429 stops the run.

    python -m ingestion.wikidata.place_images --states AL --dry-run
    python -m ingestion.wikidata.place_images --states AL GA
"""

from __future__ import annotations

import argparse
import json
import re
import time
import urllib.parse
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from html import unescape
from pathlib import Path
from typing import Any

from loguru import logger

API_URL = "https://commons.wikimedia.org/w/api.php"
THUMB_WIDTH = 1600
BATCH = 50
TABLE = "bronze.bronze_wikidata_place_image"
CACHE_DIR = Path("data/cache/wikidata")

DDL = f"""
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE TABLE IF NOT EXISTS {TABLE} (
    wikidata_id       text        NOT NULL,
    item_label        text,
    state_code        text,
    jurisdiction_type text,
    fips_code         text,
    gnis_id           text,
    source_property   text        NOT NULL CHECK (source_property IN ('P948', 'P18')),
    file_name         text        NOT NULL,
    image_url         text,
    commons_page_url  text,
    credit_author     text,
    license           text,
    license_url       text,
    width             integer,
    height            integer,
    fetched_at        timestamptz NOT NULL,
    PRIMARY KEY (wikidata_id)
)
"""

UPSERT_SQL = f"""
INSERT INTO {TABLE} (wikidata_id, item_label, state_code, jurisdiction_type, fips_code, gnis_id, source_property,
                     file_name, image_url, commons_page_url, credit_author, license, license_url, width, height,
                     fetched_at)
VALUES (%(wikidata_id)s, %(item_label)s, %(state_code)s, %(jurisdiction_type)s, %(fips_code)s, %(gnis_id)s,
        %(source_property)s, %(file_name)s, %(image_url)s, %(commons_page_url)s, %(credit_author)s, %(license)s,
        %(license_url)s, %(width)s, %(height)s, %(fetched_at)s)
ON CONFLICT (wikidata_id) DO UPDATE SET
    item_label = EXCLUDED.item_label, state_code = EXCLUDED.state_code,
    jurisdiction_type = EXCLUDED.jurisdiction_type, fips_code = EXCLUDED.fips_code, gnis_id = EXCLUDED.gnis_id,
    source_property = EXCLUDED.source_property, file_name = EXCLUDED.file_name, image_url = EXCLUDED.image_url,
    commons_page_url = EXCLUDED.commons_page_url, credit_author = EXCLUDED.credit_author, license = EXCLUDED.license,
    license_url = EXCLUDED.license_url, width = EXCLUDED.width, height = EXCLUDED.height,
    fetched_at = EXCLUDED.fetched_at
"""


@dataclass(frozen=True)
class PlaceFile:
    wikidata_id: str
    item_label: str | None
    state_code: str | None
    jurisdiction_type: str | None
    fips_code: str | None
    gnis_id: str | None
    source_property: str  # P948 (banner) or P18 (main image)
    file_name: str  # Commons file name with spaces, no "File:" prefix


@dataclass(frozen=True)
class FileInfo:
    image_url: str | None
    commons_page_url: str | None
    credit_author: str | None
    license: str | None
    license_url: str | None
    width: int | None
    height: int | None


def file_name_from_url(url: str | None) -> str | None:
    """``https://commons.wikimedia.org/wiki/Special:FilePath/Foo_bar%20x.jpg`` -> ``Foo bar x.jpg``."""
    if not url:
        return None
    tail = str(url).rsplit("/", 1)[-1]
    name = urllib.parse.unquote(tail).replace("_", " ").strip()
    name = re.sub(r"^(?:File|Image):", "", name, flags=re.IGNORECASE)
    return name or None


def pick_file(
    row: Mapping[str, Any],
    *,
    state_code: str | None = None,
    jurisdiction_type: str | None = None,
) -> PlaceFile | None:
    """The place's banner (P948) if it has one, else its main image (P18); None without either or a Wikidata id."""
    qid = str(row.get("wikidata_id") or "").strip()
    if not qid:
        return None
    for prop, key in (("P948", "page_banner_image"), ("P18", "official_image_url")):
        name = file_name_from_url(row.get(key))
        if name:
            return PlaceFile(
                wikidata_id=qid,
                item_label=row.get("item_label") or None,
                state_code=state_code,
                jurisdiction_type=jurisdiction_type,
                fips_code=row.get("fips_code") or None,
                gnis_id=row.get("gnis_id") or None,
                source_property=prop,
                file_name=name,
            )
    return None


def query_url(file_names: Sequence[str]) -> str:
    """The Commons API request for up to 50 files' url, size and extmetadata, with a THUMB_WIDTH thumbnail."""
    if len(file_names) > BATCH:
        raise ValueError(f"at most {BATCH} files per request")
    params = {
        "action": "query",
        "format": "json",
        "formatversion": "2",
        "prop": "imageinfo",
        "iiprop": "url|size|extmetadata",
        "iiurlwidth": str(THUMB_WIDTH),
        "iiextmetadatafilter": "Artist|Credit|LicenseShortName|LicenseUrl|UsageTerms",
        "titles": "|".join(f"File:{n}" for n in file_names),
    }
    return f"{API_URL}?{urllib.parse.urlencode(params)}"


def _plain(html_text: str | None) -> str | None:
    """Commons' Artist field is HTML (a link to the user page): keep the visible words only."""
    if not html_text:
        return None
    s = re.sub(r"<[^>]+>", " ", str(html_text))
    s = re.sub(r"\s+", " ", unescape(s)).strip()
    return s or None


def _meta(ext: Mapping[str, Any], key: str) -> str | None:
    v = ext.get(key)
    return _plain(v.get("value") if isinstance(v, Mapping) else v)


def parse_imageinfo(payload: Mapping[str, Any]) -> dict[str, FileInfo]:
    """File name (with spaces, no prefix) -> what Commons says about it. Missing files are left out."""
    query = payload.get("query") or {}
    renamed = {
        n.get("to"): n.get("from")
        for n in query.get("normalized") or []
        if isinstance(n, Mapping)
    }
    out: dict[str, FileInfo] = {}
    pages = query.get("pages") or []
    if isinstance(pages, Mapping):  # formatversion 1
        pages = list(pages.values())
    for page in pages:
        if page.get("missing") or page.get("invalid") or not page.get("imageinfo"):
            continue
        title = str(page.get("title") or "")
        asked = renamed.get(title, title)
        name = re.sub(r"^(?:File|Image):", "", asked).replace("_", " ").strip()
        info = page["imageinfo"][0]
        ext = info.get("extmetadata") or {}
        author = _meta(ext, "Artist") or _meta(ext, "Credit")
        out[name] = FileInfo(
            image_url=info.get("thumburl") or info.get("url"),
            commons_page_url=info.get("descriptionurl"),
            credit_author=author,
            license=_meta(ext, "LicenseShortName") or _meta(ext, "UsageTerms"),
            license_url=_meta(ext, "LicenseUrl"),
            width=int(info["width"]) if info.get("width") else None,
            height=int(info["height"]) if info.get("height") else None,
        )
    return out


def iter_cached_places(
    cache_dir: Path, states: Iterable[str] | None = None
) -> Iterator[PlaceFile]:
    """One PlaceFile per cached place with a banner or main image, across the states' cached enrichment files."""
    wanted = {s.upper() for s in states} if states else None
    for path in sorted(cache_dir.glob("*/wikidata_enrichment_*.json")):
        state = path.parent.name.upper()
        if wanted and state not in wanted:
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        jtype = payload.get("jurisdiction_type") or path.stem.removeprefix(
            "wikidata_enrichment_"
        )
        for row in payload.get("rows") or []:
            pf = pick_file(row, state_code=state, jurisdiction_type=jtype)
            if pf:
                yield pf


class Blocked(RuntimeError):
    """Commons answered 403 or 429: stop, never retry harder."""


def _get_json(url: str) -> Any:
    import urllib.error
    import urllib.request

    from core_lib.http.user_agent import USER_AGENT

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            raise Blocked(f"Commons answered {e.code}") from e
        raise


def resolve(
    places: Sequence[PlaceFile],
    *,
    get_json: Callable[[str], Any] = _get_json,
    delay: float = 1.0,
    sleep: Callable[[float], None] = time.sleep,
) -> list[tuple[PlaceFile, FileInfo]]:
    """Ask Commons about each place's file, 50 at a time, one request at a time. Places whose file Commons lacks are
    left out. A 403 or 429 (Blocked) propagates and ends the run."""
    out: list[tuple[PlaceFile, FileInfo]] = []
    names = list(dict.fromkeys(p.file_name for p in places))
    infos: dict[str, FileInfo] = {}
    for i in range(0, len(names), BATCH):
        if i:
            sleep(delay)
        infos.update(parse_imageinfo(get_json(query_url(names[i : i + BATCH]))))
    for p in places:
        info = infos.get(p.file_name)
        if info:
            out.append((p, info))
    return out


def upsert(
    conn: Any, pairs: Iterable[tuple[PlaceFile, FileInfo]], *, fetched_at: datetime
) -> int:
    n = 0
    with conn.cursor() as cur:
        cur.execute(DDL)
        for p, info in pairs:
            cur.execute(
                UPSERT_SQL, {**asdict(p), **asdict(info), "fetched_at": fetched_at}
            )
            n += 1
    conn.commit()
    return n


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument(
        "--states",
        nargs="+",
        help="only these states' cached results (default: every cached state)",
    )
    ap.add_argument("--cache-dir", default="", help=f"default: <repo>/{CACHE_DIR}")
    ap.add_argument(
        "--delay", type=float, default=1.0, help="seconds between Commons requests"
    )
    ap.add_argument(
        "--limit", type=int, default=0, help="most places this run (0 = all)"
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        help="list what would be asked; no request, no write",
    )
    args = ap.parse_args(argv)

    from core_lib.paths import repo_root

    cache = Path(args.cache_dir) if args.cache_dir else repo_root() / CACHE_DIR
    places = list(iter_cached_places(cache, args.states))
    if args.limit:
        places = places[: args.limit]
    banners = sum(1 for p in places if p.source_property == "P948")
    logger.info(
        "{:,} places with a Commons file ({:,} banners, {:,} main images)",
        len(places),
        banners,
        len(places) - banners,
    )
    if args.dry_run:
        return 0
    try:
        pairs = resolve(places, delay=args.delay)
    except Blocked as e:
        logger.error("{}: stopping, nothing retried", e)
        return 3
    logger.info("Commons has {:,} of the {:,} files", len(pairs), len(places))
    from ingestion.pgutil import get_engine

    conn = get_engine().raw_connection()
    try:
        n = upsert(conn, pairs, fetched_at=datetime.now(UTC))
    finally:
        conn.close()
    logger.success("{:,} rows -> {}", n, TABLE)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
