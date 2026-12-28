"""The one question asked about a meeting's mentions (#4321) and places (#5463), and how its answer is read."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

from llm.mentions.referenced.lines import Line, shorten

PROMPT_VERSION = "meeting_references_v4"

SYSTEM = """You list the places, the organizations and the outside leaders that a US local government meeting talks about. Each line is numbered and comes from software that mishears names.

List:
- org: a named company, nonprofit, place of worship, school or university, utility, union, neighborhood or advocacy group, or another government or agency (state, federal, another city, a regional authority).
- pol: a named elected or appointed leader of a state, the nation or ANOTHER place: governor, legislator, member of Congress, president, cabinet secretary, another city's mayor.
- place: one specific spot or stretch the meeting talks about: a street address, a named business or building, park, school, road, intersection, neighborhood or development.
- biz: a named person who leads or speaks for a named company, nonprofit or other organization: owner, founder, CEO, executive director, developer. Never a pastor, rabbi, imam or other clergy.

Leave out:
- this place's own council, boards, committees, departments and staff, even when named;
- residents, speakers with no leading job in an organization, and anyone who only works for one;
- as org, pol or biz: streets, parks, buildings, programs, laws, awards, software and products, unless the line means the company behind them;
- as place: the city, county or state itself, other states and countries, the meeting room, and vague words ("the property", "downtown");
- vague words ("the developer", "a nonprofit") and names too garbled to tell what they are. A missed name is better than a wrong one.

Go through the lines in order and list every one you find, not only the main ones. Give each one once, with the number of the line that shows best what it is. name: the usual full name when you are sure what was meant ("Pacific Gas and Electric" for "PG and E"), else exactly as heard; never guess at a garbled name. heard: the words exactly as they stand in that line; leave heard out when it is the same as name.
type, for org: company, nonprofit, government, school, worship (any faith), community (neighborhood, advocacy or civic group), union.
title and org, for pol and biz: their job and whose it is ("governor", "California"; "owner", "Acme Homes").
role: what it is to THIS place, only when the line says so: applicant (asks this place for an approval), contractor (hired or paid by this place, or bidding), partner (does something jointly with this place's own government), funder (gives this place money), recipient (gets money or support from this place), regulator (sets rules this place must follow), opponent or supporter (the line says they oppose or back an item; being present is not support), subject (the item is about it). Leave role out when it is only named in passing or you are unsure.
sure: medium or low; leave it out when high.

For place, give heard exactly as it stands in the line, and:
type: address, business, public_building, park, school, road, intersection, neighborhood, development, other.
home: true when it is where a private person lives (a house, apartment or their lot). When unsure, true. Leave it out otherwise.
d: the number of the decision it belongs to, from the list above the lines. With no list or no match, item: a few words on what is being decided, with no address and no person's name. Leave both out when it belongs to no decision.

Answer with one JSON array only, no other words:
[{"k":"org","n":12,"heard":"PG and E","name":"Pacific Gas and Electric","type":"company","role":"partner"},
{"k":"pol","n":40,"heard":"Governor Newsom","name":"Gavin Newsom","title":"governor","org":"California"},
{"k":"place","n":51,"heard":"Riverside Park","type":"park","d":2}]
Use [] when there is nothing to list."""

KINDS = {"org": "organization", "pol": "political_leader", "biz": "business_leader"}


def question(
    place: str, state: str, title: str, lines: Iterable[Line], own_names: Iterable[str] = (),
    decisions: Iterable[str] = (), whole: bool = False,
) -> str:
    """One meeting's lines. ``own_names``: this place's officials and staff, so they are left out. ``whole``: cut none."""
    body, last = [], None
    for line in lines:
        if last is not None and line.number != last + 1:
            body.append("--")
        body.append(f"{line.number}: {line.text if whole else shorten(line.text)}")
        last = line.number
    own = "; ".join(own_names) or "not known"
    listed = "".join(f"\n{k}. {d}" for k, d in enumerate(decisions, 1))
    listed = f"\nDecisions of this meeting:{listed}" if listed else ""
    head = f"Place: {place}, {state}. Meeting: {title}\nThis place's own officials and staff: {own}{listed}"
    return head + "\n\nLines:\n" + "\n".join(body)


def parse_answer(text: str) -> list[dict[str, Any]] | None:
    """The JSON array in a reply, or None when there is none. Text around the array is ignored."""
    found = re.search(r"\[.*\]", text or "", re.DOTALL)
    if not found:
        return None
    try:
        rows = json.loads(found[0])
    except json.JSONDecodeError:
        return None
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else None
