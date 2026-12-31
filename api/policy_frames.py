"""Everyday plain-words labels for the 15 Boydstun policy frames (#5938).

Mirrors ``dbt_project/seeds/policy_frame.csv`` verbatim so API serving (including Neon)
never depends on the ``seeds`` schema being published. A unit test checks row-for-row parity.
"""

from __future__ import annotations

EVERYDAY_FRAME_LABELS: dict[str, str] = {
    "economic": "Money and taxes",
    "capacity_and_resources": "Can we handle it?",
    "morality": "Right and wrong",
    "fairness_and_equality": "Fair to everyone?",
    "legality_constitutionality_jurisprudence": "Privacy, rights and the law",
    "policy_prescription_and_evaluation": "Does the plan work?",
    "crime_and_punishment": "Crime and policing",
    "security_and_defense": "Keeping us safe",
    "health_and_safety": "Health and safety",
    "quality_of_life": "Daily life and the neighbourhood",
    "cultural_identity": "Our history and way of life",
    "public_opinion": "What neighbours want",
    "political": "Politics and process",
    "external_regulation_and_reputation": "What others require of us",
    "other": "Something else",
}


def everyday_frame(frame_id: str | None, fallback: str | None = None) -> str | None:
    """Return the plain-words label for a Boydstun frame id, falling back to ``fallback``."""
    if frame_id and frame_id in EVERYDAY_FRAME_LABELS:
        return EVERYDAY_FRAME_LABELS[frame_id]
    return fallback
