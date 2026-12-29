"""#5551: a date in a meeting's title is not a street address. Every name and address here is made up."""

from __future__ import annotations

import pytest

from core_lib.privacy import default_redactor


@pytest.mark.parametrize(
    "said",
    [
        "5-26-26 Example County Fiscal Court Meeting",
        "05/26/2026 Federal Way City Council - Special Meeting",
        "2026-05-26 Example County Fiscal Court",
        "May 21, 2026 Example County Commissioners Court Meeting",
        "September 15th, 2026 Commissioners Court",
        "August 27,  2026  Example County Fiscal Court Meeting",
        "Feb 24 2026 Example Ridge City Council Meeting",
    ],
)
def test_a_date_is_not_a_house_number(said: str) -> None:
    """#5551: a county's "Fiscal Court" after a date read as a street."""
    assert default_redactor().redact(said) == said


@pytest.mark.parametrize(
    "said, served",
    [
        ("5-26-26 4127 Elmwood Drive hearing", "5-26-26 (address removed) hearing"),
        ("May 21, 2026 4127 Elmwood Drive hearing", "May 21, 2026 (address removed) hearing"),
        ("Hearing on May 21, 2026 at 4127 Elmwood Drive", "Hearing on May 21, 2026 at (address removed)"),
        ("2026 Elmwood Drive demolition ordered", "(address removed) demolition ordered"),
    ],
)
def test_an_address_after_a_date_is_still_removed(said: str, served: str) -> None:
    assert default_redactor().redact(said) == served
