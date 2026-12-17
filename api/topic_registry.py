"""Topic status registry: one topic system over curated topics and CivicSearch themes (#1851).

Pure module, no DB access. Every CivicSearch theme (``civicsearch_topic.source = 'civicsearch'``, 75 rows) has a status:

* ``merged``: the theme duplicates a curated topic. ``merged_into`` is that topic's slug (``query_id``).
  Two sources: the 12 design-C1 reuse themes, and each theme listed in ``curated_topics.csv`` column
  ``replaces_civicsearch_id`` (themes promoted to curated topics 100112-100143).
* ``retired``: the 28 design-C4 descriptive-only themes. Gone from pills and browse, still found by search.
* ``inactive``: a curated topic (id >= 100000) not listed ``active`` in ``topic_activation.csv`` (#2100). The owner's
  first-release switch: not in pills, browse or stories; search still finds its meetings. If that file is missing,
  every curated topic stays active so nothing disappears by accident.
* ``active``: anything else.

Design: ``web_docs/docs/development/jev-topic-positions-design.md`` Part C.
"""
from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

Status = Literal["active", "merged", "retired", "inactive"]

_SEED = Path(__file__).resolve().parent.parent / "dbt_project" / "seeds" / "curated_topics.csv"
_ACTIVATION_SEED = _SEED.with_name("topic_activation.csv")
_GROUP_SEED = _SEED.with_name("topic_group.csv")
_GROUP_MEMBER_SEED = _SEED.with_name("topic_group_member.csv")
CURATED_MIN_ID = 100000

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TopicStatus:
    status: Status
    merged_into: str | None = None


# CivicSearch theme id -> slug (civicsearch_topic.query_id). Static catalog of the 75 themes.
THEME_SLUGS: dict[int, str] = {
    -1: "local-governance", 0: "annexation-process", 2: "airport-operations", 3: "fencing-issues",
    5: "public-art", 7: "language-matters", 8: "racial-issues", 9: "business-licensing",
    12: "municipal-bonds", 14: "alcohol-licensing", 15: "swimming-pools", 16: "cannabis-regulation",
    17: "safety-and-security", 18: "drugs", 20: "healthcare-issues", 21: "insurance-discussions",
    22: "fire-department", 23: "emergency-medical-services", 24: "sports-facilities", 25: "data-analysis",
    27: "homelessness-issues", 28: "surveillance-cameras", 29: "parking-issues", 30: "parks-and-recreation",
    31: "food-and-dining", 33: "animal-issues", 34: "tree-management", 35: "turf-and-grass",
    36: "contract-negotiations", 37: "grant-funding", 39: "equipment-maintenance-replacement",
    40: "non-profit-fundraising", 43: "job-applications", 45: "public-libraries", 46: "legal-matters",
    47: "street-lighting", 48: "color-references", 49: "bidding-process", 50: "training-and-certification",
    51: "education-schools-students", 52: "children-youth-childcare", 54: "signage-regulations",
    55: "public-transit", 56: "downtown-development", 57: "bicycle-transportation",
    58: "vehicles-and-transportation", 59: "sidewalk-infrastructure", 60: "traffic-management",
    64: "events-and-celebrations", 65: "gun-violence", 66: "police-matters", 68: "permit-processes",
    69: "development-projects", 70: "planning-process", 73: "tenant-issues", 74: "local-taxation",
    77: "zoning-regulations", 78: "land-use", 79: "financial-audit", 82: "property-ownership",
    83: "affordable-housing", 85: "religion-prayer-church", 89: "waste-management", 90: "renewable-energy",
    91: "climate-sustainability", 94: "boating-and-beaches", 95: "salary-and-compensation",
    96: "debt-management", 97: "sewer-infrastructure", 105: "building-setbacks", 106: "roof-stairs-siding",
    107: "building-construction", 109: "stormwater-management", 110: "water-management",
    121: "budget-discussions",
}

# Design C1: theme id -> curated slug it merges into.
C1_MERGES: dict[int, str] = {
    27: "homelessness-and-shelters",  # Homelessness issues
    65: "guns",                       # Gun violence
    18: "drugs-and-overdoses",        # Drugs
    22: "fire-and-ems",               # Fire department
    23: "fire-and-ems",               # Emergency Medical Services
    57: "bike-lanes",                 # Bicycle transportation
    28: "license-plate-readers",      # Surveillance cameras
    30: "parks-funding",              # Parks and Recreation
    33: "animal-shelters",            # Animal issues
    60: "traffic-safety",             # Traffic management
    35: "artificial-turf",            # Turf and grass
    90: "solar-farms",                # Renewable energy
}

# Design C4: descriptive-only themes, retired from pills and browse.
C4_RETIRED: frozenset[int] = frozenset({
    -1, 7, 21, 25, 31, 37, 39, 40, 48, 49, 50, 79, 82, 106, 107, 36, 68, 70, 58, 17, 66, 94,  # descriptive
    43, 46, 51, 20, 8, 85,  # descriptive with extra privacy screening (Racial issues 8, Religion 85)
})


def load_seed_merges(path: Path = _SEED) -> tuple[dict[int, str], set[str]]:
    """(theme id -> promoted curated slug, every curated slug) read from the curated-topics seed."""
    merges: dict[int, str] = {}
    slugs: set[str] = set()
    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            slug = row["query_id"].strip()
            slugs.add(slug)
            for part in (row.get("replaces_civicsearch_id") or "").split("|"):
                if part.strip():
                    merges[int(part)] = slug
    return merges, slugs


def load_curated_ids(path: Path = _SEED) -> dict[int, str]:
    """Curated topic id -> slug (``query_id``) from the curated-topics seed."""
    with path.open(newline="", encoding="utf-8") as fh:
        return {int(r["topic_id"]): r["query_id"].strip() for r in csv.DictReader(fh)}


def load_curated_names(path: Path = _SEED) -> dict[str, str]:
    """Curated topic slug (``query_id``) -> its display name, from the curated-topics seed (#3569, topic follows)."""
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["query_id"].strip(): (r.get("name") or "").strip() for r in csv.DictReader(fh)}


def load_activation(path: Path = _ACTIVATION_SEED) -> frozenset[str] | None:
    """Slugs listed ``active = true`` in ``topic_activation.csv`` (#2100); None if the file is missing."""
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            return frozenset(
                r["query_id"].strip() for r in csv.DictReader(fh) if (r.get("active") or "").strip().lower() == "true"
            )
    except FileNotFoundError:
        logger.warning("topic activation seed missing (%s): treating every curated topic as active", path)
        return None


def load_topic_groups(
    groups_path: Path = _GROUP_SEED,
    members_path: Path = _GROUP_MEMBER_SEED,
) -> dict[str, list[str]]:
    """Curated topic slug -> the groups it sits in, in group order (#3131); {} if the seeds are missing."""
    try:
        with groups_path.open(newline="", encoding="utf-8") as fh:
            order = {r["group_id"].strip(): int(r["sort_order"]) for r in csv.DictReader(fh)}
        with members_path.open(newline="", encoding="utf-8") as fh:
            members = [(r["query_id"].strip(), r["group_id"].strip()) for r in csv.DictReader(fh)]
    except FileNotFoundError:
        return {}
    out: dict[str, list[str]] = {}
    for slug, group in sorted(members, key=lambda m: (order.get(m[1], 1 << 30), m[1])):
        if group in order:
            out.setdefault(slug, []).append(group)
    return out


_SEED_MERGES, CURATED_SLUGS = load_seed_merges()
TOPIC_GROUPS: dict[str, list[str]] = load_topic_groups()
CURATED_IDS: dict[int, str] = load_curated_ids()
CURATED_NAMES: dict[str, str] = load_curated_names()
ACTIVE_CURATED: frozenset[str] | None = load_activation()

TOPIC_STATUS: dict[int, TopicStatus] = {}
for _tid in THEME_SLUGS:
    if _tid in _SEED_MERGES:
        TOPIC_STATUS[_tid] = TopicStatus("merged", _SEED_MERGES[_tid])
    elif _tid in C1_MERGES:
        TOPIC_STATUS[_tid] = TopicStatus("merged", C1_MERGES[_tid])
    elif _tid in C4_RETIRED:
        TOPIC_STATUS[_tid] = TopicStatus("retired")
    else:
        TOPIC_STATUS[_tid] = TopicStatus("active")

_ACTIVE = TopicStatus("active")
_INACTIVE = TopicStatus("inactive")
_SLUG_TO_ID = {slug: tid for tid, slug in THEME_SLUGS.items()}


def topic_status(topic_id: int) -> TopicStatus:
    """Status of a topic id. A curated topic is ``inactive`` unless ``topic_activation.csv`` lists it active (#2100)."""
    if topic_id in TOPIC_STATUS:
        return TOPIC_STATUS[topic_id]
    if topic_id >= CURATED_MIN_ID and ACTIVE_CURATED is not None and CURATED_IDS.get(topic_id) not in ACTIVE_CURATED:
        return _INACTIVE
    return _ACTIVE


def resolve_slug(slug_or_id: str) -> tuple[str, TopicStatus]:
    """Resolve a CivicSearch theme slug or id to ``(theme slug, status)``.

    Unknown values (curated slugs, curated ids) come back unchanged as active. A merged theme keeps its own slug
    here; the target is ``status.merged_into``. A slug that a curated topic shares with the theme it replaced is the
    curated topic's: as the theme's, it would be merged into itself and its page would redirect to itself (#4361).
    """
    ref = str(slug_or_id).strip()
    if ref in CURATED_SLUGS:
        return ref, _ACTIVE
    tid: int | None = None
    if ref.lstrip("-").isdigit():
        tid = int(ref)
    elif ref in _SLUG_TO_ID:
        tid = _SLUG_TO_ID[ref]
    if tid is not None and tid in THEME_SLUGS:
        return THEME_SLUGS[tid], topic_status(tid)
    return ref, _ACTIVE
