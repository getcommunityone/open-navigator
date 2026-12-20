{#
  bootstrap_loader_bronze (#619): make sure the bronze landing table exists before the
  contracted mart reads it. When bronze is missing and gold still holds the loader-managed
  rows, copy them. When neither exists, create an empty typed bronze table. Never drops a table.
#}
{% macro bootstrap_loader_bronze(bronze_table, gold_table) %}
create schema if not exists bronze;
{% if bronze_table == 'bronze_meeting_document' %}
do $bootstrap$
begin
  if to_regclass('bronze.bronze_meeting_document') is null then
    if to_regclass('gold.meeting_document') is not null then
      execute 'create table bronze.bronze_meeting_document as select * from gold.meeting_document';
    else
      execute $ddl$
        create table bronze.bronze_meeting_document (
          jurisdiction_jid text not null,
          meeting_date date not null,
          doc_kind text not null,
          meeting_body text,
          agenda_items jsonb,
          motions jsonb,
          recorded_votes jsonb,
          continuances jsonb,
          legislation_numbers jsonb,
          cases jsonb,
          source_urls jsonb,
          event_meeting_id bigint,
          updated_at timestamp default now(),
          primary key (jurisdiction_jid, meeting_date, doc_kind)
        )
      $ddl$;
    end if;
  end if;
end
$bootstrap$;
{% elif bronze_table == 'bronze_civic_jurisdiction' %}
do $bootstrap$
begin
  if to_regclass('bronze.bronze_civic_jurisdiction') is null then
    if to_regclass('gold.civic_jurisdiction') is not null then
      execute 'create table bronze.bronze_civic_jurisdiction as select * from gold.civic_jurisdiction';
    else
      execute $ddl$
        create table bronze.bronze_civic_jurisdiction (
          legacy_id integer not null primary key,
          name text not null,
          classification varchar not null,
          state varchar not null,
          county varchar,
          geoid varchar,
          fips_code varchar,
          population integer,
          area_sq_miles numeric,
          source varchar,
          updated_at timestamptz,
          id varchar,
          created_at timestamptz not null default now(),
          extras jsonb not null default '{}'::jsonb,
          url varchar,
          division_id varchar,
          latest_bill_update timestamptz,
          latest_people_update timestamptz
        )
      $ddl$;
    end if;
  end if;
end
$bootstrap$;
{% else %}
  {{ exceptions.raise_compiler_error('bootstrap_loader_bronze: unknown table ' ~ bronze_table) }}
{% endif %}
{% endmacro %}
