{#
    The dated meeting-source history (#1824), created empty when missing so
    stg_jurisdiction_meeting_source_history and its marts still build in a fresh warehouse.
    The writers create the same table:
      python -m scrapers.discovery.meeting_source_history --seed --apply
    Keep the columns in step with scrapers.discovery.meeting_source_history.DDL.
#}
{% macro ensure_meeting_source_history_table() -%}
create schema if not exists bronze;
create table if not exists bronze.bronze_jurisdiction_meeting_source_history (
    meeting_source_id  text generated always as (md5(jurisdiction_id || '|' || platform || '|' || url)) stored,
    jurisdiction_id    text        not null,
    platform           text        not null,
    url                text        not null,
    found_on           text,
    first_seen_at      timestamptz not null default now(),
    last_ok_at         timestamptz,
    last_checked_at    timestamptz,
    last_status        text,
    ended_at           timestamptz,
    end_reason         text,
    constraint bronze_jurisdiction_meeting_source_history_pkey primary key (meeting_source_id),
    constraint bronze_jurisdiction_meeting_source_history_status_chk
        check (last_status is null or last_status in ('ok', 'moved', 'blocked', 'empty', 'error'))
);
{%- endmacro %}
