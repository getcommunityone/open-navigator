"""A name told by the shape of the words, with no list of first names behind it (#5889). Every name here is made up."""

from __future__ import annotations

import pytest
from core_lib.privacy.name_shapes import names_somebody


@pytest.mark.parametrize("text", [
    "Renewal of a part-time agreement for Donnalee Roewood - Personal Property Appraiser to be funded by the county",
    "Notice of Intent – 85 Mill Road – Mico Roewood – Construct new commercial building",
    "Revised Purchasing Policy - Purchasing Manager, Taralynne Roewood",
    "Report on Budget Recommendation for HEIC (Khushal & Carol)",
    "GIS right of way (Nancy/Declan)",
    "Proposal for park weather station (Greg)",
    "Police department heating contract (PWD Roewood)",
    "Contract Intake Log (City Clerk Roewood)",
    "Road Salt Management Plan (GREG)",
    "Affordable Housing- Attorney Roewood",
    "Renewal of the office lease at City Hall for Congressman Mark Roewood's staff",
    "Policy Exemption - Holden - Snow Retention System",
    "Rezoning Request for Schrock, Town of Testville, to Rezone 84 Acres",
    "Roewood - Provide an update on plans for the park",
    "Zoning Ordinance Map Amendment, Krzyroewood",
    "Roewood; Conditional use for a shop on the mill road",
    "COZ-2026-0005 Roewood Rezone",
    "Send the subcommittee to Youngroe's class on art policy",
    "Healthy Brain Road Map Grant Update- Roewood",
    "Grant Funding: Jerry/Alex/Jensen",
    'Resolution - Antoinette "Macky" Roewood',
    "Trails Project List, Louis to provide updates on projects",
    "An update from Declan about the library project",
])  # fmt: skip
def test_a_persons_name_is_seen(text: str) -> None:
    assert names_somebody(text)


@pytest.mark.parametrize("text", [
    "Parking times on Lane Park Road",
    "Street acceptance of Caldwell Mill Trace",
    "Resolution of the City of Mount Pleasant to join the water agreement",
    "Interlocal agreement with San Mateo County for library services",
    "Oak Tree Road Special Improvement District (SID)",
    "Amendment to the Code of Ordinances (First Reading)",
    "Contract with Burns & McDonnell Engineering Company for the water plant",
    "Purchase of a 2027 Ford F-150 Pickup Truck for the street division",
    "Public Hearing - Amendments to the Master Plan",
    "Grant from the State of New York for Fort Myers Beach (January)",
    "Resolution to join the water agreement with the state, Texas",
    "Public hearing on the City of Mount Pleasant rezoning and the airport annexation",
    "Update on the paving budget (Fire Station)",
])  # fmt: skip
def test_a_place_a_firm_or_a_heading_is_not_a_person(text: str) -> None:
    assert not names_somebody(text)
