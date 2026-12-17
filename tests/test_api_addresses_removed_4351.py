"""#4351: no served answer names a parcel owner or searches by that name."""

from __future__ import annotations

import json


def test_the_api_has_no_address_route_and_names_no_owner() -> None:
    from api.main import app

    spec = app.openapi()
    paths = list(spec.get("paths") or {})
    assert [p for p in paths if p.startswith("/api/addresses")] == []
    served = json.dumps(spec)
    assert "owner_name" not in served
    assert "owner_q" not in served
