"""
The 18 themes a meeting is filed under, and which of them a decision's own wording belongs to (#5596).

``public.meeting_topic_link`` links a meeting to its themes (``link_type='canonical_theme'``). dbt works the theme out from
the free wording of our AI reading with ``normalize_coarse_theme()``, a mirror of ``llm.policy_questions.coarse_theme``.
``GET /api/meetings`` needs the same answer for one decision, so that a card listed under a theme leads with a decision on
that theme. The API is deployed without the llm package, so the rules are written here again, and
``tests/test_api_meetings_page_5596.py`` checks that the two agree.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True)
class DecisionTheme:
    label: str
    words: tuple[str, ...]

    @property
    def slug(self) -> str:
        """As dbt writes it in ``meeting_topic_link.link_id``."""
        return re.sub(r"[^a-z0-9]+", "_", self.label.lower()).strip("_")


# In the order the rules are read: the first theme with a word that is in the wording wins.
DECISION_THEMES: tuple[DecisionTheme, ...] = (
    DecisionTheme(
        "Zoning and Land Use",
        ("zoning", "rezon", "land use", "variance", "subdivision", "plat", "annex", "setback", "easement", "parcel", "site plan"),
    ),
    DecisionTheme("Housing and Community Development", ("housing", "affordable", "homeless", "shelter", "tenant")),
    DecisionTheme(
        "Public Safety and Emergency Services",
        ("police", "fire", "public safety", "emergency", "ems", "ambulance", "crime", "law enforcement", "disaster", "911"),
    ),
    DecisionTheme(
        "Transportation and Mobility",
        ("transport", "transit", "traffic", "mobility", "street", "sidewalk", "road", "highway", "parking", "pedestrian"),
    ),
    DecisionTheme(
        "Utilities and Public Works",
        ("water", "sewer", "stormwater", "utility", "utilities", "wastewater", "drainage", "public works"),
    ),
    DecisionTheme(
        "Infrastructure and Capital Projects",
        ("infrastructure", "capital", "construction", "facility", "building project", "bridge", "dam"),
    ),
    DecisionTheme(
        "Environmental and Natural Resources",
        ("environment", "natural resource", "sustainab", "conservation", "climate", "pollution", "tree", "wetland"),
    ),
    DecisionTheme("Parks and Recreation", ("park", "recreation", "library", "arts", "culture", "museum", "trail", "festival")),
    DecisionTheme("Education and Workforce", ("education", "school", "workforce", "student", "teacher", "college")),
    DecisionTheme(
        "Health and Human Services",
        ("health", "human services", "social services", "senior", "welfare", "mental", "opioid", "medicaid"),
    ),
    DecisionTheme(
        "Fiscal and Budget Management",
        ("budget", "fiscal", "finance", "tax", "audit", "appropriat", "millage", "revenue", "bond"),
    ),
    DecisionTheme(
        "Economic Development and Business",
        ("economic", "business", "development", "downtown", "tourism", "incentive", "redevelopment"),
    ),
    DecisionTheme("Technology and Innovation", ("technology", "innovation", "broadband", "cyber", "digital", "software")),
    DecisionTheme("Civil Rights and Equity", ("civil right", "equity", "diversity", "inclusion", "discrimination")),
    DecisionTheme("Intergovernmental Relations", ("intergovern", "regional", "county board", "state legislat")),
    DecisionTheme("Legal and Compliance", ("legal", "complian", "litigation", "ordinance review", "lawsuit")),
    DecisionTheme(
        "Public Engagement and Communications",
        ("engagement", "communication", "outreach", "public comment", "transparency"),
    ),
    DecisionTheme(
        "Governance and Administrative Policy",
        ("governance", "administ", "personnel", "operations", "policy", "charter", "election", "appointment", "council rule", "government"),
    ),
)

_BY_LABEL = {t.label.lower(): t for t in DECISION_THEMES}


def theme_of(wording: str | None) -> DecisionTheme | None:
    """The theme a wording belongs to: its own name first, else the first rule that fits, else None."""
    text = (wording or "").strip().lower()
    if not text:
        return None
    return _BY_LABEL.get(text) or next((t for t in DECISION_THEMES if any(w in text for w in t.words)), None)


def wordings_for(slug: str, wordings: Iterable[str | None]) -> list[str]:
    """The wordings on record that belong to one theme; none for a theme we don't have."""
    return sorted({w for w in wordings if w and (theme := theme_of(w)) is not None and theme.slug == slug})
