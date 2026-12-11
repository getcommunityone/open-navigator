-- #2771: place names must not be UTF-8 text decoded as latin-1 ('BayamÃ³n' for 'Bayamón').
-- Fails for every jurisdictions row whose name carries Ã or Â. Fixed by repair_mojibake() in
-- int_jurisdictions (and by the gazetteer downloader reading UTF-8).
select jurisdiction_id, name, display_name, county_name
from {{ ref('jurisdictions') }}
where name ~ '[ÃÂ]'
   or display_name ~ '[ÃÂ]'
   or county_name ~ '[ÃÂ]'
