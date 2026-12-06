"""Build the data-center ballot-measure and community-action dbt seeds (#2146, #2136).

    python -m ingestion.data_centers.build_action_seeds                 # both, written to dbt_project/seeds
    python -m ingestion.data_centers.build_action_seeds --only tracker  # or: ballot
    python -m ingestion.data_centers.build_action_seeds --dry-run       # counts only

Inputs are files the owner supplied, kept under ``data/cache`` (never fetched here):

* ``ballot_measures/ballotpedia_data_center_measures_2026.tsv``: Ballotpedia's list of 2026 local data center
  ballot measures (56 rows). Written to the seed ``ballot_measure_data_center_seed`` together with the 16 proposals
  that did not make the ballot (status ``did_not_qualify``).
* ``data_center_tracker/datacentertracker_org_2026-07-30.csv``: datacentertracker.org's community-action list
  (CC BY 4.0). Written to the seeds ``data_center_community_action_seed`` (one row per action) and
  ``data_center_community_action_source_seed`` (one row per cited URL).

Both datasets must be cited wherever they appear: every row carries ``source_dataset``, ``citation_url`` and
``license`` (the tracker) or ``source_dataset`` and ``source_url`` (Ballotpedia).

Privacy (AGENTS.md): a private resident, organizer, plaintiff or landowner named in the tracker's free text is
shortened to "First L." (``PRIVATE_NAMES``, a reviewed list). Officials, candidates, executives speaking for a
company and organizations stay as named.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import re
from pathlib import Path
from urllib.parse import urlparse

from loguru import logger

REPO = Path(__file__).resolve().parents[5]
BALLOT_IN = REPO / "data/cache/ballot_measures/ballotpedia_data_center_measures_2026.tsv"
TRACKER_IN = REPO / "data/cache/data_center_tracker/datacentertracker_org_2026-07-30.csv"
SEEDS = REPO / "dbt_project/seeds"

BALLOT_URL = "https://ballotpedia.org/Data_center-related_ballot_measures,_2026"
TRACKER_URL = "https://datacentertracker.org/"
TRACKER_LICENSE = "CC BY 4.0"

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming", "US": "United States",
}

# Proposals Ballotpedia lists as not having made the 2026 ballot (#2146). (state, jurisdiction, title, reason)
_NO_REASON = "Proposed measure did not make the 2026 ballot; the reason is not yet confirmed from a primary source."
DID_NOT_QUALIFY = [
    ("AZ", "Marana", "Proposed data center measure", _NO_REASON),
    ("KS", "Edgerton", "Proposed data center measure", _NO_REASON),
    ("MD", "Frederick County", "Proposed data center measure", _NO_REASON),
    ("MI", "Mason", "Proposed data center measure", _NO_REASON),
    ("MO", "Independence", "Proposed data center measure", _NO_REASON),
    ("MO", "Joplin", "Proposed data center referendum",
     "Referendum petition fell short of the signatures needed by its deadline."),
    ("MT", "Butte-Silver Bow", "Proposed data center measure", _NO_REASON),
    ("MT", "Yellowstone County", "Proposed data center initiative", _NO_REASON),
    ("NY", "Massena", "Proposed data center measure", _NO_REASON),
    ("NV", "Boulder City", "Proposed data center initiative", _NO_REASON),
    ("OK", "Claremore", "Proposed data center measure", _NO_REASON),
    ("TX", "Lubbock", "Proposed data center measure", _NO_REASON),
    ("TX", "Taylor", "Proposed data center measure", _NO_REASON),
    ("UT", "Box Elder County", "Proposed data center measure", _NO_REASON),
    ("WY", "Cheyenne", "Proposed data center measure", _NO_REASON),
    ("OH", "Ohio (statewide)", "Proposed statewide data center measure", _NO_REASON),
]

# Private people (residents, organizers, plaintiffs, landowners, founders of local groups) named in the tracker's
# text. Reviewed by hand against every capitalised name in opposition_groups and summary; officials, candidates,
# company executives and staff of organizations speaking in role are deliberately absent.
PRIVATE_NAMES = [
    "Carrie D'Anna", "Cassia Core", "Deborah Gondek", "Bob Cicci", "Katie Klein-Cicci", "Gary Bailey",
    "Gage Bailey", "Lauren Baker", "Jasmine Butt", "Madelyn Greene", "David Butler", "Kathryn Haushalter",
    "Ida Huddleston", "Delsia Bare", "Teri Cunningham", "Richard Davis", "Phyllis Elizabeth Wall",
    "Thomas White", "Jessica Sharp", "Logan Sharp", "Samantha Scarlata", "Amanda Kendall", "Cyndie Roberson",
    "Christine Le Jeune", "Christine Truee Wilhelm", "Elizabeth VanCamp", "Kathy Wells", "Jake Tison",
    "Luis Olmedo", "Sarah Mooradian", "Tammie Bruneau", "Mary Blakemore", "Michael Craft", "Barry Blankenship",
    "Melinda Zemper", "Andy Kegley", "Jay Vehige", "Cynthia Crouse", "Richard Summers", "Brandy Johnson",
    "Pamela Oldham", "Jim Mahoney", "Shannon Samsa", "Jordan Harmon", "Mackenzie Roberts", "Miles Crosby",
    "Jennifer Singleton", "Mark Linde", "Duane Yamamoto", "David Couch", "Teresa Earnhardt", "Layne Thornton",
    "Chris Kohnle", "Gary Pinkston", "Frank Heindel", "Derrick Pacheco", "Taylor Frazier McCollum",
    "Patti Plough", "Barbara Britton",
]
# Phrases where two people share one surname; replaced before the single names above.
PRIVATE_PHRASES = {
    "Gary and Pamela Oldham": "Gary and Pamela O.",
    "Kim & Jim Mahoney": "Kim & Jim M.",
}
# A private person later mentioned by surname alone in the same text.
SURNAME_ONLY = {
    "Haushalter": "Kathryn H.", "Roberson": "Cyndie R.", "Yamamoto": "Duane Y.", "Thornton": "Layne T.",
    "Pacheco": "Derrick P.", "Le Jeune": "Christine L.", "Mahoney family": "M. family",
}


def first_l(name: str) -> str:
    """"Jane Q. Doe" -> "Jane D." (first word, initial of the last)."""
    words = name.split()
    return f"{words[0]} {words[-1].lstrip(chr(39))[0].upper()}."


def shorten(text: str, counter: dict[str, int] | None = None) -> str:
    """``text`` with every private name shortened; ``counter`` collects how often each name was changed."""
    for full, short in PRIVATE_PHRASES.items():
        n = text.count(full)
        if n:
            text = text.replace(full, short)
            if counter is not None:
                counter[full] = counter.get(full, 0) + n
    for full in sorted(PRIVATE_NAMES, key=len, reverse=True):
        n = len(re.findall(rf"(?<![\w]){re.escape(full)}(?![\w])", text))
        if n:
            text = re.sub(rf"(?<![\w]){re.escape(full)}(?![\w])", first_l(full), text)
            if counter is not None:
                counter[full] = counter.get(full, 0) + n
    for sur, short in SURNAME_ONLY.items():
        pat = rf"(?<![\w]){re.escape(sur)}(?![\w])"
        n = len(re.findall(pat, text))
        if n:
            text = re.sub(pat, short, text)
            if counter is not None:
                counter[sur] = counter.get(sur, 0) + n
    return text


# --- sources ------------------------------------------------------------------------------------------------
_LEG_HOST = re.compile(r"(^|\.)(legislature|legis|leg|senate|house|assembly|capitol|ncleg|ilga|azleg)(\.|$)|legislature")


def domain_of(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def is_government(domain: str) -> bool:
    """A .gov or .us host, or a state legislature's own site."""
    if domain.endswith((".gov", ".us", ".mil")):
        return True
    return bool(_LEG_HOST.search(domain)) and "legiscan" not in domain


def split_sources(raw: str) -> list[str]:
    out: list[str] = []
    for tok in (raw or "").split(";"):
        tok = tok.strip()
        if not tok or "[object Object]" in tok or not tok.lower().startswith("http"):
            continue
        if tok not in out:
            out.append(tok)
    return out


def action_key(date: str, jurisdiction: str, state: str, objective: str) -> str:
    return hashlib.md5(f"{date}|{jurisdiction}|{state}|{objective}".encode()).hexdigest()


# --- builders -----------------------------------------------------------------------------------------------
BALLOT_COLUMNS = [
    "measure_key", "state_code", "state", "jurisdiction_name", "election_date", "measure_title", "measure_type",
    "policy", "yes_votes", "no_votes", "status", "winning_side", "status_reason", "source_dataset", "source_url",
    "primary_source_url",
]


def build_ballot(path: Path = BALLOT_IN) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            sc = r["state"].strip()
            rows.append({
                "measure_key": "|".join([sc, r["jurisdiction"].strip(), r["election_date"].strip(), r["measure"].strip()]),
                "state_code": sc, "state": STATES[sc], "jurisdiction_name": r["jurisdiction"].strip(),
                "election_date": r["election_date"].strip(), "measure_title": r["measure"].strip(),
                "measure_type": r["type"].strip().lower(), "policy": r["policy"].strip(),
                "yes_votes": r["yes"].replace(",", "").strip(), "no_votes": r["no"].replace(",", "").strip(),
                "status": r["status"].strip().lower(), "winning_side": r["winning_side"].strip().lower(),
                "status_reason": "", "source_dataset": "Ballotpedia", "source_url": BALLOT_URL,
                "primary_source_url": "",
            })
    for sc, name, title, reason in DID_NOT_QUALIFY:
        rows.append({
            "measure_key": "|".join([sc, name, "", title]), "state_code": sc, "state": STATES[sc],
            "jurisdiction_name": name, "election_date": "", "measure_title": title, "measure_type": "",
            "policy": "", "yes_votes": "", "no_votes": "", "status": "did_not_qualify", "winning_side": "",
            "status_reason": reason, "source_dataset": "Ballotpedia", "source_url": BALLOT_URL,
            "primary_source_url": "",
        })
    return rows


ACTION_KEEP = [
    "jurisdiction", "state", "county", "county_lean", "scope", "action_type", "issue_category", "objective",
    "authority_level", "status", "community_outcome", "hyperscaler", "company", "project_name",
    "investment_million_usd", "megawatts", "acreage", "sponsors", "opposition_groups", "summary",
    "opposition_website", "opposition_facebook", "opposition_instagram", "petition_url", "petition_signatures",
]
ACTION_COLUMNS = (
    ["action_key", "action_date", "state_code"] + [c for c in ACTION_KEEP if c != "state"] + ["state"]
    + ["source_count", "government_source_count", "source_dataset", "citation_url", "license"]
)
SOURCE_COLUMNS = ["action_source_key", "action_key", "url", "domain", "is_government", "source_dataset",
                  "citation_url", "license"]


def build_tracker(path: Path = TRACKER_IN) -> tuple[list[dict[str, str]], list[dict[str, str]], dict[str, int]]:
    actions: list[dict[str, str]] = []
    sources: list[dict[str, str]] = []
    changed: dict[str, int] = {}
    with path.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if not re.match(r"\d{4}-\d\d-\d\d$", r.get("date") or ""):
                continue  # the trailing licence line
            key = action_key(r["date"], r["jurisdiction"], r["state"], r["objective"])
            row = {c: (r.get(c) or "").strip() for c in ACTION_KEEP}
            for col in ("jurisdiction", "objective", "project_name", "sponsors", "opposition_groups", "summary"):
                row[col] = shorten(row[col], changed)
            urls = split_sources(r.get("sources") or "")
            gov = [u for u in urls if is_government(domain_of(u))]
            row.update({
                "action_key": key, "action_date": r["date"], "state_code": r["state"].strip(),
                "state": STATES.get(r["state"].strip(), ""), "source_count": str(len(urls)),
                "government_source_count": str(len(gov)), "source_dataset": "datacentertracker.org",
                "citation_url": TRACKER_URL, "license": TRACKER_LICENSE,
            })
            actions.append(row)
            for u in urls:
                d = domain_of(u)
                sources.append({
                    "action_source_key": hashlib.md5(f"{key}|{u}".encode()).hexdigest(), "action_key": key,
                    "url": u, "domain": d, "is_government": "true" if is_government(d) else "false",
                    "source_dataset": "datacentertracker.org", "citation_url": TRACKER_URL,
                    "license": TRACKER_LICENSE,
                })
    return actions, sources, changed


def write_csv(path: Path, columns: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", choices=["ballot", "tracker"], help="build one dataset")
    ap.add_argument("--seeds-dir", type=Path, default=SEEDS)
    ap.add_argument("--ballot-in", type=Path, default=BALLOT_IN)
    ap.add_argument("--tracker-in", type=Path, default=TRACKER_IN)
    ap.add_argument("--dry-run", action="store_true", help="count rows, write nothing")
    args = ap.parse_args(argv)

    if args.only in (None, "ballot"):
        rows = build_ballot(args.ballot_in)
        logger.info("ballot measures: {} rows ({} did_not_qualify)", len(rows),
                    sum(r["status"] == "did_not_qualify" for r in rows))
        if not args.dry_run:
            write_csv(args.seeds_dir / "ballot_measure_data_center_seed.csv", BALLOT_COLUMNS, rows)
            logger.success("wrote ballot_measure_data_center_seed.csv")
    if args.only in (None, "tracker"):
        actions, sources, changed = build_tracker(args.tracker_in)
        gov_actions = sum(int(a["government_source_count"]) > 0 for a in actions)
        logger.info("actions: {} rows, {} sources, {} with a government source", len(actions), len(sources), gov_actions)
        logger.info("names shortened: {} distinct, {} occurrences", len(changed), sum(changed.values()))
        if not args.dry_run:
            write_csv(args.seeds_dir / "data_center_community_action_seed.csv", ACTION_COLUMNS, actions)
            write_csv(args.seeds_dir / "data_center_community_action_source_seed.csv", SOURCE_COLUMNS, sources)
            logger.success("wrote data_center_community_action_seed and _source_seed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
