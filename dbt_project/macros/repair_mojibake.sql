{#
  repair_mojibake(col) - undo UTF-8 text that was decoded as latin-1 (#2771).

  'BayamÃ³n' -> 'Bayamón'. The Census gazetteer is UTF-8; the downloader used to read it as
  latin-1, so accented place names landed in bronze already garbled. The loader is fixed, and this
  repairs rows already in bronze without a reload.

  Safe by construction: the value is only converted when it contains Ã or Â AND every character
  forms a valid UTF-8 byte sequence written as latin-1 characters (so convert_to(..., 'LATIN1')
  and convert_from(..., 'UTF8') cannot raise). Anything else passes through unchanged.
#}
{% macro repair_mojibake(col) -%}
CASE
    WHEN {{ col }} ~ '[ÃÂ]'
     AND {{ col }} ~ '^([\u0001-\u007f]|[Â-ß][\u0080-¿]|[à-ï][\u0080-¿]{2}|[ð-ô][\u0080-¿]{3})*$'
    THEN convert_from(convert_to({{ col }}, 'LATIN1'), 'UTF8')
    ELSE {{ col }}
END
{%- endmacro %}
