"""Local admin MCP server: the meeting lookup from a Claude chat, also from a phone through Remote Control (#3422).

    claude mcp add meeting-lookup -- .venv/bin/python -m navigator_mcp.meeting_lookup_admin

Stdio only, on the owner's machine: it writes the local warehouse (OPEN_NAVIGATOR_DATABASE_URL from .env) and is NOT
part of the public, read-only Open Navigator MCP server. The logic lives in ``ingestion.meeting_lookup.assistant``
(tested in CI); this file only exposes it. No tool fetches Google: the owner opens each link and pastes the answer.
"""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

INSTRUCTIONS = """Meeting lookup: the top 5 local government meetings per state and question (admin, local warehouse).

The loop:
1. meeting_lookup_next (count 5 by default): show the owner each pair's state, plain question and its google_url as a
   link. Several at once, so the owner opens them in tabs.
2. The owner opens a link in Google AI Mode, copies the whole answer and pastes it into the chat, in any order.
3. meeting_lookup_submit with that pair's state_code, proposition_slug and the text exactly as pasted. It returns at
   once with an answer_id; matching to our catalog runs in the background, and several submits can run together.
4. meeting_lookup_status shows when matching is done; meeting_lookup_report shows each question's found, matched and
   read counts and the not-found meetings.
5. meeting_lookup_queue writes the matched, unread meetings for a state as a meetings file. It never starts a run:
   a paid read needs the owner's yes.

Never fetch Google or any search engine yourself."""

READS = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
WRITES = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False
)


def _with_conn(fn, *args: Any, **kwargs: Any) -> dict[str, Any]:
    from dotenv import load_dotenv
    from ingestion.meeting_lookup import store

    load_dotenv()
    with store.connect() as conn:
        store.ensure_tables(conn)
        return fn(conn, *args, **kwargs)


def build_server() -> MCPServer:
    from ingestion.meeting_lookup import assistant

    mcp = MCPServer(name="Meeting lookup (admin)", instructions=INSTRUCTIONS)

    @mcp.tool(annotations=READS, structured_output=True)
    def meeting_lookup_next(
        count: Annotated[
            int, Field(ge=1, le=20, description="How many pairs to return")
        ] = 5,
        state: Annotated[
            str | None,
            Field(description="Only this state (2-letter code); default Alabama first"),
        ] = None,
    ) -> dict[str, Any]:
        """The next unanswered (state, question) pairs, each with its plain question and a Google AI Mode link."""
        return _with_conn(assistant.next_pairs, count=count, state=state)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def meeting_lookup_submit(
        state_code: Annotated[str, Field(min_length=2, max_length=2)],
        proposition_slug: Annotated[str, Field(min_length=1)],
        text: Annotated[
            str,
            Field(
                min_length=1,
                max_length=500_000,
                description="Google's answer, exactly as pasted",
            ),
        ],
    ) -> dict[str, Any]:
        """Store and parse the pasted answer now; matching runs in the background. Returns the answer_id at once."""
        return _with_conn(assistant.submit, state_code, proposition_slug, text)

    @mcp.tool(annotations=READS, structured_output=True)
    def meeting_lookup_status(
        answer_id: Annotated[
            int | None,
            Field(description="One answer, or leave out for the recent ones"),
        ] = None,
    ) -> dict[str, Any]:
        """Whether each pasted answer is still matching, and its matched and read counts."""
        return _with_conn(assistant.status, answer_id)

    @mcp.tool(annotations=READS, structured_output=True)
    def meeting_lookup_report(
        state_code: Annotated[str, Field(min_length=2, max_length=2)],
    ) -> dict[str, Any]:
        """Per question for a state: found, matched and read counts, and the not-found meetings for discovery."""
        return _with_conn(assistant.report, state_code)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def meeting_lookup_queue(
        state_code: Annotated[str, Field(min_length=2, max_length=2)],
    ) -> dict[str, Any]:
        """Write the state's matched, unread meetings as an audio_extract batch meetings file. Starts no run."""
        return _with_conn(assistant.queue, state_code)

    return mcp


def main() -> int:
    build_server().run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
