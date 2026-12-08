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

SCRIPTS_VERSION = "1.1.0"

NAME = "[your name]"
WHERE_YOU_LIVE = "[your street or neighborhood]"
ASK = "[what you want them to do]"

SAMHSA_GUIDE = {
    "title": "Supporting a loved one dealing with mental and/or substance use disorders: Starting the conversation",
    "publisher": "Substance Abuse and Mental Health Services Administration (SAMHSA)",
    "url": "https://www.samhsa.gov/families",
}

# Crisis Text Line (#2530). Its brand guidelines ask for the name "Crisis Text Line" (never "CTL" or "hotline") and
# "volunteer Crisis Counselor"; its terms forbid derivative works of its content, so we give the facts and link, and
# describe its guidance in our own words. https://www.crisistextline.org/brand-guidelines/
CRISIS_TEXT_LINE = {
    "name": "Crisis Text Line",
    "phone": None,
    "text": "Text HOME to 741741",
    "text_number": "741741",
    "keyword": "HOME",
    "spanish": "Text HOLA to 741741",
    "url": "https://www.crisistextline.org/",
    "chat_url": "https://connect.crisistextline.org/chat",
    "what": "Free, 24/7 and confidential, with a volunteer Crisis Counselor. Message and data rates may apply.",
}

HELPLINES_FAMILY: list[dict[str, Any]] = [
    CRISIS_TEXT_LINE,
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
        "channels": ("conversation", "text"),
        "needs": (),
        "source": SAMHSA_GUIDE,
        "also_follows": {"name": "Crisis Text Line", "url": "https://www.crisistextline.org/topics/suicide/"},
        "steps": [
            {"step": "Pick a good time and place", "how": "A private setting with few distractions, such as at home or on a walk."},
            {"step": "Say what worries you, plainly", "how": "Ask how they are feeling and explain why you are concerned."},
            {"step": "Listen", "how": "Acknowledge their feelings and listen openly, actively and without judgement."},
            {"step": "Offer to help", "how": "Reassure them that mental and substance use disorders are treatable, and help them find and connect to treatment."},
            {"step": "Be patient", "how": "Help rarely happens overnight. Keep offering to listen and help."},
            # Crisis Text Line's guidance, in our words (#2530).
            {"step": "Let them choose", "how": "Ask how you can help, and let them decide what support looks like.",
             "source": "Crisis Text Line"},
            {"step": "Share a way to reach help any time", "how": "Suggest they save 741741 in their phone, so texting HOME is there when they need it.",
             "source": "Crisis Text Line"},
            {"step": "Act if there is danger", "how": "If someone is in danger, call 911. For a mental health or substance use crisis, they can call or text 988, or text HOME to 741741.",
             "source": "Crisis Text Line"},
        ],
        # A first message to a loved one, in our own words: open, no pressure, no diagnosis.
        "templates": {
            "text": (
                "Hey, I've been thinking about you. How are you doing, really? No pressure to reply. "
                "I'm here whenever you want to talk, or just hang out."
            ),
        },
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


ROLES["self_seeking_support"] = {
    "label": "Someone who wants support for themselves",
    "channels": ("text",),
    "needs": (),
    "source": {"title": "Crisis Text Line: what to expect", "publisher": "Crisis Text Line",
               "url": "https://www.crisistextline.org/text-us/"},
    # What to expect, in our words from Crisis Text Line's page (#2530).
    "steps": [
        {"step": "Text HOME to 741741", "how": "Any time, free and confidential, as its own first message. Text HOLA to 741741 in Spanish, or use the web chat. Then say what's going on in your own words; the line below can help you start."},
        {"step": "Expect a reply soon", "how": "A volunteer Crisis Counselor usually answers within about five minutes; it can take longer when it's busy."},
        {"step": "Talk at your own pace", "how": "Conversations usually last 15 to 45 minutes. The counselor listens and helps you find a next step."},
        {"step": "Know what it isn't", "how": "Volunteer Crisis Counselors aren't medical professionals and can't give medical advice."},
        {"step": "If you are in danger now", "how": "Call 911. You can also call or text 988."},
    ],
    "templates": {
        # After the first text (HOME), an opening line in our own words: you don't need the perfect words to start.
        "text": "Hi, I'm having a hard time right now and could use someone to talk to.",
    },
    "helplines": [CRISIS_TEXT_LINE, HELPLINES_FAMILY[2]],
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


def self_support_guide() -> dict[str, Any]:
    """The self_seeking_support role: how to reach Crisis Text Line, what to expect, an opening text."""
    r = ROLES["self_seeking_support"]
    return {
        "steps": [dict(x) for x in r["steps"]],
        "script": r["templates"]["text"],
        "text_url": "sms:741741?&body=" + "HOME",
        "helplines": [dict(h) for h in r["helplines"]],
        "source": dict(r["source"]),
        "credit": "What to expect, in our words, from Crisis Text Line (www.crisistextline.org/text-us).",
    }


def family_member_guide() -> dict[str, Any]:
    """The family_member conversation guide: steps, what to say (quoted), helplines and credit."""
    r = ROLES["family_member"]
    return {
        "steps": [dict(s) for s in r["steps"]],
        "what_to_say": list(r["what_to_say"]),
        "helplines": [dict(h) for h in r["helplines"]],
        "source": dict(r["source"]),
        "check_in_text": r["templates"]["text"],
        "credit": (
            "Steps and \"what to say\" lines from SAMHSA's \"Starting the Conversation\" guide "
            "(www.samhsa.gov/families); further steps follow Crisis Text Line's guidance, in our words."
        ),
    }


def to_markdown() -> str:
    """Every role's templates, rendered with sample values, as the docs page script-templates.md (#2530)."""
    sample = render_resident("Tuscaloosa", "Traffic safety", "Walt Maddox, Mayor", "Walt Maddox",
                             "City Council meets on 2026-12-16 at City Hall (directions: <link>).")
    lines = [
        "---",
        "title: Script templates",
        "description: The call, text, email and conversation templates the MCP server gives, by role. Generated from code.",
        "---",
        "",
        "# Script templates",
        "",
        "{/* Generated by `python -m navigator_mcp.scripts --markdown` (#2530). Edit the templates in",
        "packages/mcp-server/src/navigator_mcp/scripts.py, then regenerate; a test fails if this page and the code differ. */}",
        "",
        f"Templates version **{SCRIPTS_VERSION}**. A **role** is who is speaking to whom. `[Bracketed]` parts are for the",
        "person to fill in their own words. Nothing is sent: the MCP tools return text and links only.",
        "",
    ]
    for key, r in ROLES.items():
        src = r["source"]
        lines += [f"## {r['label']} (`{key}`)", "", f"Channels: {', '.join(f'`{c}`' for c in r['channels'])}."]
        lines += [f"Source: {src['title']}" + (f" ({src['url']})" if src.get("url") else "") + ".", ""]
        if key == "resident_to_official":
            lines += ["Shown with sample values (Tuscaloosa, traffic safety, the mayor, a meeting).", ""]
            for ch in ("call", "text"):
                lines += [f"### {ch.capitalize()}", "", "```text", sample[ch], "```", ""]
            lines += ["### Email", "", f"Subject: {sample['subject']}", "", "```text", sample["email"], "```", ""]
            lines += ["A call also returns follow-up links to the same office: a text (`sms:`) and an email (`mailto:`)", ""]
        if r.get("steps"):
            lines += ["### Steps", ""]
            for i, st in enumerate(r["steps"], 1):
                tag = f" *({st['source']})*" if st.get("source") else ""
                lines.append(f"{i}. **{st['step']}.** {st['how']}{tag}")
            lines.append("")
        if r.get("what_to_say"):
            lines += ["### What to say (quoted from SAMHSA)", ""] + [f"- \"{q}\"" for q in r["what_to_say"]] + [""]
        if key != "resident_to_official" and r.get("templates", {}).get("text"):
            lines += ["### Text", "", "```text", r["templates"]["text"], "```", ""]
        if r.get("helplines"):
            lines += ["### Helplines", ""]
            for h in r["helplines"]:
                how = h.get("text") or h.get("phone") or h.get("url")
                lines.append(f"- **{h['name']}**: {how}. {h['what']}")
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    import argparse

    p = argparse.ArgumentParser(description="Print the script templates.")
    p.add_argument("--markdown", action="store_true", help="Render the docs page (script-templates.md).")
    args = p.parse_args(argv)
    print(to_markdown() if args.markdown else "\n".join(r["role"] for r in roles()), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
