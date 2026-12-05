"""What a YouTube channel says about itself: which government it belongs to (#1854).

The wrong-town check reads video titles. When they are ambiguous ("Covington City
Council …"), the channel's own description and website usually settle it: "News
from the City of Covington, WA", covingtonwa.gov. This module turns that text into
jurisdiction evidence.

Signals, each with the verbatim text it came from:
  * a ``<place>, <state>`` phrase in the description ("City of Covington, WA",
    "Taos County, New Mexico"), resolved against the jurisdiction list by name and
    state (a "County" word picks the county);
  * a website host that equals a jurisdiction's ``website_url`` host;
  * a ``.gov`` host shaped ``<place><st>.gov`` / ``cityof<place>.gov``
    (covingtonwa.gov), resolved by compact name and state.

Pure functions: no network, no database. ``JurisdictionIndex`` is built by the
caller from ``intermediate.int_jurisdictions`` and ``gold.jurisdictions.website_url``.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from scrapers.discovery.channel_government_mismatch import STATE_NAMES

_CODE_BY_NAME = {v: k for k, v in STATE_NAMES.items()}
_STATE_ALT = "|".join(sorted((re.escape(n) for n in _CODE_BY_NAME), key=len, reverse=True))
# "<up to 5 words>, <State name or 2-letter code>"; the code must be upper case.
_PLACE_STATE_RE = re.compile(
    rf"((?:[A-Za-z][A-Za-z.'\-]*\s+){{0,5}}[A-Za-z][A-Za-z.'\-]*)\s*,\s*((?i:{_STATE_ALT})|[A-Z]{{2}})\b"
)
_LEAD_RE = re.compile(r"^.*\b(?:city|town|village|borough|township|county|parish)\s+of\s+", re.IGNORECASE)
# Words just before a "<place>, <state>" phrase that say the channel *belongs* to that
# government ("channel for the City of Chino, CA", "Official City of Dunedin, Florida").
# Without one, a phrase is only a mention ("a village in Sangamon County, Illinois",
# "a local newspaper in Evansville, Indiana") and cannot contradict the filing.
_OWNER_RE = re.compile(
    r"\b(?:city|town|village|borough|township|county|parish)\s+of\b|\bchannel\s+(?:for|of)\b|\bofficial\b"
    r"|\bgovernment\s+of\b|\bmedia\s+from\b|\bmeetings\s+of\b|\bnews\s+from\b|\bproduced\s+by\b",
    re.IGNORECASE,
)
_TYPE_SUFFIXES = ("county", "parish", "borough", "city", "town", "village", "township")
_GOV_PREFIXES = ("cityof", "townof", "villageof", "countyof", "boroughof", "townshipof", "co")
_GOV_SUFFIXES = ("county", "city", "town", "village", "township")


def _norm(text: str) -> str:
    text = re.sub(r"[^a-z' ]+", " ", (text or "").lower().replace("-", " ").replace(".", ""))
    return re.sub(r"\s+", " ", text).strip()


def _core(name: str) -> str:
    words = _norm(name).split()
    while words and words[-1] in _TYPE_SUFFIXES:
        words = words[:-1]
    if words[:2] in (["city", "of"], ["town", "of"], ["village", "of"], ["county", "of"]):
        words = words[2:]
    return " ".join(words)


def _host(url: str) -> str:
    try:
        host = urlparse(url if "://" in url else "https://" + url).hostname or ""
    except ValueError:
        return ""
    return host.lower().removeprefix("www.")


@dataclass
class JurisdictionIndex:
    """Lookups over the jurisdiction list (built once per scan)."""

    by_name_state: dict[tuple[str, str], list[tuple[str, str]]] = field(default_factory=lambda: defaultdict(list))
    by_compact_state: dict[tuple[str, str], list[tuple[str, str]]] = field(default_factory=lambda: defaultdict(list))
    by_host: dict[str, str] = field(default_factory=dict)
    info: dict[str, tuple[str, str, str]] = field(default_factory=dict)  # jid -> (name, type, state)

    @classmethod
    def build(
        cls,
        jurisdictions: Iterable[tuple[str, str, str, str]],
        websites: Iterable[tuple[str, str]] = (),
    ) -> JurisdictionIndex:
        """``jurisdictions``: (jid, name, type, state_code); ``websites``: (jid, website_url)."""
        idx = cls()
        for jid, name, jtype, state in jurisdictions:
            core = _core(name)
            if not core or not state:
                continue
            idx.info[jid] = (name, (jtype or "").lower(), state.upper())
            idx.by_name_state[(core, state.upper())].append((jid, (jtype or "").lower()))
            idx.by_compact_state[(core.replace(" ", "").replace("'", ""), state.upper())].append((jid, (jtype or "").lower()))
        hosts: dict[str, set[str]] = defaultdict(set)
        for jid, url in websites:
            h = _host(url or "")
            if h:
                hosts[h].add(jid)
        idx.by_host = {h: next(iter(j)) for h, j in hosts.items() if len(j) == 1}
        return idx


def _pick(cands: Sequence[tuple[str, str]], want_county: bool) -> str | None:
    """One jurisdiction id from same-name candidates, or None when ambiguous."""
    if want_county:
        pool = [j for j, t in cands if t == "county"]
    else:
        pool = [j for j, t in cands if t in ("municipality", "city", "town", "village")]
        if not pool:
            pool = [j for j, t in cands if t not in ("county", "school_district", "state")]
    return pool[0] if len(pool) == 1 else None


def description_signals(description: str, idx: JurisdictionIndex) -> list[dict[str, Any]]:
    """``<place>, <state>`` phrases in the description, resolved where possible."""
    out: list[dict[str, Any]] = []
    for m in _PLACE_STATE_RE.finditer(description or ""):
        raw_place, raw_state = m.group(1), m.group(2)
        state = raw_state.upper() if len(raw_state) == 2 else _CODE_BY_NAME.get(raw_state.lower(), "")
        if state not in STATE_NAMES:
            continue
        lead = _LEAD_RE.match(raw_place)
        place = _LEAD_RE.sub("", raw_place).strip()
        words = _norm(place).split()
        want_county = (bool(words) and words[-1] in ("county", "parish")) or bool(
            lead and re.search(r"\b(?:county|parish)\s+of\s+$", lead.group(0), re.IGNORECASE)
        )
        before = (description or "")[max(0, m.start() - 40) : m.start()] + raw_place
        owner = bool(_OWNER_RE.search(before))
        jid = None
        # Longest trailing run of words that names a jurisdiction in that state.
        for start in range(len(words)):
            cands = idx.by_name_state.get((_core(" ".join(words[start:])), state))
            if cands:
                jid = _pick(cands, want_county)
                break
        out.append(
            {"source": "description", "evidence": m.group(0).strip(), "state_code": state, "jurisdiction_id": jid, "owner": owner}
        )
    return out


def _gov_stems(base: str) -> list[tuple[str, bool]]:
    """Candidate place stems for a .gov label, plain name first.

    'covington' stays 'covington' (not 'co' + 'vington'); 'cityofchino' -> 'chino';
    'catawbacounty' -> ('catawba', county).
    """
    out: list[tuple[str, bool]] = [(base, False)]
    for p in _GOV_PREFIXES:
        if base.startswith(p) and len(base) > len(p) + 2:
            out.append((base[len(p):], p.startswith("county") or p == "co"))
    for stem, county in list(out):
        for suf in _GOV_SUFFIXES:
            if stem.endswith(suf) and len(stem) > len(suf) + 2:
                out.append((stem[: -len(suf)], county or suf == "county"))
    return out


def host_signals(urls: Iterable[str], idx: JurisdictionIndex) -> list[dict[str, Any]]:
    """Website hosts that identify a jurisdiction."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for url in urls:
        host = _host(url)
        if not host or host in seen or host.endswith(("youtube.com", "youtu.be", "facebook.com", "twitter.com", "x.com", "instagram.com")):
            continue
        seen.add(host)
        jid = idx.by_host.get(host)
        if jid:
            out.append({"source": "website", "evidence": host, "state_code": idx.info[jid][2], "jurisdiction_id": jid, "owner": True})
            continue
        if not host.endswith(".gov"):
            continue
        label = host.split(".")[-2]
        for code in STATE_NAMES:
            st = code.lower()
            if not label.endswith(st) or len(label) <= len(st) + 2:
                continue
            base = label[: -len(st)]
            for stem, want_county in _gov_stems(base):
                cands = idx.by_compact_state.get((stem, code))
                pick = _pick(cands, want_county) if cands else None
                if pick:
                    out.append({"source": "website", "evidence": host, "state_code": code, "jurisdiction_id": pick, "owner": True})
                    break
            else:
                continue
            break
    return out


def _host_names_place(host: str, compact: str, state: str) -> bool:
    """'boston.gov' names Boston MA; 'pasadenatx.gov' does not name Pasadena CA."""
    label = host.split(".")[0].replace("-", "")
    if compact not in label:
        return False
    rest = label.replace(compact, "", 1)
    for p in _GOV_PREFIXES + _GOV_SUFFIXES:
        rest = rest.removeprefix(p).removesuffix(p)
    return not (len(rest) == 2 and rest.upper() in STATE_NAMES and rest.upper() != state)


def channel_says(
    description: str | None,
    links: Iterable[Any] | None,
    *,
    jurisdiction_id: str,
    idx: JurisdictionIndex,
) -> dict[str, Any]:
    """Compare the channel's own words with the jurisdiction it is filed under.

    Returns ``{"status": "agrees" | "disagrees" | "silent", "jurisdiction_id": <suggested
    or None>, "evidence": [<verbatim snippets>]}``. A suggestion is given only when
    every resolved signal points to the same other jurisdiction.
    """
    urls: list[str] = []
    for link in links or []:
        if isinstance(link, dict):
            urls.append(str(link.get("url") or ""))
        elif isinstance(link, str):
            urls.append(link)
    urls += re.findall(r"(?:https?://)?(?:www\.)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.gov\b", (description or "").lower())
    signals = description_signals(description or "", idx) + host_signals(urls, idx)
    if not signals:
        return {"status": "silent", "jurisdiction_id": None, "evidence": []}
    filed = idx.info.get(jurisdiction_id)
    filed_state = filed[2] if filed else ""
    evidence = [s["evidence"] for s in signals]
    if any(s["jurisdiction_id"] == jurisdiction_id for s in signals):
        return {"status": "agrees", "jurisdiction_id": None, "evidence": evidence}
    # A website whose name carries the filed place (boston.gov for Boston, even when
    # the jurisdiction list gives that host to Suffolk County) agrees with the filing.
    filed_compact = _core(filed[0]).replace(" ", "").replace("'", "") if filed else ""
    if len(filed_compact) >= 4 and any(
        s["source"] == "website" and _host_names_place(s["evidence"], filed_compact, filed_state) for s in signals
    ):
        return {"status": "agrees", "jurisdiction_id": None, "evidence": evidence}
    owned = [s for s in signals if s.get("owner")]
    if not owned:
        # Only mentions ("located in Runnels County, Texas"): not a contradiction.
        return {"status": "silent", "jurisdiction_id": None, "evidence": evidence}
    evidence = [s["evidence"] for s in owned]
    resolved = {s["jurisdiction_id"] for s in owned if s["jurisdiction_id"]}
    states = {s["state_code"] for s in owned}
    if not resolved and states == {filed_state}:
        # Names a place in the right state that we could not resolve: no contradiction.
        return {"status": "silent", "jurisdiction_id": None, "evidence": evidence}
    suggestion = next(iter(resolved)) if len(resolved) == 1 else None
    return {"status": "disagrees", "jurisdiction_id": suggestion, "evidence": evidence}
