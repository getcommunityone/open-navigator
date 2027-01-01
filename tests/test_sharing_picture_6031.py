"""A shared link shows the C1 circle, not the old bridge logo (#6031)."""

from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PUBLIC = REPO / "web_app" / "public"


def test_the_sharing_picture_is_the_c1_circle():
    # the same bytes, whether Git LFS downloaded the pictures or left its pointers
    sharing = (PUBLIC / "communityone_logo_512.png").read_bytes()
    assert sharing == (PUBLIC / "communityone_icon_512.png").read_bytes()
    index = (REPO / "web_app" / "index.html").read_text()
    assert index.count("communityone_logo_512.png") >= 3
