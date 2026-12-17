"""Local admin MCP server: the meeting lookup from a Claude chat, also from a phone through Remote Control (#3422).

    claude mcp add --scope user meeting-lookup -- "$PWD/.venv/bin/python" -m navigator_mcp.meeting_lookup_admin
    .venv/bin/python -m navigator_mcp.meeting_lookup_admin --check   # the database answers, the tools load

User scope and an absolute path (#3432): the default local scope only loads in the folder it was added from, so a
phone session started anywhere else had no meeting lookup tools.

Stdio only, on the owner's machine: it writes the local warehouse (OPEN_NAVIGATOR_DATABASE_URL from .env) and is NOT
part of the public, read-only CommunityOne Navigator MCP server. The logic lives in ``ingestion.meeting_lookup.assistant``
(tested in CI); this file only exposes it. No tool fetches Google: the owner opens each link and pastes the answer.
"""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

INSTRUCTIONS = """Meeting lookup: the top 10 local government meetings per state, topic and question (admin, local warehouse).

The loop, one question at a time (#3438). Google AI Mode often refuses a whole-topic prompt, so walk the owner through
short per-question links:
1. meeting_lookup_step: show the owner the item's step (for example "Access to health care, 3 of 5"), its question
   in plain words and its google_url as one link. Nothing else; the owner is often on a phone.
2. The owner opens it in Google AI Mode, copies the whole answer and pastes it into the chat.
3. meeting_lookup_submit with the item's state_code, the text exactly as pasted and proposition_slug = the item's
   slug. If Google found nothing ("none", "no response available", 0 results), meeting_lookup_empty (state_code,
   proposition_slug = slug). If the owner pastes the same answer twice, don't submit it again.
4. Say in a line or two what matched (meeting_lookup_status shows when matching is done), then meeting_lookup_step
   again for the next link.

Also:
- meeting_lookup_next gives up to 5 whole-topic links at once, for tabs, when Google answers them.
- meeting_lookup_report shows each question's found, matched and read counts and the not-found meetings;
  meeting_lookup_done lists the complete (state, topic) items.
- meeting_lookup_set_aside (answer_id, reason) marks a test or mistaken answer void. Nothing is deleted; it stops
  counting as answered and its meetings leave the report and the queue.
- meeting_lookup_queue writes the matched, unread meetings for a state as a meetings file. It never starts a run:
  a paid read needs the owner's yes.

Facebook meetings (#3465, owner's rule in AGENTS.md):
- facebook_meetings lists a state's lookup meetings we hold no recording of. The owner finds each video on the
  government's Facebook page and gives you its link.
- facebook_download saves that one video (url, jurisdiction_id, meeting_date, meeting_lookup_id). One call per link
  the owner gave; never loop it over a list or go looking for videos yourself. If it reports a login wall, bot check,
  403 or 429, stop and tell the owner.

Never fetch Google or any search engine yourself."""

READS = ToolAnnotations(
    readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
)
WRITES = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False
)
FETCHES = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=True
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

    @mcp.tool(annotations=READS, structured_output=True)
    def meeting_lookup_step(
        state: Annotated[
            str | None,
            Field(description="Only this state (2-letter code); default Alabama first"),
        ] = None,
    ) -> dict[str, Any]:
        """The one next unanswered question: its step label, question, short Google AI Mode link and slug."""
        return _with_conn(assistant.next_question, state=state)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def meeting_lookup_set_aside(
        answer_id: Annotated[int, Field(ge=1, description="The answer to set aside")],
        reason: Annotated[
            str, Field(min_length=1, max_length=500, description="Why, in a few words")
        ],
    ) -> dict[str, Any]:
        """Mark a test or mistaken answer void. Nothing is deleted: it stops counting as answered and its meetings
        leave the report, the done list and the queue."""
        return _with_conn(assistant.set_aside, answer_id, reason)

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

    @mcp.tool(annotations=READS, structured_output=True)
    def facebook_meetings(
        state_code: Annotated[str, Field(min_length=2, max_length=2)],
    ) -> dict[str, Any]:
        """The state's lookup meetings we hold no recording of (#3465): place, body, date, Google's link and the
        jurisdiction_id. The owner finds each one's video on the government's Facebook page and saves it with
        facebook_download, one at a time."""
        from ingestion.manual_recording import store as rec

        def run(conn: Any) -> dict[str, Any]:
            rec.ensure_table(conn)
            rows = rec.unheld_meetings(conn, state_code)
            return {
                "state_code": state_code.upper(),
                "count": len(rows),
                "meetings": rows,
            }

        return _with_conn(run)

    @mcp.tool(annotations=FETCHES, structured_output=True)
    def facebook_download(
        url: Annotated[
            str,
            Field(
                description="One public Facebook video link the owner gave (not a page or post)"
            ),
        ],
        jurisdiction_id: Annotated[
            str, Field(description="The government whose meeting it is")
        ],
        meeting_date: Annotated[
            str, Field(description="The meeting's date, YYYY-MM-DD")
        ],
        meeting_lookup_id: Annotated[
            int | None,
            Field(description="The facebook_meetings row it answers, if any"),
        ] = None,
    ) -> dict[str, Any]:
        """Save one public Facebook meeting video's audio for the paid reader (#3465). Only for a link the owner
        gave, one call per video; never loop it over a list. Logged off; a login wall, bot check, 403 or 429 stops it."""
        from datetime import date

        from ingestion.manual_recording import facebook

        def run(conn: Any) -> dict[str, Any]:
            try:
                return facebook.download(
                    conn,
                    url,
                    jurisdiction_id,
                    date.fromisoformat(meeting_date),
                    meeting_lookup_id,
                )
            except (facebook.NotOneVideo, facebook.StopFetch, ValueError) as e:
                return {"saved": False, "reason": str(e)}

        return _with_conn(run)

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
