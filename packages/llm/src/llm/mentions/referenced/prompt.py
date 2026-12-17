"""The one question asked about a meeting's mentions (#4321), and how its answer is read."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

from llm.mentions.referenced.lines import Line, shorten

PROMPT_VERSION = "meeting_references_v1"

SYSTEM = """You list the organizations and the outside leaders that a US local government meeting talks about. Each line is numbered and comes from software that mishears names.

List:
- org: a named company, nonprofit, church, school or university, utility, union, neighborhood or advocacy group, or another government or agency (state, federal, another city, a regional authority).
- pol: a named elected or appointed leader of a state, the nation or ANOTHER place: governor, legislator, member of Congress, president, cabinet secretary, another city's mayor.
- biz: a named person who leads or speaks for a named company, nonprofit or other organization: owner, founder, CEO, executive director, developer.

Leave out:
- this place's own council, boards, committees, departments and staff, even when named;
- residents, speakers with no leading job in an organization, and anyone who only works for one;
- streets, parks, buildings, programs, laws, awards, software and products, unless the line means the company behind them;
- vague words ("the developer", "a nonprofit") and names too garbled to tell what they are. A missed name is better than a wrong one.

Give each one once, with the number of the line that shows best what it is. name: the usual full name when you are sure what was meant ("Pacific Gas and Electric" for "PG and E"), else as heard. heard: the words exactly as they stand in that line.
type, for org: company, nonprofit, government, school, church, community (neighborhood, advocacy or civic group), union.
title and org, for pol and biz: their job and whose it is ("governor", "California"; "owner", "Acme Homes").
role: why it came up here, as that line shows: applicant, contractor (hired or paid by this place, or bidding), partner (works with this place), funder (gives it money), recipient (gets money or support from it), regulator (sets rules it must follow), opponent, supporter, subject (the item is about it), mention (only named in passing).
sure: high, medium or low.

Answer with one JSON array only, no other words:
[{"k":"org","n":12,"heard":"PG and E","name":"Pacific Gas and Electric","type":"company","role":"partner","sure":"high"},
{"k":"pol","n":40,"heard":"Governor Newsom","name":"Gavin Newsom","title":"governor","org":"California","role":"mention","sure":"high"}]
Use [] when there is nothing to list."""

KINDS = {"org": "organization", "pol": "political_leader", "biz": "business_leader"}


def question(place: str, state: str, title: str, lines: Iterable[Line], own_names: Iterable[str] = ()) -> str:
    """One meeting's lines. ``own_names``: this place's officials and staff, so they are left out."""
    body, last = [], None
    for line in lines:
        if last is not None and line.number != last + 1:
            body.append("--")
        body.append(f"{line.number}: {shorten(line.text)}")
        last = line.number
    own = "; ".join(own_names) or "not known"
    return f"Place: {place}, {state}. Meeting: {title}\nThis place's own officials and staff: {own}\n\nLines:\n" + "\n".join(body)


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
