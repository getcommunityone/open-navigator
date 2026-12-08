"""Script templates, keyed by role (#2526, part of #2297).

A **role** is who is speaking to whom: a resident contacting an official, a family member opening a conversation with a
loved one. Each role lists the channels it supports, its templates and its source. Templates are data, versioned in
git (AGENTS.md, "Context for models and agents"): ``SCRIPTS_VERSION`` changes whenever a template's words change, and
the tests check the rendered text.

Templates use ``{named}`` fields we fill from real data, and ``[bracketed]`` placeholders for what only the person can
say (their name, where they live, what they want). Nothing is invented on the person's behalf and nothing is sent.

The ``family_member`` role follows SAMHSA's "Starting the Conversation" guide (Supporting a loved one dealing with
mental and/or substance use disorders). Its steps are summarized and its "What to say" lines are quoted word for word,
with credit. It asks nothing about the loved one and stores nothing: health details are protected (AGENTS.md).
"""

from __future__ import annotations

from typing import Any

SCRIPTS_VERSION = "1.0.0"

NAME = "[your name]"
WHERE_YOU_LIVE = "[your street or neighborhood]"
ASK = "[what you want them to do]"

SAMHSA_GUIDE = {
    "title": "Supporting a loved one dealing with mental and/or substance use disorders: Starting the conversation",
    "publisher": "Substance Abuse and Mental Health Services Administration (SAMHSA)",
    "url": "https://www.samhsa.gov/families",
}

HELPLINES_FAMILY: list[dict[str, Any]] = [
    {
        "name": "SAMHSA National Helpline",
        "phone": "1-800-662-4357",
        "url": "https://www.samhsa.gov/find-help/helplines/national-helpline",
        "what": "Free, confidential information and treatment referral, any time (from the SAMHSA guide).",
    },
    {
        "name": "988 Suicide & Crisis Lifeline",
        "phone": "988",
        "url": "https://988lifeline.org",
        "what": "Call or text 988 in a crisis, any time.",
    },
    {
        "name": "FindTreatment.gov",
        "phone": None,
        "url": "https://findtreatment.gov",
        "what": "SAMHSA's locator for state-licensed mental health and substance use treatment.",
    },
]

ROLES: dict[str, dict[str, Any]] = {
    "resident_to_official": {
        "label": "A resident contacting an official about a local issue",
        "channels": ("call", "text", "email"),
        "needs": ("place", "topic"),
        "source": {"title": "Open Navigator standard scripts", "publisher": "CommunityOne", "url": None},
        "templates": {
            "call": (
                "Hello, may I leave a message for {to}? My name is " + NAME + " and I live at " + WHERE_YOU_LIVE
                + " in {place}. I'm calling about {topic}. I'd like {who} to " + ASK + ". {meeting_sentence}"
                "Could you tell me the best way to stay updated? Thank you."
            ),
            "text": "Hi, this is " + NAME + ", a {place} resident. About {topic}: please " + ASK + ". {meeting_text}Thank you.",
            "email": (
                "Dear {who},\n\nMy name is " + NAME + " and I live at " + WHERE_YOU_LIVE + " in {place}. "
                "I'm writing about {topic}. I'd like you to " + ASK + ".\n\n{meeting_paragraph}"
                "Thank you for your time.\n\n" + NAME
            ),
            "subject": "{topic} in {place}",
        },
    },
    "family_member": {
        "label": "A family member starting a conversation with a loved one about mental health or substance use",
        "channels": ("conversation",),
        "needs": (),
        "source": SAMHSA_GUIDE,
        "steps": [
            {"step": "Pick a good time and place", "how": "A private setting with few distractions, such as at home or on a walk."},
            {"step": "Say what worries you, plainly", "how": "Ask how they are feeling and explain why you are concerned."},
            {"step": "Listen", "how": "Acknowledge their feelings and listen openly, actively and without judgement."},
            {"step": "Offer to help", "how": "Reassure them that mental and substance use disorders are treatable, and help them find and connect to treatment."},
            {"step": "Be patient", "how": "Help rarely happens overnight. Keep offering to listen and help."},
        ],
        # Quoted word for word from the SAMHSA guide.
        "what_to_say": [
            "I've been worried about you. Can we talk? If not, who are you comfortable talking to?",
            "I see you're going through something. How can I best support you?",
            "I care about you and am here to listen. Do you want to talk about what's been going on?",
            "I've noticed you haven't seemed like yourself lately. How can I help?",
        ],
        "helplines": HELPLINES_FAMILY,
    },
}


def roles() -> list[dict[str, Any]]:
    """Every role with its label, channels and source."""
    return [
        {"role": k, "label": v["label"], "channels": list(v["channels"]), "source": v["source"]}
        for k, v in ROLES.items()
    ]


def _meeting_bits(meeting_line: str) -> dict[str, str]:
    return {
        "meeting_sentence": f"{meeting_line} I plan to follow it. " if meeting_line else "",
        "meeting_text": f"{meeting_line} " if meeting_line else "",
        "meeting_paragraph": f"{meeting_line}\n\n" if meeting_line else "",
    }


def render_resident(place: str, topic: str, to: str, who: str, meeting_line: str) -> dict[str, str]:
    """The resident_to_official call, text and email scripts, plus the email subject."""
    t = ROLES["resident_to_official"]["templates"]
    fields = {"place": place, "topic": topic, "to": to, "who": who, **_meeting_bits(meeting_line)}
    return {k: v.format(**fields) for k, v in t.items()}


def family_member_guide() -> dict[str, Any]:
    """The family_member conversation guide: steps, what to say (quoted), helplines and credit."""
    r = ROLES["family_member"]
    return {
        "steps": [dict(s) for s in r["steps"]],
        "what_to_say": list(r["what_to_say"]),
        "helplines": [dict(h) for h in r["helplines"]],
        "source": dict(r["source"]),
        "credit": "Steps and \"what to say\" lines from SAMHSA's \"Starting the Conversation\" guide (www.samhsa.gov/families).",
    }
