"""The old bridge logo is gone, and a shared link shows the C1 circle (#6031)."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PUBLIC = REPO / "web_app" / "public"


def test_no_old_logo_file_comes_back():
    # every copy of the bridge drawing was a file of this name; the C1 circles are .svg and .png
    skip = {"node_modules", ".git", ".venv"}
    places = (REPO / "web_app", REPO / "web_docs")
    found = [
        str(p.relative_to(REPO))
        for place in places
        for pattern in (
            "public/communityone_logo.jpg",
            "*/public/communityone_logo.jpg",
            "static/img/communityone_logo.jpg",
        )
        for p in place.glob(pattern)
        if not skip & set(p.parts)
    ]
    assert found == []


def test_the_sharing_picture_is_the_c1_circle():
    # the same bytes, whether Git LFS downloaded the pictures or left its pointers
    assert (PUBLIC / "communityone_logo_512.png").read_bytes() == (
        PUBLIC / "communityone_icon_512.png"
    ).read_bytes()
    index = (REPO / "web_app" / "index.html").read_text()
    assert index.count("communityone_logo_512.png") >= 3
