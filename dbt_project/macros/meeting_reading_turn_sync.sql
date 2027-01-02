{% macro meeting_reading_turn_scan_table() -%}
{#- #6078: one row per recording, the input_hash it was last built with. Read by
    meeting_reading_turn's changed_videos CTE and updated by meeting_reading_turn_sync(). -#}
create table if not exists {{ this.schema }}.meeting_reading_turn_scan (
    video_id text primary key,
    input_hash text not null,
    scanned_at timestamptz not null
)
{%- endmacro %}

{% macro meeting_reading_turn_prepare_incremental() -%}
{#-
    Pre-hook for incremental meeting_reading_turn (#6078):
    Deletes stale/changed videos (including meetings whose re-read yields 0 served turns)
    AND deletes referencing rows in inbound-FK child tables first so Postgres never raises
    ForeignKeyViolation (meeting_reading_mention and meeting_speaker_capacity declare FKs
    onto meeting_reading_turn(video_id, turn_id) without ON DELETE CASCADE).
-#}
{% if is_incremental() %}
do $$
declare
    v_ids text[];
begin
    {% if var('full_run', false) %}
    select array_agg(distinct video_id)
      into v_ids
      from {{ this }};
    {% else %}
    select array_agg(distinct vid)
      into v_ids
      from (
          select t.video_id as vid
            from {{ this }} as t
           where not exists (
               select 1
                 from {{ ref('int_meeting_reading_turn_input') }} as inp
                where inp.video_id = t.video_id
           )
          union
          select inp.video_id as vid
            from {{ ref('int_meeting_reading_turn_input') }} as inp
            left join {{ this.schema }}.meeting_reading_turn_scan as sc
              on sc.video_id = inp.video_id
           where sc.video_id is null
              or sc.input_hash is distinct from inp.input_hash
      ) as changed;
    {% endif %}

    if v_ids is not null and cardinality(v_ids) > 0 then
        if to_regclass('{{ this.schema }}.meeting_reading_mention') is not null then
            delete from {{ this.schema }}.meeting_reading_mention
             where video_id = any(v_ids);
        end if;
        if to_regclass('{{ this.schema }}.meeting_speaker_capacity') is not null then
            delete from {{ this.schema }}.meeting_speaker_capacity
             where video_id = any(v_ids);
        end if;
        delete from {{ this }}
         where video_id = any(v_ids);
    end if;
end $$;
{% else %}
select 1
{% endif %}
{%- endmacro %}

{% macro meeting_reading_turn_sync() -%}
{#-
    Post-hook for incremental meeting_reading_turn (#6078):
    Syncs meeting_reading_turn_scan to the current int_meeting_reading_turn_input.
-#}
delete from {{ this.schema }}.meeting_reading_turn_scan as sc
where not exists (
    select 1
    from {{ ref('int_meeting_reading_turn_input') }} as inp
    where inp.video_id = sc.video_id
);

insert into {{ this.schema }}.meeting_reading_turn_scan (video_id, input_hash, scanned_at)
select inp.video_id, inp.input_hash, '{{ run_started_at }}'::timestamptz
from {{ ref('int_meeting_reading_turn_input') }} as inp
on conflict (video_id) do update
set input_hash = excluded.input_hash,
    scanned_at = excluded.scanned_at
where {{ this.schema }}.meeting_reading_turn_scan.input_hash is distinct from excluded.input_hash
{%- endmacro %}
