"""The OpenStates dump download streams to disk and resumes after a dropped connection (#2213). No network."""

from __future__ import annotations

import asyncio
from pathlib import Path

import httpx
from ingestion.openstates.download import stream_to_file
from loguru import logger

BODY = bytes(range(256)) * 4096  # 1 MiB of known bytes


class FlakyServer:
    """Serves BODY; the first request dies halfway, later ones honour Range."""

    def __init__(self, drops: int = 1) -> None:
        self.drops = drops
        self.ranges: list[str | None] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        rng = request.headers.get("range")
        self.ranges.append(rng)
        start = int(rng.split("=")[1].rstrip("-")) if rng else 0
        chunk = BODY[start:]
        if self.drops > 0:
            self.drops -= 1
            half = chunk[: len(chunk) // 2]

            async def broken():
                yield half
                raise httpx.RemoteProtocolError("Server disconnected")

            return httpx.Response(200 if not rng else 206, headers=self._headers(start, len(chunk)), content=broken())
        return httpx.Response(200 if not rng else 206, headers=self._headers(start, len(chunk)), content=chunk)

    @staticmethod
    def _headers(start: int, length: int) -> dict[str, str]:
        h = {"content-length": str(length)}
        if start:
            h["content-range"] = f"bytes {start}-{len(BODY) - 1}/{len(BODY)}"
        return h


async def _no_sleep(_s: float) -> None:
    return None


def test_resumes_after_a_dropped_connection(tmp_path: Path) -> None:
    server = FlakyServer(drops=1)
    out = tmp_path / "2026-12-public.pgdump"
    got = asyncio.run(
        stream_to_file(
            "https://data.openstates.org/postgres/monthly/2026-12-public.pgdump",
            out,
            bound=logger,
            transport=httpx.MockTransport(server.handler),
            sleep=_no_sleep,
        )
    )
    assert got == out
    assert out.read_bytes() == BODY
    assert not (tmp_path / "2026-12-public.pgdump.part").exists()
    assert server.ranges[0] is None and server.ranges[1] == f"bytes={len(BODY) // 2}-"


def test_gives_up_after_max_retries_and_keeps_the_part_file(tmp_path: Path) -> None:
    server = FlakyServer(drops=99)
    out = tmp_path / "x.pgdump"
    got = asyncio.run(
        stream_to_file(
            "https://data.openstates.org/x", out, bound=logger,
            transport=httpx.MockTransport(server.handler), sleep=_no_sleep, max_retries=2,
        )
    )
    assert got is None
    assert not out.exists()
    assert (tmp_path / "x.pgdump.part").exists()  # kept, so the next run resumes


def test_404_returns_none(tmp_path: Path) -> None:
    got = asyncio.run(
        stream_to_file(
            "https://data.openstates.org/missing", tmp_path / "m", bound=logger,
            transport=httpx.MockTransport(lambda r: httpx.Response(404)), sleep=_no_sleep,
        )
    )
    assert got is None
