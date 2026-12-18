{% macro topic_bill_match_sync() -%}
{#-
    Post-hook for the incremental int_topic_bill_match (#2698). Keeps it equal to a full rebuild:

      1. Removals: matches whose bill left bills (or lost state_code / became a Hawaii GM nomination) are removed.
      2. Re-scanned topics: matches whose topic_match_hash no longer matches int_topic_bill_match_hash (the topic's
         keywords, drop_keywords, require_pattern, exclude_pattern, or global '*' exclude_pattern changed, or the
         topic was removed) are removed. The run re-scanned the topic and inserted its current matches with the new hash.
      3. Re-loaded bills: matches on a bill whose (bills.dbt_loaded_at at time zone 'UTC') is newer than the match's
         bill_updated_at, and that this run didn't touch, are removed (the run re-scanned that bill).
      4. With --vars '{full_run: true}', every match this run didn't produce is removed.
      5. Scan log: every topic's current hash is recorded in int_topic_bill_match_scan so a topic with zero matches
         is not re-scanned on the next run.

    On a first (non-incremental) build every delete is a no-op.
-#}
delete from {{ this }} t
where not exists (
    select 1 from {{ ref('bills') }} b
    where b.bill_uid = t.bill_uid
      and b.state_code is not null
      and coalesce(b.identifier, '') !~ '^GM '
);

delete from {{ this }} t
where not exists (
    select 1 from {{ ref('int_topic_bill_match_hash') }} h
    where h.topic_id = t.topic_id
      and h.topic_match_hash = t.topic_match_hash
);

delete from {{ this }} t
using {{ ref('bills') }} b
where b.bill_uid = t.bill_uid
  and (b.dbt_loaded_at at time zone 'UTC') > t.bill_updated_at
  and t._scanned_at is distinct from '{{ run_started_at }}'::timestamptz;

{% if var('full_run', false) %}
delete from {{ this }} t
where t._scanned_at is distinct from '{{ run_started_at }}'::timestamptz;
{% endif %}

delete from {{ this.schema }}.int_topic_bill_match_scan s
where not exists (
    select 1 from {{ ref('int_topic_bill_match_hash') }} h
    where h.topic_id = s.topic_id
);

insert into {{ this.schema }}.int_topic_bill_match_scan (topic_id, topic_match_hash, scanned_at)
select h.topic_id, h.topic_match_hash, '{{ run_started_at }}'::timestamptz
from {{ ref('int_topic_bill_match_hash') }} h
on conflict (topic_id) do update
set topic_match_hash = excluded.topic_match_hash,
    scanned_at = excluded.scanned_at
where {{ this.schema }}.int_topic_bill_match_scan.topic_match_hash is distinct from excluded.topic_match_hash
{%- endmacro %}

{% macro topic_bill_match_scan_table() -%}
{#- #2698: one row per topic, the keyword+scope hash it was last scanned with. Read by int_topic_bill_match's
    changed_topics, written by topic_bill_match_sync(). -#}
create table if not exists {{ this.schema }}.int_topic_bill_match_scan (
    topic_id integer primary key,
    topic_match_hash text not null,
    scanned_at timestamptz not null
)
{%- endmacro %}
