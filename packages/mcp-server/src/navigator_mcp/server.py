"""CommunityOne Navigator MCP server entry point.

    python -m navigator_mcp.server                       # stdio, for desktop clients that launch it
    python -m navigator_mcp.server --transport http      # Streamable HTTP at http://127.0.0.1:8765/mcp

Tool names and arguments match the Open Publica MCP server (``com.openpublica/civic-meetings``); see ``tools``.
Every tool is read-only and reads only the public CommunityOne Navigator API (``OPEN_NAVIGATOR_API_BASE``).
"""

from __future__ import annotations

import argparse
from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

from navigator_mcp import __version__, actions, conversions, scripts, tools
from navigator_mcp import help as help_tools
from navigator_mcp.api import NavigatorAPI
from navigator_mcp.places import PlaceResolver

INSTRUCTIONS = """CommunityOne Navigator makes US local-government records searchable: which bodies govern a place
(council, planning commission, committees), their meetings, AI meeting summaries and decisions, transcripts, and the
agenda and minutes documents.

Start by finding the place: find_governments_by_name, find_governments_by_zip or find_local_governments. Each result's
account_id is our jurisdiction_id (it ends in the Census GEOID). Tools that take government_id also accept a bare
GEOID or an Open Publica government_id such as "tuscaloosa-alabama". Then use discover_meeting_vocabulary for the
place's bodies (category_tag) and topics, list_recent_meetings or search_meeting_content for meetings, get_meeting for
one meeting, and search_documents / read_document_pages for agendas and minutes.

To help a person get help where they live (a shelter, food, health care, a women's shelter, a place that takes
pets, benefits help), call find_help with their place and one need. It returns real listings with their source and
date, plus 211 or 988, or says plainly that nothing is listed. Never invent a listing, and never file, pay or submit
anything for the person.

When a person asks what their local government is doing about something (data centers, plate-reader cameras,
short-term rentals, homelessness, traffic safety, health care access, jobs), call local_issue with their place and the
topic. It returns what was said and decided, the next meeting, local groups and the officials who decide, each with
links.

When a person asks how to use a public service (report a pothole through 311, register a boat, get a building permit or
business license, trash pickup, rent a home short-term, find a property tax office) or where to read the local code of
ordinances, call get_service with their place and the service. It returns the official portal, steps, documents and
fees in the official page's words, with the page and the date it was checked, or says plainly that we have no checked
source.

When a person asks how long an emergency room or urgent care wait is, or where to book a doctor's visit, call
get_service with emergency_room, urgent_care or doctor. Always give its emergency_notice first (call 911; don't wait on
a website), then the facilities' own links with the date each was checked. Never guess a wait time.

When a person asks how to attend a city's public meetings in person, where to park, or how to submit a written comment
in advance, call get_meeting_participation with their government_id. It returns the official instructions, written
comment email or portal URL, weekly meeting notice PDF link, source URL, and checked date, or says plainly that we have
no checked record yet. Never guess an email address or rule.

AI summaries and transcripts can contain errors: the government's official record is authoritative. Cite meetings by
title and date with their page_url, and documents by URL and page."""

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=True)

GovId = Annotated[
    str | None,
    Field(description="jurisdiction_id (tuscaloosa_0177256), Census GEOID (0177256), or Open Publica id (tuscaloosa-alabama)"),
]
GovIds = Annotated[list[str] | None, Field(description="Several government ids (any accepted form); not with government_id")]
Day = Annotated[str | None, Field(description="ISO date YYYY-MM-DD, inclusive")]
CategoryTag = Annotated[str | None, Field(description="A body's category_tag (governing_body_id) from discover_meeting_vocabulary")]
Topic = Annotated[str | None, Field(description="A topic name from discover_meeting_vocabulary")]


def build_server(api: NavigatorAPI | None = None) -> MCPServer:
    api = api or NavigatorAPI()
    ctx = tools.Ctx(api=api, places=PlaceResolver(api))
    mcp = MCPServer(
        name="CommunityOne Navigator",
        title="CommunityOne Navigator: local government meetings, bodies and documents",
        instructions=INSTRUCTIONS,
        website_url="https://www.communityone.com",
        version=__version__,
    )

    def tool(fn):  # every tool is read-only
        return mcp.tool(annotations=READ_ONLY, structured_output=True)(fn)

    @tool
    def search_meeting_content(
        query: Annotated[str, Field(min_length=1, max_length=160, description="Words to find; wrap in double quotes for a phrase")],
        government_id: GovId = None,
        government_ids: GovIds = None,
        category_tag: CategoryTag = None,
        topic: Topic = None,
        start_date: Day = None,
        end_date: Day = None,
        source: Annotated[str, Field(description="all, metadata or transcripts")] = "all",
        cursor: Annotated[str | None, Field(description="next_cursor from the previous call")] = None,
        limit: Annotated[int, Field(ge=1, le=20)] = 10,
    ) -> dict[str, Any]:
        """Search meeting titles, AI summaries, decisions and agenda/minutes text; one ranked result per match."""
        return tools.search_meeting_content(
            ctx, query, government_id, government_ids, category_tag, topic, start_date, end_date, source, cursor, limit
        )

    @tool
    def search_meetings_semantic(
        query: Annotated[str, Field(min_length=1, max_length=2000)],
        government_id: GovId = None,
        government_ids: GovIds = None,
        start_date: Day = None,
        end_date: Day = None,
        category_tag: CategoryTag = None,
        topic: Topic = None,
        match_type: str = "semantic",
        min_score: Annotated[float | None, Field(ge=0, le=1)] = None,
        limit: Annotated[int, Field(ge=1, le=25)] = 10,
    ) -> dict[str, Any]:
        """Find meetings about a subject. Runs relevance-ranked keyword search (no semantic index yet) and says so."""
        return tools.search_meetings_semantic(
            ctx, query, government_id, government_ids, start_date, end_date, category_tag, topic, match_type, min_score, limit
        )

    @tool
    def list_recent_meetings(
        government_id: GovId = None,
        category_tag: CategoryTag = None,
        topic: Topic = None,
        start_date: Day = None,
        end_date: Day = None,
        limit: Annotated[int, Field(ge=1, le=25)] = 10,
        page: Annotated[int, Field(ge=1)] = 1,
    ) -> dict[str, Any]:
        """A place's meetings, newest first, optionally for one body, topic or date range."""
        return tools.list_recent_meetings(ctx, government_id, category_tag, topic, start_date, end_date, limit, page)

    @tool
    def get_meeting(
        meeting_id: Annotated[str, Field(description="meeting_id from a list or search result")],
        include_transcript: bool = False,
    ) -> dict[str, Any]:
        """One meeting: body, date, decisions, money items, documents, and optionally the transcript text."""
        return tools.get_meeting(ctx, meeting_id, include_transcript)

    @tool
    def search_meeting_transcript(
        meeting_id: str,
        query: Annotated[str, Field(min_length=1, max_length=160)],
    ) -> dict[str, Any]:
        """Find words inside one meeting's transcript, with the time and a link that jumps to it in the video."""
        return tools.search_meeting_transcript(ctx, meeting_id, query)

    @tool
    def find_local_governments(
        longitude: Annotated[float, Field(ge=-180, le=180)],
        latitude: Annotated[float, Field(ge=-90, le=90)],
        limit: Annotated[int, Field(ge=1, le=50)] = 10,
    ) -> dict[str, Any]:
        """The city and county governments at a coordinate."""
        return tools.find_local_governments(ctx, longitude, latitude, limit)

    @tool
    def find_governments_by_name(
        query: Annotated[str, Field(min_length=1, description="A city, county or school district name")],
        limit: Annotated[int, Field(ge=1, le=50)] = 10,
    ) -> dict[str, Any]:
        """Find governments by name; each result's account_id is the id the other tools take."""
        return tools.find_governments_by_name(ctx, query, limit)

    @tool
    def find_governments_by_zip(
        postal_code: Annotated[str, Field(description="5-digit US ZIP code")],
        limit: Annotated[int, Field(ge=1, le=50)] = 10,
    ) -> dict[str, Any]:
        """The city and county governments for a US ZIP code."""
        return tools.find_governments_by_zip(ctx, postal_code, limit)

    @tool
    def get_meeting_participation(
        government_id: Annotated[str, Field(description="jurisdiction_id (tuscaloosa_0177256), Census GEOID (0177256), or Open Publica id (tuscaloosa-alabama)")],
    ) -> dict[str, Any]:
        """Official in-person attendance, parking, and advance written-comment instructions for a place's public meetings."""
        return tools.get_meeting_participation(ctx, government_id)

    @tool
    def get_government_info(government_id: Annotated[str, Field(description="Any accepted government id")]) -> dict[str, Any]:
        """A place's profile and its governing bodies, with meeting counts, date ranges and member counts."""
        return tools.get_government_info(ctx, government_id)

    @tool
    def get_government_stats(
        government_id: Annotated[str, Field(description="Any accepted government id, or 'all' for the whole corpus")],
        days: Annotated[int, Field(ge=1, le=365)] = 30,
    ) -> dict[str, Any]:
        """Meeting activity by day over the last N days, and meetings on file per body."""
        return tools.get_government_stats(ctx, government_id, days)

    @tool
    def discover_meeting_vocabulary(
        government_id: GovId = None,
        government_ids: GovIds = None,
        start_date: Day = None,
        end_date: Day = None,
        topic_limit: Annotated[int, Field(ge=1, le=200)] = 50,
    ) -> dict[str, Any]:
        """The valid filter values: a place's bodies (category_tag) and its topics."""
        return tools.discover_meeting_vocabulary(ctx, government_id, government_ids, start_date, end_date, topic_limit)

    @tool
    def get_coverage_overview() -> dict[str, Any]:
        """Totals on file: governments, jurisdictions, meetings, decisions."""
        return tools.get_coverage_overview(ctx)

    @tool
    def search_documents(
        query: Annotated[str, Field(min_length=1, max_length=160)],
        government_id: GovId = None,
        document_type: Annotated[str | None, Field(description="agenda or minutes")] = None,
        start_date: Day = None,
        end_date: Day = None,
        cursor: str | None = None,
        limit: Annotated[int, Field(ge=1, le=20)] = 10,
    ) -> dict[str, Any]:
        """Search the text of agendas and minutes; results carry an excerpt and the document_url to read."""
        return tools.search_documents(ctx, query, government_id, document_type, start_date, end_date, cursor, limit)

    @tool
    def read_document_pages(
        document_url: Annotated[str, Field(description="document_url from search_documents or get_meeting")],
        start_page: Annotated[int, Field(ge=1)] = 1,
        end_page: Annotated[int | None, Field(ge=1, description="Inclusive; at most 10 pages per call")] = None,
    ) -> dict[str, Any]:
        """Read a page range of an agenda or minutes PDF as markdown, one '## Page N' section per page."""
        return tools.read_document_pages(ctx, document_url, start_page, end_page)

    @tool
    def find_help(
        place: Annotated[str, Field(description="jurisdiction_id, Census GEOID or Open Publica id of the person's city or county")],
        need: Annotated[str, Field(description="One of: " + ", ".join(help_tools.NEEDS))],
        latitude: Annotated[float | None, Field(ge=-90, le=90, description="Optional; used for this call only to sort by distance, never stored")] = None,
        longitude: Annotated[float | None, Field(ge=-180, le=180, description="Optional; with latitude")] = None,
        limit: Annotated[int, Field(ge=1, le=20)] = 5,
    ) -> dict[str, Any]:
        """Places that help with one need near a person (shelter, food, health care, women, pets, benefits), with 211/988."""
        return help_tools.find_help(ctx, place, need, latitude, longitude, limit)

    @tool
    def local_issue(
        place: Annotated[str, Field(description="jurisdiction_id, Census GEOID or Open Publica id of the city or county")],
        topic: Annotated[str, Field(description="One of: " + ", ".join(help_tools.ACTIVE_TOPICS))],
        limit: Annotated[int, Field(ge=1, le=10)] = 5,
        latitude: Annotated[float | None, Field(ge=-90, le=90, description="Optional, data-centers only: list sites nearest-first; used for this call only, never stored")] = None,
        longitude: Annotated[float | None, Field(ge=-180, le=180, description="Optional; with latitude")] = None,
    ) -> dict[str, Any]:
        """What a local government said, decided and scheduled on one topic, local groups, and who decides.

        For data-centers it also lists the data center sites in or near the place, with directions and each source's credit.
        """
        return help_tools.local_issue(ctx, place, topic, limit, latitude, longitude)

    @tool
    def get_service(
        place: Annotated[str, Field(description="jurisdiction_id, Census GEOID or Open Publica id of the city or county")],
        service: Annotated[str, Field(description="One of: " + ", ".join(help_tools.SERVICES))],
    ) -> dict[str, Any]:
        """The official page, steps, documents and fees for a public service here: 311, permits, trash, local code and more.

        Where we hold only the official link, it says there are no steps or fees here.

        For emergency_room, urgent_care or doctor it returns the 911 notice and each facility's own links to check a
        wait or book a visit (posted wait, online check-in, find care, phone), each with the date it was last checked.
        """
        return help_tools.get_service(ctx, place, service)

    @tool
    def get_directions(
        name: Annotated[str | None, Field(description="Place name, e.g. the shelter or city hall")] = None,
        address: Annotated[str | None, Field(description="Street address")] = None,
        city: Annotated[str | None, Field(description="City")] = None,
        state: Annotated[str | None, Field(description="State or 2-letter code")] = None,
        latitude: Annotated[float | None, Field(ge=-90, le=90, description="Destination latitude (with longitude)")] = None,
        longitude: Annotated[float | None, Field(ge=-180, le=180, description="Destination longitude")] = None,
        travel_mode: Annotated[str | None, Field(description="One of: " + ", ".join(actions.TRAVEL_MODES))] = None,
        purpose: Annotated[str | None, Field(description="Why they're going, for 'Know before you go' tips: meeting or appointment")] = None,
    ) -> dict[str, Any]:
        """A Google Maps directions link to a meeting place, shelter, clinic or site. No starting point is sent. With a
        purpose, adds 'Know before you go' tips; show them apart from anything the person forwards."""
        try:
            return actions.get_directions(name, address, city, state, latitude, longitude, travel_mode, purpose)
        except actions.ActionError as e:
            raise tools.ToolError(str(e)) from e

    @tool
    def contact_script(
        place: Annotated[str, Field(description="jurisdiction_id, Census GEOID or Open Publica id of the city or county")],
        topic: Annotated[str, Field(description="One of: " + ", ".join(help_tools.ACTIVE_TOPICS))],
        channel: Annotated[str, Field(description="One of: " + ", ".join(actions.CHANNELS))] = "call",
        official: Annotated[str | None, Field(description="Optional name or office to address, e.g. 'Mayor'")] = None,
    ) -> dict[str, Any]:
        """A standard call, text or email script to an official on one topic, with the next meeting's directions and
        (for calls) follow-up text and email links. Placeholders are left for the person's name and view; nothing is sent."""
        issue = help_tools.local_issue(ctx, place, topic, 3)
        try:
            return actions.contact_script(issue, channel, official)
        except actions.ActionError as e:
            raise tools.ToolError(str(e)) from e

    @tool
    def draft_letter(
        place: Annotated[str, Field(description="jurisdiction_id, Census GEOID or Open Publica id of the city or county")],
        meeting_id: Annotated[str | None, Field(description="A topic_upcoming_id (32 hex) or event_meeting_id (digits)")] = None,
        topic: Annotated[str | None, Field(description="Or one of: " + ", ".join(help_tools.ACTIVE_TOPICS))] = None,
        stance: Annotated[str | None, Field(description="The person's own view, in their words")] = None,
        points: Annotated[list[str] | None, Field(description="Up to 5 points the person wants made")] = None,
    ) -> dict[str, Any]:
        """A draft letter about an agenda item to a current official, at their official email only. The person edits
        and sends it themselves; the server never sends and never stores the draft, stance or points."""
        return conversions.draft_letter(ctx, place, meeting_id, topic, stance, points)

    @tool
    def call_script(
        place: Annotated[str, Field(description="jurisdiction_id, Census GEOID or Open Publica id of the city or county")],
        meeting_id: Annotated[str | None, Field(description="A topic_upcoming_id (32 hex) or event_meeting_id (digits)")] = None,
        topic: Annotated[str | None, Field(description="Or one of: " + ", ".join(help_tools.ACTIVE_TOPICS))] = None,
    ) -> dict[str, Any]:
        """A current official's office phone and a short script about an agenda item. The person calls themselves."""
        return conversions.call_script(ctx, place, meeting_id, topic)

    @tool
    def attend_meeting(
        meeting_id: Annotated[str, Field(description="A topic_upcoming_id (32 hex) or event_meeting_id (digits)")],
    ) -> dict[str, Any]:
        """When and where an upcoming meeting is, a directions link to the venue, and .ics, Google and Outlook
        add-to-calendar links. Missing time or place is said so, not filled in."""
        return conversions.attend_meeting(ctx, meeting_id)

    @tool
    def list_script_roles() -> dict[str, Any]:
        """The roles scripts are written for (who is speaking to whom), with their channels and sources."""
        return {"version": scripts.SCRIPTS_VERSION, "roles": scripts.roles()}

    @tool
    def get_script(
        role: Annotated[str, Field(description="One of: " + ", ".join(scripts.ROLES))],
        channel: Annotated[str | None, Field(description="A channel the role supports (see list_script_roles)")] = None,
        place: Annotated[str | None, Field(description="jurisdiction_id, Census GEOID or Open Publica id; needed for resident_to_official, optional for family_member (treatment nearby) and helping_someone_homeless (shelters nearby)")] = None,
        topic: Annotated[str | None, Field(description="For resident_to_official: one of " + ", ".join(help_tools.ACTIVE_TOPICS))] = None,
        need: Annotated[str | None, Field(description="For family_member: one of " + ", ".join(actions.FAMILY_NEEDS))] = None,
        official: Annotated[str | None, Field(description="For resident_to_official: optional name or office")] = None,
        include_guidance: Annotated[bool, Field(description="Return the guidance (steps, what to say, training links) in its own `guidance` block; false leaves it out")] = True,
    ) -> dict[str, Any]:
        """A standard script for a role: a resident contacting an official (call, text, email); a family member
        starting a conversation with a loved one about mental health or substance use (SAMHSA's guide, with helplines
        and nearby treatment); someone seeking support for themselves; a worker helping someone who is homeless
        (Homeless Training); a family member supporting a loved one in prison (Prison Fellowship, NRCCFI); or talking
        with family who disagree about a local issue (Braver Angels). Placeholders are left for what only the person
        can say; nothing is sent or stored. `script` is only the words to send or say: show `guidance` in its own
        panel and never paste guidance, sources or links from it into a message meant to be forwarded."""
        if role == "resident_to_official" and not (place and topic):
            raise tools.ToolError("resident_to_official needs a place and a topic.")
        try:
            return actions.get_script(
                role,
                channel,
                official=official,
                need=need,
                issue=(lambda: help_tools.local_issue(ctx, place, topic, 3)) if place and topic else None,
                help_for=(lambda n: help_tools.find_help(ctx, place, n)) if place else None,
                include_guidance=include_guidance,
            )
        except actions.ActionError as e:
            raise tools.ToolError(str(e)) from e

    return mcp


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--transport", choices=["stdio", "http"], default="stdio")
    p.add_argument("--host", default="127.0.0.1", help="http: interface to bind (use 0.0.0.0 behind a gateway)")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--version", action="version", version=__version__)
    args = p.parse_args(argv)
    server = build_server()
    if args.transport == "stdio":
        server.run(transport="stdio")
    else:
        import uvicorn

        from navigator_mcp.http_app import build_http_app

        # --proxy-headers off: the rate limiter reads X-Forwarded-For itself, only from MCP_TRUSTED_PROXIES.
        uvicorn.run(build_http_app(server, host=args.host), host=args.host, port=args.port, proxy_headers=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
