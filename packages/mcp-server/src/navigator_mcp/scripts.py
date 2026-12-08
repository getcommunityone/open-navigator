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

SCRIPTS_VERSION = "1.3.0"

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


# Outside training resources the owner chose (#2540). We link to each and describe its guidance in our own words; we
# don't copy their materials. Checked 8 Dec 2026.
HOMELESS_TRAINING = {
    "name": "Homeless Training",
    "url": "https://homelesstraining.com/",
    "what": "Trauma-informed de-escalation training for library and nonprofit workers, including a free introductory "
            "online course: how trauma affects the brain, ready-to-use scripts, and tone of voice when someone is "
            "overwhelmed, intoxicated or having delusions.",
}
PRISON_FELLOWSHIP = {
    "name": "Prison Fellowship: support for friends and family of prisoners",
    "url": "https://www.prisonfellowship.org/resources/support-friends-family-of-prisoners/",
    "what": "Family crisis support and training: realistic boundaries, handling guilt and anger, and staying a "
            "non-judgmental companion through calls, letters and video visits.",
}
NRCCFI = {
    "name": "National Resource Center on Children and Families of the Incarcerated (NRCCFI), Rutgers University–Camden",
    "url": "https://nrccfi.camden.rutgers.edu/",
    "what": "Caregiver guides and training on talking with children honestly, in words that fit their age, when a "
            "parent or family member is incarcerated.",
}
BRAVER_ANGELS = {
    "name": "Braver Angels eCourses",
    "url": "https://braverangels.org/what-we-do/take-an-ecourse/",
    "what": "Free online courses of about 40 minutes, \"Families & Politics\" and \"Skills for Bridging the Divide\": "
            "spotting polarizing traps, speaking in \"I\" statements rather than attacking the other person's "
            "sources, and finding shared local values before disagreeing.",
}

ROLES["helping_someone_homeless"] = {
    "label": "A library, nonprofit or front-desk worker helping someone who is homeless",
    "channels": ("conversation",),
    "needs": (),
    "source": {"title": "Homeless Training", "publisher": "Homeless Training", "url": HOMELESS_TRAINING["url"]},
    # Homeless Training's approach, in our words (#2540).
    "steps": [
        {"step": "Slow down and lower your voice", "how": "A calm, low, unhurried tone does more than the words you choose."},
        {"step": "Remember what trauma does", "how": "Someone who is overwhelmed, intoxicated or having delusions may not take in long explanations. Keep sentences short and simple."},
        {"step": "Say plainly what you can do", "how": "Tell them what help is here and where else to go, such as a shelter or food pantry nearby, with directions."},
        {"step": "Keep everyone safe", "how": "If anyone is in danger, call 911. For a mental health or substance use crisis, call or text 988."},
    ],
    "templates": {
        "conversation": "Hi, I'm " + NAME + ". I work here. Is there anything I can help you find today?",
    },
    "learn_more": [HOMELESS_TRAINING],
    "helplines": [HELPLINES_FAMILY[2], CRISIS_TEXT_LINE],
}

ROLES["family_of_incarcerated"] = {
    "label": "A family member supporting a loved one in jail or prison",
    "channels": ("conversation", "text"),
    "needs": (),
    "source": {"title": "Support for friends and family of prisoners", "publisher": "Prison Fellowship",
               "url": PRISON_FELLOWSHIP["url"]},
    # Prison Fellowship's and NRCCFI's guidance, in our words (#2540).
    "steps": [
        {"step": "Stay in touch the ways the facility allows", "how": "Phone calls, letters and video visits. Be company without judging.",
         "source": "Prison Fellowship"},
        {"step": "Set boundaries you can keep", "how": "Be realistic about the time, calls and money you can give, and say so.",
         "source": "Prison Fellowship"},
        {"step": "Expect hard feelings", "how": "Guilt and anger are common, for you and for them. Find support for yourself too.",
         "source": "Prison Fellowship"},
        {"step": "Tell children the truth", "how": "Explain where their family member is honestly, in words that fit their age.",
         "source": "NRCCFI"},
    ],
    "templates": {
        "conversation": "I'm glad to hear your voice. How are you holding up? I can [call / write / visit] on [day].",
        "text": "Thinking of you today. I'll [call / write / visit] on [day]. I'm here.",
    },
    "learn_more": [PRISON_FELLOWSHIP, NRCCFI],
    "helplines": [HELPLINES_FAMILY[2], CRISIS_TEXT_LINE],
}

ROLES["talking_politics_with_family"] = {
    "label": "Talking with family or neighbors who disagree about a local issue, such as data centers or license-plate cameras",
    "channels": ("conversation", "text"),
    "needs": (),
    "source": {"title": "Braver Angels eCourses", "publisher": "Braver Angels", "url": BRAVER_ANGELS["url"]},
    # Braver Angels' approach, in our words (#2540).
    "steps": [
        {"step": "Start with what you share", "how": "Name the local things you both care about, such as your town, its water, its schools or its safety, before you disagree."},
        {"step": "Speak for yourself", "how": "Use \"I\" statements (\"I worry about…\") instead of attacking where they get their news."},
        {"step": "Watch for the traps", "how": "When it turns into us against them, step back to the question in front of your town."},
        {"step": "Bring it back to the local decision", "how": "Talk about what the council or county will decide, and when it meets."},
    ],
    "templates": {
        "conversation": "I know we see [the issue] differently. I'd like to hear why it matters to you, and tell you why it matters to me.",
        "text": "I know we see [the issue] differently. Could we talk about it over coffee this week? I want to hear your side.",
    },
    "learn_more": [BRAVER_ANGELS],
}

GUIDE_CREDITS = {
    "helping_someone_homeless": "Steps follow Homeless Training's approach, in our words (homelesstraining.com).",
    "family_of_incarcerated": (
        "Steps follow Prison Fellowship's family resources and NRCCFI's caregiver guidance, in our words "
        "(prisonfellowship.org, nrccfi.camden.rutgers.edu)."
    ),
    "talking_politics_with_family": "Steps follow Braver Angels' eCourses, in our words (braverangels.org).",
}

# Fields that are guidance for the person, never words to send (#2573). get_script returns them apart from `script`.
GUIDANCE_KEYS = ("steps", "what_to_say", "learn_more")
# The guidance panel's name, by channel (owner, #2573): "Know before you call", "Know before you text"...
CHANNEL_VERBS = {"call": "call", "text": "text", "email": "email", "conversation": "talk", "visit": "go"}


def know_before_you(channels: Any) -> str:
    """'Know before you talk', or 'Know before you talk or text' for several channels."""
    verbs = list(dict.fromkeys(CHANNEL_VERBS.get(c, c) for c in channels))
    return "Know before you " + (verbs[0] if len(verbs) == 1 else ", ".join(verbs[:-1]) + " or " + verbs[-1])


# "Know before you go" (owner, #2573): travel to a public meeting or an appointment. General tips in our words; each
# names where the real details are (the agenda, the place itself) rather than stating them.
KNOW_BEFORE_YOU_GO: dict[str, list[str]] = {
    "meeting": [
        "Check the agenda (the meeting's source link) the day before: times, rooms and items can change, and meetings are sometimes moved or cancelled.",
        "To speak, read the agenda's public comment rules; some places ask you to sign up before the meeting starts.",
        "Public meetings are open to anyone. If you can't go, the agenda or the government's site says whether it is streamed.",
    ],
    "appointment": [
        "Call ahead to confirm the hours and that they can help with what you need.",
        "Ask what to bring, such as an ID or papers, and whether you need an appointment.",
    ],
}
GO_PURPOSES = tuple(KNOW_BEFORE_YOU_GO)


def know_before_you_go(purpose: str) -> dict[str, Any]:
    """The 'Know before you go' block for travel to a meeting or an appointment."""
    return {"title": "Know before you go", "tips": list(KNOW_BEFORE_YOU_GO[purpose])}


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


def role_guide(role: str) -> dict[str, Any]:
    """A role from GUIDE_CREDITS (#2540): steps, opening lines, learn-more links, helplines and credit."""
    r = ROLES[role]
    return {
        "steps": [dict(x) for x in r["steps"]],
        "templates": dict(r["templates"]),
        "learn_more": [dict(x) for x in r["learn_more"]],
        "helplines": [dict(h) for h in r.get("helplines", [])],
        "source": dict(r["source"]),
        "credit": GUIDE_CREDITS[role],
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
        if key in GUIDE_CREDITS and r["templates"].get("conversation"):
            lines += ["### Opening line", "", "```text", r["templates"]["conversation"], "```", ""]
        if key != "resident_to_official" and r.get("templates", {}).get("text"):
            lines += ["### Text", "", "```text", r["templates"]["text"], "```", ""]
        if r.get("helplines"):
            lines += ["### Helplines", ""]
            for h in r["helplines"]:
                how = h.get("text") or h.get("phone") or h.get("url")
                lines.append(f"- **{h['name']}**: {how}. {h['what']}")
            lines.append("")
        if any(r.get(k) for k in GUIDANCE_KEYS):
            lines += [f"### {know_before_you(r['channels'])}", "",
                      "Guidance, shown in its own panel and never inside the script; `include_guidance=false` leaves it out.", ""]
        if r.get("steps"):
            lines += ["#### Steps", ""]
            for i, st in enumerate(r["steps"], 1):
                tag = f" *({st['source']})*" if st.get("source") else ""
                lines.append(f"{i}. **{st['step']}.** {st['how']}{tag}")
            lines.append("")
        if r.get("what_to_say"):
            lines += ["#### What to say (quoted from SAMHSA)", ""] + [f"- \"{q}\"" for q in r["what_to_say"]] + [""]
        if r.get("learn_more"):
            lines += ["#### Learn more", ""] + [f"- **[{x['name']}]({x['url']})**: {x['what']}" for x in r["learn_more"]] + [""]
    lines += ["## Know before you go", "",
              "Tips for travelling to a meeting or an appointment (#2573), returned by `get_directions(purpose=...)`, by",
              "`local_issue` when there is an upcoming meeting, and by `find_help` with its places.", ""]
    for purpose, tips in KNOW_BEFORE_YOU_GO.items():
        lines += [f"### {purpose.capitalize()}", ""] + [f"- {t}" for t in tips] + [""]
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
