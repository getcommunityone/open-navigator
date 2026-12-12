"""The gazetteer for one meeting (#3264): governments of the meeting's state, the government's current roster, and the
named data center projects and companies. Fuzzy matching fixes the spelling Gemini guessed; the verbatim text stays."""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any

from loguru import logger

_TITLES = re.compile(
    r"^(?:mr|mrs|ms|dr|mayor|councilor|councilman|councilwoman|council member|councilmember|councilperson|commissioner|chairman|chairwoman|chair|"
    r"president|vice president|representative|senator|judge|sheriff|chief)\.?\s+",
    re.I,
)
_GEO_SUFFIX = re.compile(r"\s+(?:ccd|cdp|city|town|village|borough|county|township)$", re.I)
FUZZY_MIN = 0.88


def norm(text: str) -> str:
    """Lower-case, accent-free, punctuation-free form used to compare names."""
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", s.lower())).strip()


def strip_title(text: str) -> str:
    return _TITLES.sub("", text.strip())


@dataclass(frozen=True)
class Entry:
    text: str
    norm: str
    kind: str  # place | project | organization | official
    matched_id: str | None
    rank: int = 0  # higher wins when several entries share a name


@dataclass
class Gazetteer:
    """Entries bucketed by (token count, first letter) so a fuzzy lookup compares a handful of names."""

    exact: dict[str, Entry] = field(default_factory=dict)
    buckets: dict[tuple[int, str], list[Entry]] = field(default_factory=lambda: defaultdict(list))
    surnames: dict[str, list[Entry]] = field(default_factory=lambda: defaultdict(list))

    def add(self, entry: Entry) -> None:
        if not entry.norm:
            return
        cur = self.exact.get(entry.norm)
        if cur is not None and cur.rank >= entry.rank:
            return
        if cur is None:
            self.buckets[(len(entry.norm.split()), entry.norm[0])].append(entry)
            if entry.kind == "official":
                self.surnames[entry.norm.split()[-1]].append(entry)
        else:
            self.buckets[(len(entry.norm.split()), entry.norm[0])] = [
                e for e in self.buckets[(len(entry.norm.split()), entry.norm[0])] if e.norm != entry.norm
            ] + [entry]
        self.exact[entry.norm] = entry

    def __len__(self) -> int:
        return len(self.exact)

    def lookup(self, text: str, kinds: tuple[str, ...] | None = None) -> tuple[Entry, float] | None:
        """The best entry for a heard name: exact, else the closest spelling at or above FUZZY_MIN."""
        n = norm(text)
        if len(n) < 4:
            return None
        hit = self.exact.get(n)
        if hit and (kinds is None or hit.kind in kinds):
            return hit, 1.0
        best: tuple[Entry, float] | None = None
        for e in self.buckets.get((len(n.split()), n[0]), ()):
            if kinds is not None and e.kind not in kinds:
                continue
            if abs(len(e.norm) - len(n)) > 3:
                continue
            r = SequenceMatcher(None, n, e.norm).ratio()
            if r >= FUZZY_MIN and (best is None or r > best[1]):
                best = (e, r)
        return best

    def official_by_surname(self, text: str) -> Entry | None:
        """"Councilor Smith": a surname that belongs to exactly one roster official."""
        n = norm(strip_title(text))
        if " " in n:
            return None
        found = self.surnames.get(n, [])
        if not found and len(n) >= 5:  # a misheard surname ("Woodfen" for Woodfin)
            found = [e for s, es in self.surnames.items() for e in es if abs(len(s) - len(n)) <= 1
                     and SequenceMatcher(None, n, s).ratio() >= 0.85]
        return found[0] if len(found) == 1 else None


STATIC_PLACES = (
    "Alabama Georgia Florida Mississippi Tennessee Texas California Ohio Michigan Virginia Louisiana "
    "Arkansas Arizona Indiana Memphis Atlanta Nashville"
).split()


def build(conn: Any | None, state_code: str | None, jurisdiction_id: str | None) -> Gazetteer:
    """Build the gazetteer. ``conn`` is a psycopg2 connection to the warehouse, or None for the built-in lists only."""
    gz = Gazetteer()
    for p in STATIC_PLACES:
        gz.add(Entry(p, norm(p), "place", None, 0))
    if conn is None:
        return gz
    with conn.cursor() as cur:
        cur.execute(
            "select jurisdiction_id, name, jurisdiction_type, coalesce(population,0) "
            "from public.jurisdictions where jurisdiction_type = 'state' "
            "or (%(sc)s::text is not null and state_code = %(sc)s)",
            {"sc": state_code},
        )
        for jid, name, jtype, pop in cur.fetchall():
            base = _GEO_SUFFIX.sub("", name or "")
            rank = 1_000_000_000 if jtype == "state" else int(pop) + (10_000 if jtype in ("city", "town", "county") else 0)
            if jid == jurisdiction_id:
                rank += 2_000_000_000
            gz.add(Entry(base, norm(base), "place", jid, rank))
            if jtype == "county" and "county" not in norm(name or ""):
                gz.add(Entry(f"{base} County", norm(f"{base} County"), "place", jid, rank))
        if jurisdiction_id:
            cur.execute(
                "select person_id, full_name from public.person_government "
                "where jurisdiction_id = %s and is_current and full_name is not null",
                (jurisdiction_id,),
            )
            for pid, full in cur.fetchall():
                gz.add(Entry(full, norm(full), "official", pid, 1))
        cur.execute("select to_regclass('public.topic_project_term')")
        if cur.fetchone()[0] is not None:  # the #3256 seed, when it exists
            cur.execute("select term_key, term_text, term_kind from public.topic_project_term")
            for key, text, tkind in cur.fetchall():
                kind = "organization" if tkind in ("company", "organization") else "project"
                gz.add(Entry(text, norm(text), kind, key, 5))
        cur.execute("select project_id, project_name from public.data_center_project where project_name is not null")
        for pid, name in cur.fetchall():
            gz.add(Entry(name, norm(name), "project", pid, 5))
        cur.execute(
            "select distinct o.master_org_id, o.org_name from public.data_center_project_company c "
            "join public.mdm_organization o on o.master_org_id = c.master_org_id where o.org_name is not null"
        )
        for oid, name in cur.fetchall():
            gz.add(Entry(name, norm(name), "organization", oid, 5))
    logger.info("gazetteer {} / {}: {:,} names", state_code, jurisdiction_id, len(gz))
    return gz
