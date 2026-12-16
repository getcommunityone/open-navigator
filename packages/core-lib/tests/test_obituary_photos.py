"""#3250: obituary photo cleaning and the fake store. Images are generated in the test; nothing touches Drive."""

from __future__ import annotations

import io

import pytest
from core_lib.obituary_photos import (
    MAX_BYTES,
    FakePhotoStore,
    PhotoRejected,
    PhotoStoreConfigError,
    clean_photo,
    get_photo_store,
    photo_filename,
)
from PIL import Image


def _image(
    fmt: str,
    size: tuple[int, int] = (2400, 1600),
    *,
    exif: bool = False,
    mode: str = "RGB",
) -> bytes:
    img = Image.new(mode, size, (200, 120, 40) if mode == "RGB" else None)
    out = io.BytesIO()
    kwargs: dict = {}
    if exif:
        ex = Image.Exif()
        ex[0x010F] = "PhoneMaker"  # Make
        ex[0x0112] = 6  # Orientation: rotate 90 CW to view
        gps = {1: "N", 2: (33.0, 12.0, 0.0), 3: "W", 4: (87.0, 34.0, 0.0)}
        ex[0x8825] = gps
        kwargs["exif"] = ex.tobytes()
    img.save(out, format=fmt, **kwargs)
    return out.getvalue()


@pytest.mark.parametrize(
    ("fmt", "ctype", "ext"),
    [
        ("JPEG", "image/jpeg", "jpg"),
        ("PNG", "image/png", "png"),
        ("WEBP", "image/webp", "webp"),
    ],
)
def test_resizes_to_1200_and_keeps_type(fmt: str, ctype: str, ext: str) -> None:
    got = clean_photo(_image(fmt), ctype)
    assert (got.width, got.height) == (1200, 800)
    assert got.content_type == ctype and got.extension == ext
    with Image.open(io.BytesIO(got.data)) as img:
        assert img.format == fmt and max(img.size) == 1200


def test_small_photo_is_not_enlarged() -> None:
    got = clean_photo(_image("PNG", (300, 400)), "image/png")
    assert (got.width, got.height) == (300, 400)


def test_exif_and_gps_are_stripped_and_orientation_applied() -> None:
    raw = _image("JPEG", (1000, 500), exif=True)
    with Image.open(io.BytesIO(raw)) as before:
        assert before.getexif().get(0x8825)  # the fixture really carries GPS
    got = clean_photo(raw, "image/jpeg")
    with Image.open(io.BytesIO(got.data)) as img:
        assert not img.getexif()
        assert "exif" not in img.info
        assert b"PhoneMaker" not in got.data
    assert (got.width, got.height) == (500, 1000)  # turned upright


def test_png_keeps_transparency() -> None:
    got = clean_photo(_image("PNG", (100, 100), mode="RGBA"), "image/png")
    with Image.open(io.BytesIO(got.data)) as img:
        assert img.mode == "RGBA"


@pytest.mark.parametrize(
    ("data", "ctype", "reason"),
    [
        (b"GIF89a", "image/gif", "JPEG, PNG or WebP"),
        (b"", "image/png", "empty"),
        (b"\x00" * (MAX_BYTES + 1), "image/png", "5 MB"),
        (b"not an image at all", "image/jpeg", "couldn't be read"),
    ],
)
def test_rejections(data: bytes, ctype: str, reason: str) -> None:
    with pytest.raises(PhotoRejected, match=reason):
        clean_photo(data, ctype)


def test_type_must_match_contents() -> None:
    with pytest.raises(PhotoRejected, match="match"):
        clean_photo(_image("PNG", (50, 50)), "image/jpeg")


def test_image_jpg_alias_and_parameters_accepted() -> None:
    assert (
        clean_photo(_image("JPEG", (50, 50)), "image/jpg; charset=binary").content_type
        == "image/jpeg"
    )


def test_filename_refuses_path_like_ids() -> None:
    assert photo_filename("obit-123", "image/webp") == "obit-123.webp"
    for bad in ("../etc", "a/b", "", "x" * 65):
        with pytest.raises(ValueError):
            photo_filename(bad, "image/png")


def test_fake_store_put_get_archive_never_deletes() -> None:
    store = FakePhotoStore()
    key = store.put("obit-1", b"jpegbytes", "image/jpeg")
    assert key == "published/obit-1.jpg" and store.get(key) == b"jpegbytes"
    store.archive(key)
    assert "published/obit-1.jpg" not in store.files
    assert store.get("archived/obit-1.jpg") == b"jpegbytes"
    # A new upload for the same notice replaces both copies with one published file.
    key2 = store.put("obit-1", b"png", "image/png")
    assert key2 == "published/obit-1.png"
    with pytest.raises(KeyError):
        store.get("missing")


def test_store_setting() -> None:
    assert get_photo_store({}).name == "fake"
    with pytest.raises(PhotoStoreConfigError, match="not built yet"):
        get_photo_store({"OBITUARY_PHOTO_STORE": "drive"})
    with pytest.raises(PhotoStoreConfigError, match="must be one of"):
        get_photo_store({"OBITUARY_PHOTO_STORE": "s3"})
