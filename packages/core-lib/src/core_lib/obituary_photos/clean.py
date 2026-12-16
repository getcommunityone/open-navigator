"""Clean one uploaded obituary photo before it is stored (#3250).

``clean_photo(data, content_type)`` accepts JPEG, PNG or WebP of at most 5 MB, decodes it, re-encodes it from the pixels
only (so EXIF, GPS location, XMP and ICC metadata are dropped), turns it upright from its EXIF orientation first, and
shrinks it so neither side is over 1200 px. A photo that fails any check raises ``PhotoRejected`` with a reason a family
can read; the reason never quotes the file.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024
MAX_SIDE = 1200
# Refuse decompression bombs well before Pillow's own warning: 40 megapixels is far above any phone photo.
MAX_PIXELS = 40_000_000

ACCEPTED: dict[str, tuple[str, str]] = {
    # content type -> (Pillow format, file extension)
    "image/jpeg": ("JPEG", "jpg"),
    "image/png": ("PNG", "png"),
    "image/webp": ("WEBP", "webp"),
}


class PhotoRejected(ValueError):
    """The upload can't be used. The message is safe to show to the family."""


@dataclass(frozen=True)
class CleanPhoto:
    data: bytes
    content_type: str
    extension: str
    width: int
    height: int


def clean_photo(data: bytes, content_type: str) -> CleanPhoto:
    ctype = (content_type or "").split(";", 1)[0].strip().lower()
    if ctype == "image/jpg":
        ctype = "image/jpeg"
    if ctype not in ACCEPTED:
        raise PhotoRejected("The photo must be a JPEG, PNG or WebP file.")
    if not data:
        raise PhotoRejected("The photo file is empty.")
    if len(data) > MAX_BYTES:
        raise PhotoRejected("The photo must be 5 MB or smaller.")
    fmt, ext = ACCEPTED[ctype]
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format != fmt:
                raise PhotoRejected("The file's contents don't match its type.")
            if probe.width * probe.height > MAX_PIXELS:
                raise PhotoRejected("The photo is too large to process.")
            probe.load()
            img = ImageOps.exif_transpose(probe)
    except PhotoRejected:
        raise
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        SyntaxError,
    ) as exc:
        raise PhotoRejected("The photo couldn't be read.") from exc

    img.thumbnail((MAX_SIDE, MAX_SIDE))
    if fmt == "JPEG" and img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    elif img.mode not in ("RGB", "RGBA", "L", "LA"):
        img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

    # A fresh image from the pixels alone carries no metadata at all.
    bare = Image.frombytes(img.mode, img.size, img.tobytes())

    out = io.BytesIO()
    if fmt == "JPEG":
        bare.save(out, format="JPEG", quality=85, optimize=True)
    elif fmt == "PNG":
        bare.save(out, format="PNG", optimize=True)
    else:
        bare.save(out, format="WEBP", quality=85)
    return CleanPhoto(out.getvalue(), ctype, ext, bare.width, bare.height)
