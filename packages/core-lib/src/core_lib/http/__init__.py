"""HTTP client primitives.

The async client (and its aiolimiter dependency) loads only when it's used, so code that needs just the
user-agent helpers, such as the API's website-lookup checks (#2766), imports without it.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .user_agent import USER_AGENT, default_user_agent, honest_user_agent

if TYPE_CHECKING:
    from .client import BaseAsyncClient, HttpClientConfig

__all__ = ["USER_AGENT", "BaseAsyncClient", "HttpClientConfig", "default_user_agent", "honest_user_agent"]


def __getattr__(name: str) -> Any:
    if name in ("BaseAsyncClient", "HttpClientConfig"):
        from . import client

        return getattr(client, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
