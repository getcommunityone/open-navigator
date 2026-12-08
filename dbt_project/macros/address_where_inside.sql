{% macro address_where_inside(col) -%}
{#-
    Where inside the building (#2581): the suite, floor, unit, room or named building that the source wrote into
    the address, as written ("Suite 201", "2nd Floor", "North Pavilion"). Null when the address names none.
    Nothing is inferred. Two rules, the first match wins:
      1. a unit keyword (suite, ste, unit, room, rm, bldg, building, floor, level, fl before a number, #) followed
         by a short code or number, or an ordinal floor ("2nd Floor", "Ground Level"), through the end;
      2. a final comma part with no digits that names a building, pavilion, tower, annex or wing.
-#}
nullif(btrim(coalesce(
    substring({{ col }} from '(?i)[,\s]((?:(?:suite|ste|unit|room|rm|bldg|building|floor|level)\M\.?|fl\.?(?=\s*\d)|#)\s*#?\s*(?:[a-z]?\d[\w./-]*|[a-z]{1,2}\M)(?:\s*[a-z0-9]{1,3}\M)?.*|(?:\d+(?:st|nd|rd|th)|ground|first|second|third|fourth|fifth|lower|upper)\s+(?:floor|fl|level)\M.*)$'),
    substring({{ col }} from '(?i),\s*([^,0-9]*\m(?:building|bldg|pavilion|tower|annex|wing)\M[^,]*)$')
), ' ,'), '')
{%- endmacro %}
