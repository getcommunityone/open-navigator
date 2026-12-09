"""Shared pieces for association directory readers (#2789): a polite fetcher and an exact Census GEOID resolver."""

from __future__ import annotations

import html as htmllib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
from loguru import logger

ROOT = Path(__file__).resolve().parents[5]
LEAGUE_DIR = ROOT / "data" / "cache" / "leagueofcities"
MIN_INTERVAL_S = 2.0
BOT_MARKERS = (
    "just a moment",
    "cf-challenge",
    "g-recaptcha",
    "hcaptcha",
    "verify you are human",
    "one moment, please",
)


class Refused(RuntimeError):
    """A 403, 429 or bot check: stop the source (AGENTS.md, Scraping)."""


class Polite:
    """One request at a time, at least 2 seconds apart, identified as open-navigator."""

    def __init__(self, client: httpx.Client | None = None):
        if client is None:
            from core_lib.http import honest_user_agent

            client = httpx.Client(
                headers={"User-Agent": honest_user_agent()},
                timeout=40,
                follow_redirects=True,
            )
        self.client = client
        self._last = 0.0

    def get(self, url: str) -> str:
        for attempt in range(3):
            wait = self._last + MIN_INTERVAL_S - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                resp = self.client.get(url)
            except (
                httpx.TransportError
            ) as exc:  # dropped connection or timeout: back off, then retry
                logger.warning(
                    "{}: {}; retrying in {}s",
                    url,
                    type(exc).__name__,
                    15 * (attempt + 1),
                )
                time.sleep(15 * (attempt + 1))
                continue
            finally:
                self._last = time.monotonic()
            if resp.status_code in (403, 429) or any(
                m in resp.text[:5000].lower() for m in BOT_MARKERS
            ):
                raise Refused(f"{url}: HTTP {resp.status_code} or bot check; stopping")
            resp.raise_for_status()
            return resp.text
        raise Refused(f"{url}: no response after 3 tries; stopping")


def text_of(fragment: str) -> str:
    return re.sub(
        r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment))
    ).strip()


def norm_name(name: str) -> str:
    """Comparison key: lower-case, no 'Town/City/Village of' prefix or type suffix, Mount/Saint as Mt/St, and no
    spaces or punctuation (so 'Mc Millan' = 'McMillan', 'Lagrange' = 'La Grange')."""
    s = htmllib.unescape(name or "").lower().strip()
    s = re.sub(r"^(town|city|village|vil|township)\.?\s+of\s+(the\s+)?", "", s)
    s = re.sub(r"\s+(town|city|village|township)$", "", s)
    s = re.sub(r"\bmount\b", "mt", s)
    s = re.sub(r"\bsaint\b", "st", s)
    return re.sub(r"[^a-z0-9]+", "", s)


def norm_county(name: str) -> str:
    return norm_name(
        re.sub(r"\s+county$", "", (name or "").strip(), flags=re.IGNORECASE)
    )


class GeoidIndex:
    """Exact lookups over active Census governments: (state, name) per kind, and county name -> 5-digit GEOID."""

    def __init__(self, rows: list[tuple[str, str, str, str | None]]):
        # rows: (jurisdiction_type, name, geoid, lsad) for one state, active only
        self.county: dict[str, str] = {}
        self.by_key: dict[tuple, list[str]] = {}
        for jtype, name, geoid, lsad in rows:
            if jtype == "county":
                self.county[norm_county(name)] = geoid
            else:
                self.by_key.setdefault((jtype, norm_name(name), lsad or ""), []).append(
                    geoid
                )
                self.by_key.setdefault((jtype, norm_name(name), "*"), []).append(geoid)

    @classmethod
    def load(cls, state_code: str) -> GeoidIndex:
        from sqlalchemy import text

        from ingestion.pgutil import get_engine

        sql = text(
            "select jurisdiction_type, name, geoid, lsad from intermediate.int_jurisdictions "
            "where state_code = :st and jurisdiction_type in ('county','municipality','township') "
            "and funcstat in ('A','B','C','G')"
        )
        with get_engine().connect() as conn:
            return cls([tuple(r) for r in conn.execute(sql, {"st": state_code})])

    def township_in_county(self, name: str, county: str) -> str | None:
        cg = self.county.get(norm_county(county))
        if not cg:
            return None
        hits = [
            g
            for g in self.by_key.get(("township", norm_name(name), "*"), [])
            if g.startswith(cg)
        ]
        return hits[0] if len(hits) == 1 else None

    def municipality(self, name: str, lsad: str) -> str | None:
        hits = self.by_key.get(("municipality", norm_name(name), lsad), [])
        return hits[0] if len(hits) == 1 else None


def write_cities(
    state: str, state_name: str, org: str, base_url: str, rows: list[dict]
) -> Path:
    out_dir = LEAGUE_DIR / state
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "cities.json"
    if out.exists():
        # keep every earlier file: never overwrite a backup
        n = 0
        while (
            backup := out_dir
            / f"cities.before-{datetime.now(UTC):%Y%m%d}{f'-{n}' if n else ''}.json"
        ).exists():
            n += 1
        out.rename(backup)
    out.write_text(
        json.dumps(
            {
                "state_usps": state,
                "state_name": state_name,
                "league_organization": org,
                "league_base_url": base_url,
                "extracted_at": datetime.now(UTC).isoformat(),
                "extraction_status": "ok",
                "cities": rows,
            },
            indent=1,
        )
    )
    logger.success(
        "{}: {:,} rows, {:,} with a website, {:,} with a Census GEOID -> {}",
        state,
        len(rows),
        sum(1 for r in rows if r.get("website")),
        sum(1 for r in rows if r.get("census_geoid")),
        out,
    )
    return out
