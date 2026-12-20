{#
  bootstrap_loader_bronze (#619): make sure the bronze landing table exists before the
  contracted mart reads it. When bronze is missing and gold still holds the loader-managed
  rows, copy them and attach the primary key (CREATE TABLE AS does not copy constraints).
  When bronze already exists, insert any gold rows bronze lacks so a loader that created
  bronze first cannot drop historical served rows. Never drops a table.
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
          updated_at timestamp default now()
        )
      $ddl$;
    end if;
  end if;

  alter table bronze.bronze_meeting_document add column if not exists cases jsonb;
  alter table bronze.bronze_meeting_document add column if not exists event_meeting_id bigint;
  if not exists (
    select 1 from pg_constraint
    where conrelid = 'bronze.bronze_meeting_document'::regclass and contype = 'p'
  ) then
    alter table bronze.bronze_meeting_document
      add primary key (jurisdiction_jid, meeting_date, doc_kind);
  end if;

  if to_regclass('gold.meeting_document') is not null then
    insert into bronze.bronze_meeting_document (
      jurisdiction_jid, meeting_date, doc_kind, meeting_body, agenda_items, motions,
      recorded_votes, continuances, legislation_numbers, source_urls, updated_at, event_meeting_id
    )
    select
      jurisdiction_jid, meeting_date, doc_kind, meeting_body, agenda_items, motions,
      recorded_votes, continuances, legislation_numbers, source_urls, updated_at, event_meeting_id
    from gold.meeting_document
    on conflict (jurisdiction_jid, meeting_date, doc_kind) do nothing;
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
          legacy_id integer not null,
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

  if not exists (
    select 1 from pg_constraint
    where conrelid = 'bronze.bronze_civic_jurisdiction'::regclass and contype = 'p'
  ) then
    alter table bronze.bronze_civic_jurisdiction add primary key (legacy_id);
  end if;
  if not exists (
    select 1 from pg_constraint
    where conrelid = 'bronze.bronze_civic_jurisdiction'::regclass
      and conname = 'bronze_civic_jurisdiction_id_key'
  ) then
    alter table bronze.bronze_civic_jurisdiction
      add constraint bronze_civic_jurisdiction_id_key unique (id);
  end if;

  if to_regclass('gold.civic_jurisdiction') is not null then
    insert into bronze.bronze_civic_jurisdiction (
      legacy_id, name, classification, state, county, geoid, fips_code, population,
      area_sq_miles, source, updated_at, id, created_at, extras, url, division_id,
      latest_bill_update, latest_people_update
    )
    select
      legacy_id, name, classification, state, county, geoid, fips_code, population,
      area_sq_miles, source, updated_at, id, created_at, extras, url, division_id,
      latest_bill_update, latest_people_update
    from gold.civic_jurisdiction
    on conflict (legacy_id) do nothing;
  end if;
end
$bootstrap$;
{% else %}
  {{ exceptions.raise_compiler_error('bootstrap_loader_bronze: unknown table ' ~ bronze_table) }}
{% endif %}
{% endmacro %}
