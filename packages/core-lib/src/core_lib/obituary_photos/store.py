"""Where obituary photos are kept (#3250): a ``PhotoStore`` picked by ``OBITUARY_PHOTO_STORE``.

The store is private: the public API serves photos from its own route, never from a storage link, so storage can move
(Drive now, blob storage later) without breaking anyone's links.

* ``put(obituary_id, data, content_type) -> key``: saves ``<obituary_id>.<ext>`` and returns the storage key.
* ``get(key) -> bytes``: the stored bytes (``KeyError`` when missing).
* ``archive(key)``: moves the file aside (Drive: the ``archived/`` folder). Nothing is ever deleted.

``FakePhotoStore`` keeps files in memory for tests. ``DrivePhotoStore`` (the shared drive with ``published/`` and
``archived/`` folders) is the next slice; until it exists, ``OBITUARY_PHOTO_STORE=drive`` raises
``PhotoStoreConfigError`` rather than falling back silently.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from typing import Protocol

from core_lib.obituary_photos.clean import ACCEPTED

STORES: tuple[str, ...] = ("fake", "drive")
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class PhotoStoreConfigError(ValueError):
    """``OBITUARY_PHOTO_STORE`` names no usable store. The message names the setting, never a credential."""


class PhotoStore(Protocol):
    name: str

    def put(self, obituary_id: str, data: bytes, content_type: str) -> str: ...

    def get(self, key: str) -> bytes: ...

    def archive(self, key: str) -> None: ...


def photo_filename(obituary_id: str, content_type: str) -> str:
    """``<obituary_id>.<ext>`` for a cleaned photo; refuses an id that could name a path."""
    if not _ID.match(obituary_id or ""):
        raise ValueError("obituary_id must be 1-64 letters, digits, '-' or '_'")
    if content_type not in ACCEPTED:
        raise ValueError("content_type must be image/jpeg, image/png or image/webp")
    return f"{obituary_id}.{ACCEPTED[content_type][1]}"


class FakePhotoStore:
    """Tests: files in memory under ``published/<name>`` and, once archived, ``archived/<name>``."""

    name = "fake"

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    def put(self, obituary_id: str, data: bytes, content_type: str) -> str:
        filename = photo_filename(obituary_id, content_type)
        for folder in ("published", "archived"):
            self.files.pop(f"{folder}/{filename}", None)
        key = f"published/{filename}"
        self.files[key] = data
        return key

    def get(self, key: str) -> bytes:
        return self.files[key]

    def archive(self, key: str) -> None:
        if not key.startswith("published/"):
            return
        data = self.files.pop(key)
        self.files["archived/" + key.split("/", 1)[1]] = data


def get_photo_store(env: Mapping[str, str] | None = None) -> PhotoStore:
    env = os.environ if env is None else env
    choice = (env.get("OBITUARY_PHOTO_STORE") or "fake").strip().lower()
    if choice not in STORES:
        raise PhotoStoreConfigError(
            f"OBITUARY_PHOTO_STORE must be one of {', '.join(STORES)}"
        )
    if choice == "drive":
        raise PhotoStoreConfigError(
            "OBITUARY_PHOTO_STORE=drive is not built yet (#3250); use fake"
        )
    return FakePhotoStore()
