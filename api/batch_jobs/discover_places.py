"""The governments Discover counts and searches: ``public.jurisdictions`` plus special districts (#3072, #4557).

Special districts (water, fire, transit, housing and other Census special-purpose governments) live in
``public.special_districts``, not in ``public.jurisdictions``. The Find channels row and its list of places with no
channel both read this one list, so their counts agree. Every special district is a government, and each keeps the
id it will carry when it joins jurisdictions (``special_district_<census_gov_id>``); its geoid is the Census id.
"""

from __future__ import annotations

from typing import Any

SPECIAL_DISTRICTS_SCRAPED = "bronze_jurisdictions_special_districts_scraped"

_JURISDICTIONS = """
    SELECT jurisdiction_id::text AS jurisdiction_id, jurisdiction_type::text AS jurisdiction_type,
           state_code::text AS state_code, geoid::text AS geoid, name::text AS name,
           website_url::text AS website_url, is_government
      FROM public.jurisdictions"""

_SPECIAL_DISTRICTS = """
    SELECT jurisdiction_id::text, 'special_district'::text, state_code::text, census_gov_id::text, name::text,
           website_url::text, true
      FROM public.special_districts
     WHERE NULLIF(census_gov_id, '') IS NOT NULL"""


def governments_sql(conn: Any) -> str:
    """A SELECT of jurisdiction_id, jurisdiction_type, state_code, geoid, name, website_url, is_government.

    Special districts join only when ``public.special_districts`` exists, so a small test database still works.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT to_regclass('public.special_districts') IS NOT NULL")
        row = cur.fetchone()
    if row and row[0]:
        return f"{_JURISDICTIONS}\n    UNION ALL{_SPECIAL_DISTRICTS}"
    return _JURISDICTIONS
