"""Obituary photos (#3250): clean an upload (``clean_photo``) and keep it privately (``PhotoStore``).

Design: ``web_docs/docs/development/obituary-module.md`` ("Photos").
"""

from core_lib.obituary_photos.clean import (
    ACCEPTED,
    MAX_BYTES,
    MAX_SIDE,
    CleanPhoto,
    PhotoRejected,
    clean_photo,
)
from core_lib.obituary_photos.store import (
    STORES,
    FakePhotoStore,
    PhotoStore,
    PhotoStoreConfigError,
    get_photo_store,
    photo_filename,
)

__all__ = [
    "ACCEPTED",
    "MAX_BYTES",
    "MAX_SIDE",
    "STORES",
    "CleanPhoto",
    "FakePhotoStore",
    "PhotoRejected",
    "PhotoStore",
    "PhotoStoreConfigError",
    "clean_photo",
    "get_photo_store",
    "photo_filename",
]
