"""Local admin MCP server: run the Google website lookup from a Claude chat (#2798).

    claude mcp add website-lookup -- .venv/bin/python -m navigator_mcp.lookup_admin

Stdio only, on the owner's machine: it writes the local warehouse (OPEN_NAVIGATOR_DATABASE_URL from .env) and is NOT
part of the public, read-only CommunityOne Navigator MCP server. The logic lives in ``ingestion.website_lookup.assistant``
(tested in CI); this file only exposes it. No tool fetches Google: the owner opens the link and pastes the answer.
"""

from __future__ import annotations

from typing import Annotated, Any

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations
from pydantic import Field

INSTRUCTIONS = """Website lookup for governments with no official website (admin, local warehouse).

The loop, one batch at a time:
1. lookup_next_batch: show the owner the batch number, how many places, and the google_url as a link to click.
2. The owner opens it in Google AI Mode, copies the whole answer and pastes it into the chat.
3. lookup_submit_answer with that batch_no and the pasted text, exactly as pasted. It checks every website (about a
   minute for a batch) and reports each place.
4. lookup_review_queue, judge each passed site from its final_url, page_title and page_excerpt, then
   lookup_record_reviews. official = the government's own site; not_official = tourism, chamber, news, campaign,
   school, directory or another place with the same name; unsure = can't tell.
5. Give a short summary (verified, rejected by reason, reviewed official / not official) and offer the next batch.

Never fetch Google or any search engine yourself. Don't change a verdict the owner set (the store refuses anyway)."""

READS = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITES = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=True)


def _with_conn(fn, *args: Any, **kwargs: Any) -> dict[str, Any]:
    from dotenv import load_dotenv
    from ingestion.website_lookup import store

    load_dotenv()
    with store.connect() as conn:
        store.ensure_tables(conn)
        return fn(conn, *args, **kwargs)


def build_server() -> MCPServer:
    from ingestion.website_lookup import assistant

    mcp = MCPServer(name="Website lookup (admin)", instructions=INSTRUCTIONS)

    @mcp.tool(annotations=READS, structured_output=True)
    def lookup_next_batch(
        after: Annotated[int, Field(ge=0, description="Start after this batch number (0 = the first to-do batch)")] = 0,
    ) -> dict[str, Any]:
        """The next to-do batch: its places (others' covered places left out) and the Google AI Mode link to open."""
        return _with_conn(assistant.next_batch, after=after)

    @mcp.tool(annotations=READS, structured_output=True)
    def lookup_batch(batch_no: Annotated[int, Field(ge=1)]) -> dict[str, Any]:
        """One batch by number: its places and Google link (to redo or revisit a batch)."""
        return _with_conn(assistant.batch_view, batch_no)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def lookup_submit_answer(
        batch_no: Annotated[int, Field(ge=1)],
        text: Annotated[str, Field(min_length=1, max_length=500_000, description="Google's answer, exactly as pasted")],
    ) -> dict[str, Any]:
        """Store the pasted answer for a batch, check each website (about a minute), and report each place."""
        return _with_conn(assistant.submit_answer, batch_no, text)

    @mcp.tool(annotations=READS, structured_output=True)
    def lookup_batch_report(batch_no: Annotated[int, Field(ge=1)]) -> dict[str, Any]:
        """Each place's latest answer and check result for a batch, with counts and the sites that passed."""
        return _with_conn(assistant.batch_report, batch_no)

    @mcp.tool(annotations=READS, structured_output=True)
    def lookup_review_queue(limit: Annotated[int, Field(ge=1, le=200)] = 50) -> dict[str, Any]:
        """Sites that passed the checks and have no review yet, with final URL, page title and excerpt."""
        return _with_conn(assistant.review_queue, limit=limit)

    @mcp.tool(annotations=WRITES, structured_output=True)
    def lookup_record_reviews(
        items: Annotated[
            list[dict[str, str]],
            Field(description='[{"jurisdiction_id": "...", "verdict": "official|not_official|unsure", "reason": "..."}]'),
        ],
    ) -> dict[str, Any]:
        """Record Claude's verdicts. An owner's verdict is never overwritten; bad rows are listed, not written."""
        return _with_conn(assistant.record_reviews, items)

    return mcp


def main() -> int:
    build_server().run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
