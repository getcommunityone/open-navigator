{{ config(tags=['business', 'data_quality']) }}

-- #1090: every bill or ballot measure mention quotes text that appears in its source. The extraction keeps only a
-- span found in the record's own text; this checks it again where the mention is served. Compared lowercased with
-- whitespace collapsed, as quote_text is. Any row returned is a quote the source doesn't contain.
--   bill            title, subject (each subject as written) and latest action, from bills
--   ballot_measure  title and summary, from int_ballotpedia__measure_resolved

with bill_source as (
    select
        b.bill_uid::text as source_record_id,
        concat_ws(' ', b.title, b.subject::text, b.latest_action_description) as source_text
    from {{ ref('bills') }} as b
),

measure_source as (
    select
        m.measure_id::text as source_record_id,
        concat_ws(' ', m.measure_title, m.summary_text) as source_text
    from {{ ref('int_ballotpedia__measure_resolved') }} as m
),

mentions as (
    select bm.business_mention_id, bm.source_kind_code, bm.source_record_id, bm.quote_text, s.source_text
    from {{ ref('business_mention') }} as bm
    left join bill_source as s on s.source_record_id = bm.source_record_id
    where bm.source_kind_code = 'bill'

    union all

    select bm.business_mention_id, bm.source_kind_code, bm.source_record_id, bm.quote_text, s.source_text
    from {{ ref('business_mention') }} as bm
    left join measure_source as s on s.source_record_id = bm.source_record_id
    where bm.source_kind_code = 'ballot_measure'
)

select business_mention_id, source_kind_code, source_record_id, quote_text
from mentions
where source_text is null
   or strpos(
        regexp_replace(lower(source_text), '\s+', ' ', 'g'),
        regexp_replace(lower(quote_text), '\s+', ' ', 'g')
      ) = 0
