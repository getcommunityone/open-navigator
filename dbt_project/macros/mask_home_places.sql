{#-
    Private homes keep only a census block group and tract (#5560). Run as post-hooks of event_place and event_decision,
    so rows from earlier builds and new ones are both masked, whichever model builds last. bronze keeps the source
    records whole.

    Nothing is blanked without a copy. mask_home_places() copies a home's row to bronze.place_home_address and blanks
    only the rows that copy covers, in one statement. If any home row can't be copied, it raises, the build rolls back
    and nothing is blanked. Running it again is safe: a masked row is never read again, so a copy is never replaced.

    A home's place_id is the address written as a slug, so it becomes 'home_' + 12 random hex digits, in the decisions'
    refs too. The id is made once, kept in the copy (home_id) and reused for that place in that meeting. It is random,
    not a hash of the address, so nobody can find it by hashing known addresses.

    The first removal from stored rows is one command, run by a person after ingestion.geocode.home_tracts:
        dbt run-operation mask_home_addresses
-#}

{% macro mask_home_addresses() %}
    {% set waiting = run_query(
        "select count(*) from " ~ ref('stg_places__home_address') ~ " as h where h.is_home and not exists ("
        ~ "select 1 from bronze.place_home_tract as t where t.event_place_id = h.event_place_id "
        ~ "and (t.tract_geoid is null or t.block_group_geoid is not null))") %}
    {% if waiting.columns[0].values()[0] > 0 %}
        {{ exceptions.raise_compiler_error("Homes not looked up yet. Run: python -m ingestion.geocode.home_tracts") }}
    {% endif %}
    {% do run_query(mask_home_places()) %}
    {% do run_query(mask_home_decision_refs()) %}
    {% do run_query("commit") %}
    {{ log("home addresses copied to bronze.place_home_address, then blanked in event_place and event_decision", info=True) }}
{% endmacro %}


{#- The only place a stored row's address is kept when its analysis id was renumbered and no bronze reading matches it. -#}
{% macro place_home_address_table() %}
create table if not exists bronze.place_home_address (
    event_place_id     text        not null,
    extracted_at       timestamp   not null,
    home_id            text        not null,
    analysis_id        integer,
    extraction_key     text        not null,
    place_id           text,
    raw_text           text,
    normalized_address text,
    street_address     text,
    city               text,
    state_code         text,
    geocode_query      text,
    latitude           double precision,
    longitude          double precision,
    saved_at           timestamptz not null default now(),
    primary key (event_place_id, extracted_at)
)
{% endmacro %}


{% macro mask_home_places() %}
do $mask_homes$
declare
    homes bigint;
    blanked bigint;
begin
    {{ place_home_address_table() }};

    with home as materialized (
        select p.*
        from gold.event_place as p
        where coalesce(p.place_id, '') !~ '^home_[0-9a-f]{12}$'
          and p.event_place_id in (select h.event_place_id from {{ ref('stg_places__home_address') }} as h where h.is_home)
    ),
    -- one id per place and meeting, so the decisions' refs still find it; the one already given is used again
    ids as materialized (
        select x.analysis_id, x.place_id,
               coalesce(
                   (select min(s.home_id) from bronze.place_home_address as s
                    where s.analysis_id is not distinct from x.analysis_id and s.place_id is not distinct from x.place_id),
                   'home_' || left(replace(gen_random_uuid()::text, '-', ''), 12)
               ) as home_id
        from (select distinct analysis_id, place_id from home) as x
    ),
    -- an identical copy from before counts; one that differs does not, so its row is not blanked and the check fails
    copied as (
        insert into bronze.place_home_address as s (
            event_place_id, extracted_at, home_id, analysis_id, extraction_key, place_id, raw_text, normalized_address,
            street_address, city, state_code, geocode_query, latitude, longitude
        )
        select
            h.event_place_id, h.extracted_at, i.home_id, h.analysis_id, h.extraction_key, h.place_id, h.raw_text,
            h.normalized_address, h.street_address,
            coalesce(nullif(btrim(h.place_city), ''), h.city), coalesce(nullif(btrim(h.place_state_code), ''), h.state_code),
            h.geocode_query, h.latitude, h.longitude
        from home as h
        join ids as i on i.analysis_id is not distinct from h.analysis_id and i.place_id is not distinct from h.place_id
        on conflict (event_place_id, extracted_at) do update set event_place_id = s.event_place_id
            where (s.extraction_key, s.place_id, s.raw_text, s.normalized_address, s.street_address, s.geocode_query,
                   s.latitude, s.longitude)
               is not distinct from
                  (excluded.extraction_key, excluded.place_id, excluded.raw_text, excluded.normalized_address,
                   excluded.street_address, excluded.geocode_query, excluded.latitude, excluded.longitude)
        returning s.event_place_id, s.extracted_at, s.home_id
    ),
    masked as (
        update gold.event_place as p set
            raw_text = null,
            normalized_address = null,
            street_address = null,
            geocode_query = null,
            latitude = null,
            longitude = null,
            place_id = c.home_id,
            extraction_key = split_part(p.extraction_key, '_', 1) || '_' || c.home_id
        from copied as c
        where c.event_place_id = p.event_place_id and c.extracted_at = p.extracted_at
        returning 1
    )
    select (select count(*) from home), (select count(*) from masked) into homes, blanked;

    if homes <> blanked then
        raise exception 'Only % of % home rows have a matching copy in bronze.place_home_address (#5560)', blanked, homes;
    end if;
exception when others then
    -- said again without the row's own values, so no address reaches a log
    raise exception 'Home addresses were not copied, so none was blanked in event_place: %', sqlerrm;
end
$mask_homes$
{% endmacro %}


{#- Both columns in one update: two updates of one row in one statement would keep only one of them. -#}
{% macro mask_home_decision_refs() %}
{{ place_home_address_table() }};
with home as materialized (
    -- only places that are masked now: a row someone put back keeps its old id in the decisions
    select s.analysis_id, s.place_id, min(s.home_id) as home_id
    from bronze.place_home_address as s
    join gold.event_place as p
      on p.event_place_id = s.event_place_id and p.extracted_at = s.extracted_at and p.place_id = s.home_id
    group by 1, 2
),
changed as (
    select
        d.event_decision_id,
        d.extracted_at,
        (select h.home_id from home as h
         where h.analysis_id = d.analysis_id and h.place_id = d.primary_place_id) as primary_id,
        (select jsonb_agg(coalesce(h.home_id, r.ref) order by r.ord)
         from jsonb_array_elements_text(
             case when jsonb_typeof(d.place_refs) = 'array' then d.place_refs else '[]'::jsonb end
         ) with ordinality as r(ref, ord)
         left join home as h on h.analysis_id = d.analysis_id and h.place_id = r.ref) as refs
    from gold.event_decision as d
    where exists (
        select 1 from home as h
        where h.analysis_id = d.analysis_id
          and (h.place_id = d.primary_place_id or (jsonb_typeof(d.place_refs) = 'array' and d.place_refs ? h.place_id))
    )
)
update gold.event_decision as d set
    primary_place_id = coalesce(c.primary_id, d.primary_place_id),
    place_refs = coalesce(c.refs, d.place_refs)
from changed as c
where d.event_decision_id = c.event_decision_id and d.extracted_at = c.extracted_at
{% endmacro %}
