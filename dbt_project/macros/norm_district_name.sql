{% macro norm_district_name(expr) -%}
trim(regexp_replace(
    regexp_replace(
        regexp_replace(
            regexp_replace(
                regexp_replace(
                    regexp_replace(
                        regexp_replace(
                            regexp_replace(
                                regexp_replace(
                                    regexp_replace(
                                        regexp_replace(
                                            regexp_replace(
                                                regexp_replace(
                                                    regexp_replace(
                                                        regexp_replace(
                                                            replace(lower(trim({{ expr }})), '&', ' and '),
                                                            '(?:\m(?:no|number)\s*\.?|#)\s*(\d+)\M', ' \1 ', 'g'
                                                        ),
                                                        '\mmetropolitan\M', 'metro', 'g'
                                                    ),
                                                    '\mpark\s+and\s+rec(?:reation)?\M', 'park rec', 'g'
                                                ),
                                                '\mwater\s+and\s+san(?:itation)?\M', 'water san', 'g'
                                            ),
                                            '\mfire\s+protection\M', 'fire', 'g'
                                        ),
                                        '\munderground\s+water\s+conserv(?:ation|ancy)(?:\s+district)?\M', 'uwcd', 'g'
                                    ),
                                    '\mgroundwater\s+conserv(?:ation|ancy)(?:\s+district)?\M', 'gcd', 'g'
                                ),
                                '\mwater\s+control\s+and\s+improvement(?:\s+district)?\M', 'wcid', 'g'
                            ),
                            '\mmunicipal\s+water\s+supply(?:\s+district)?\M', 'mwsd', 'g'
                        ),
                        '\m(?:municipal|mun\.?)\s+water\s+district\M', 'mwd', 'g'
                    ),
                    '\mmunicipal\s+water\s+authority\M', 'mwa', 'g'
                ),
                '\mwater\s+authority\M', 'wa', 'g'
            ),
            '\mwater\s+district\M', 'wd', 'g'
        ),
        '\mdist\.?\M', 'district', 'g'
    ),
    '[^a-z0-9]+', ' ', 'g'
))
{%- endmacro %}
