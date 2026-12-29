"""organization_profile is small enough for Neon; the full master is not (#1076)."""

from hosting.neon.sync_public_to_neon import CIVIC_SERVING, NON_SERVING


def test_organization_profile_is_allow_listed_and_the_full_master_is_not():
    assert "organization_profile" in CIVIC_SERVING
    assert "organization_profile" not in NON_SERVING
    assert "mdm_organization" in NON_SERVING
    assert "mdm_organization" not in CIVIC_SERVING
