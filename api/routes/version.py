"""`GET /api/version`: which release is running, from which commit, on which copy of the data (#3594).

Not in the response cache: the answer is cheap, and a cached `data_version` would lag the publish it reports.
"""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from api.data_version import served_data_version
from api.version import app_commit, app_version

router = APIRouter(tags=["health"])


class VersionResponse(BaseModel):
    version: str = Field(description='The release tag the build came from (`v1.0.0`), a describe string, or "dev".')
    commit: str | None = Field(description="Short commit sha of the build, or null when the build didn't record it.")
    data_version: str | None = Field(
        description="Hash of the served tables' write counts (api.data_version), or null when it can't be read."
    )


@router.get("/version", response_model=VersionResponse)
async def get_version() -> VersionResponse:
    """The running release, its commit and the served data's version."""
    return VersionResponse(version=app_version(), commit=app_commit(), data_version=await served_data_version())
