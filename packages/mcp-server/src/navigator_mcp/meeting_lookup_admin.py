"""Local admin MCP server: the meeting lookup from a Claude chat, also from a phone through Remote Control (#3422).

    claude mcp add --scope user meeting-lookup -- "$PWD/.venv/bin/python" -m navigator_mcp.meeting_lookup_admin
    .venv/bin/python -m navigator_mcp.meeting_lookup_admin --check   # the database answers, the tools load

User scope and an absolute path (#3432): the default local scope only loads in the folder it was added from, so a
phone session started anywhere else had no meeting lookup tools.

Stdio only, on the owner's machine: it writes the local warehouse (OPEN_NAVIGATOR_DATABASE_URL from .env) and is NOT
part of the public, read-only Open Navigator MCP server. The logic lives in ``ingestion.meeting_lookup.assistant``
(tested in CI); this file only exposes it. No tool fetches Google: the owner opens each link and pastes the answer.
"""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

INSTRUCTIONS = """Meeting lookup: the top 5 local government meetings per state, topic and question (admin, local warehouse).

The loop:
1. meeting_lookup_next (count 5 by default): show the owner each item's state, topic, its numbered questions and its
   google_url as a link. One link per topic (7 per state), several at once, so the owner opens them in tabs.
2. The owner opens a link in Google AI Mode, copies the whole answer and pastes it into the chat. The owner pastes
   each answer; paste order doesn't matter.
3. meeting_lookup_submit with that item's state_code, topic and the text exactly as pasted. Lines read
   `Q<n> | place | body | date | link`. It returns at once with an answer_id; matching to our catalog runs in the
   background, and several submits can run together.
3b. If Google returns nothing for a topic link, call meeting_lookup_empty (state_code, topic): it returns one shorter
   link per question. Paste each answer with meeting_lookup_submit (proposition_slug), or record a question Google also
   finds nothing for with meeting_lookup_empty (state_code, topic, proposition_slug).
4. meeting_lookup_status shows when matching is done; meeting_lookup_report shows each question's found, matched and
   read counts and the not-found meetings. meeting_lookup_done lists the complete (state, topic) items with their
   counts, those still matching or in error, and topics done per state.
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
            int, Field(ge=1, le=20, description="How many topic links to return")
        ] = 5,
        state: Annotated[
            str | None,
            Field(description="Only this state (2-letter code); default Alabama first"),
        ] = None,
    ) -> dict[str, Any]:
        """The next unanswered (state, topic) items: one Google AI Mode link per topic, listing its questions Q1..Qn."""
        return _with_conn(assistant.next_units, count=count, state=state)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def meeting_lookup_submit(
        state_code: Annotated[str, Field(min_length=2, max_length=2)],
        text: Annotated[
            str,
            Field(
                min_length=1,
                max_length=500_000,
                description="Google's answer, exactly as pasted",
            ),
        ],
        topic: Annotated[
            str | None,
            Field(
                description="The topic id from meeting_lookup_next (one link per topic)"
            ),
        ] = None,
        proposition_slug: Annotated[
            str | None,
            Field(
                description="Only for an answer to one question (the older per-question form)"
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Store and parse the pasted topic answer (Q<n> | place | body | date | link lines) now; matching runs in the
        background. Returns the answer_id at once."""
        return _with_conn(
            assistant.submit, state_code, proposition_slug, text, topic=topic
        )

    @mcp.tool(annotations=WRITES, structured_output=True)
    def meeting_lookup_empty(
        state_code: Annotated[str, Field(min_length=2, max_length=2)],
        topic: Annotated[
            str | None,
            Field(description="The topic whose link Google returned nothing for"),
        ] = None,
        proposition_slug: Annotated[
            str | None,
            Field(description="One question Google found no meetings for"),
        ] = None,
    ) -> dict[str, Any]:
        """Google returned nothing. For a topic: records it and returns one shorter link per question. With
        proposition_slug: records that question as empty (the report shows "Google found none")."""
        return _with_conn(assistant.record_empty, state_code, topic, proposition_slug)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def meeting_lookup_rematch(
        answer_id: Annotated[int, Field(ge=1, description="The answer to match again")],
    ) -> dict[str, Any]:
        """Reset the answer's meetings to pending (parsed text kept) and match them again, in the background."""
        return _with_conn(assistant.rematch, answer_id)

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

    @mcp.tool(annotations=READS, structured_output=True)
    def meeting_lookup_done(
        state: Annotated[
            str | None,
            Field(description="Only this state (2-letter code); default every state"),
        ] = None,
    ) -> dict[str, Any]:
        """The complete (state, topic) items (answered, matching finished) with found, matched and read counts; those
        still matching or in error; and topics done out of 7 per state."""
        return _with_conn(assistant.completed, state)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def meeting_lookup_queue(
        state_code: Annotated[str, Field(min_length=2, max_length=2)],
    ) -> dict[str, Any]:
        """Write the state's matched, unread meetings as an audio_extract batch meetings file. Starts no run."""
        return _with_conn(assistant.queue, state_code)

    return mcp


def check() -> int:
    """Print what a phone session would need: the tools load and the warehouse answers. Exit 1 with the reason."""
    import asyncio
    import os

    from dotenv import load_dotenv

    load_dotenv()
    tools = [t.name for t in asyncio.run(build_server().list_tools())]
    print("Tools:", ", ".join(tools))
    if not os.environ.get("OPEN_NAVIGATOR_DATABASE_URL"):
        print(
            "FAIL: OPEN_NAVIGATOR_DATABASE_URL is not set (add it to .env in the repository root)."
        )
        return 1
    try:
        from ingestion.meeting_lookup import store

        with store.connect() as conn:
            store.ensure_tables(conn)
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM bronze.bronze_meeting_lookup_answer")
                answers = cur.fetchone()[0]
    except Exception as exc:  # noqa: BLE001 - the reason is the output
        print(f"FAIL: the warehouse did not answer: {exc}")
        return 1
    print(f"OK: warehouse answers, {answers} pasted answers stored.")
    return 0


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="Meeting lookup admin MCP server (stdio)"
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check the tools load and the warehouse answers, then exit",
    )
    if parser.parse_args(argv).check:
        return check()
    build_server().run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
