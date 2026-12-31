{#
  content_tsv GIN index: mirrors event_documents. The index is on the STORED
  content_tsv column (not an expression index), so both the @@ full-text match
  and the ts_rank() ordering read precomputed lexemes rather than recomputing
  to_tsvector over the document body for every match. Declared in the indexes
  config below (#938), skipped on the neon target.

  content/content_tsv ARE populated: bronze.bronze_meeting_document_text holds
  EXTRACTED PDF body text (scrapers.suiteone.doctext for SuiteOne docs,
  scrapers.meetings.doctext for crawled docs), LEFT JOINed in below on
  (jurisdiction_id, url_sha256). Docs without extracted text keep NULL content;
  content_tsv still covers title + body_name so they remain searchable on
  metadata.
#}
{{
  config(
    materialized='table',
    tags=['marts', 'meetings', 'documents', 'suiteone', 'scraped_meetings', 'production'],
    unique_key='event_meeting_document_id',
    indexes=(
      [
        {'columns': ['event_meeting_id'], 'type': 'btree'},
        {'columns': ['jurisdiction_id'], 'type': 'btree'},
        {'columns': ['census_geoid'], 'type': 'btree'},
        {'columns': ['document_type'], 'type': 'btree'},
        {'columns': ['doc_date'], 'type': 'btree'}
      ] + ([{'columns': ['content_tsv'], 'type': 'gin'}] if target.name != 'neon' else [])
    )
  )
}}

/*
public.event_meeting_document — scraped meeting AGENDA / MINUTES PDFs linked to
the meeting they belong to, so the API can surface document links on a
decision / meeting view.

GRAIN: one row per scraped document (a single agenda or minutes PDF).

SOURCES (UNION ALL, disjoint by construction):
  - staging.stg_suiteone_meeting_documents — the SuiteOne municipal-calendar
    crawl (source = 'suiteone'; dates from the portal listing).
  - staging.stg_scraped_meeting_documents — agenda/minutes PDFs from the
    nationwide jurisdiction homepage crawl, counties, municipalities, and
    school districts in every state, day-dated only (source = 'scraped_meetings'; #392, #400).
  - staging.stg_platform_meeting_documents — agenda/minutes of meetings read from
    Granicus portals and the Legistar Web API (source = 'legistar' | 'granicus';
    #536). Their content is the agenda/minutes text the platform serves through its
    API (coalesced in when bronze_meeting_document_text has no extraction).
  - intermediate.int_web_archive_meeting_document — agendas and minutes on governments' own
    websites that archive.org saved (source = 'web_archive'; #5880). Added last and only
    where no source above has the file: see `held` below.

LINK TARGET: public.event_meeting. A document is matched to a meeting on ALL
THREE of:
  1. Jurisdiction — matched two ways, geoid PREFERRED with a name FALLBACK:
       (a) the 5-7 digit census geoid extracted from event_meeting.jurisdiction
           (which sometimes embeds the id, e.g. 'tuscaloosa_0177256') equals the
           doc's census_geoid; OR
       (b) when no geoid can be extracted (~53% of rows are free-text like
           'City of Tuscaloosa, Alabama'), fall back to state_code +
           normalized jurisdiction name: event_meeting.state_code = doc.state_code
           AND a normalized event_meeting.jurisdiction_name ('Tuscaloosa' ->
           'tuscaloosa') equals the doc's normalized jurisdiction slug (the token
           before the last '_' in jurisdiction_id, e.g.
           'tuscaloosa_0177256' -> 'tuscaloosa').
     The name fallback is the jurisdiction dimension ONLY; state_code + date +
     body_key are still required so two different cities never cross-link.
     It applies only when the meeting has no geoid, and never to county
     documents (county ids drop "County", so 'tuscaloosa_01125' would otherwise
     name-match the City of Tuscaloosa's meetings); county docs link by geoid.
  2. Date — event_meeting.meeting_date::date = doc_date.
  3. Body — the canonical body_key (macro normalize_meeting_body_key) derived
     from both event_meeting.body_name and the SuiteOne meeting_title match.
     Body is REQUIRED: a single date has several bodies (Finance / Council /
     Projects), each with its own agenda, so date-only matching would attach the
     wrong document.

event_meeting_id is NULLABLE on purpose:
  - a document may not match any analyzed meeting (orphan) — kept with NULL FK;
  - a meeting may have an agenda but no minutes yet (or vice-versa) — that gap is
    the honest downstream signal.

event_meeting can carry several analysis rows for the same jurisdiction, date and
body, so after joining the match is deduped (DISTINCT ON the document) to ONE
meeting per document — preferring a geoid match over a name-fallback match, then
the lowest event_meeting_id — to keep this model at one row per document and
guarantee a document never fans out to multiple meetings.

The ref('event_meeting') below also enforces build ordering: event_meeting must
build first so the FK target exists.
*/

with docs as (

    select
        event_meeting_document_id,
        jurisdiction_id,
        jurisdiction_type,
        census_geoid,
        url_sha256,
        state_code,
        state,
        document_type,
        document_url,
        -- #4041: a date more than a year ahead, or minutes dated after today, is a typo in the source link
        -- ("_10032323"). Unknown is better than wrong (#472): the date goes, the document and its link stay.
        (case
            when doc_date > current_date + 365 then null
            when document_type = 'minutes' and doc_date > current_date then null
            else doc_date
        end)::date                                          as doc_date,
        meeting_title,
        body_key,
        -- jurisdiction_id is '<name-slug>_<geoid>' (e.g. 'tuscaloosa_0177256');
        -- the name slug is everything before the LAST '_'. Normalize it the same
        -- way as the event_meeting side so the name fallback compares apples to
        -- apples ('tuscaloosa').
        regexp_replace(
            lower(regexp_replace(jurisdiction_id, '_[^_]*$', '')),
            '[^a-z0-9]+', ' ', 'g'
        )                                                   as juris_name_norm,
        source,
        created_at,
        platform_content
    from (
        select
            event_meeting_document_id, jurisdiction_id,
            'municipality'::text as jurisdiction_type,
            census_geoid, url_sha256,
            state_code, state, document_type, document_url, doc_date,
            meeting_title, body_key, source, created_at,
            null::text as platform_content
        from {{ ref('stg_suiteone_meeting_documents') }}

        union all

        -- Nationwide homepage crawl (#392, #400). Disjoint from the SuiteOne model by
        -- construction (see stg_scraped_meeting_documents' filter).
        select
            event_meeting_document_id, jurisdiction_id,
            jurisdiction_type,
            census_geoid, url_sha256,
            state_code, state, document_type, document_url, doc_date,
            meeting_title, body_key, source, created_at,
            null::text as platform_content
        from {{ ref('stg_scraped_meeting_documents') }}

        union all

        -- Granicus / Legistar meetings (#536). Carries the agenda / minutes text the
        -- platform serves through its API; disjoint from the two models above by host.
        select
            event_meeting_document_id, jurisdiction_id,
            case
                when coalesce(census_geoid, substring(jurisdiction_id from '_(\d+)$')) ~ '^\d{5}$'
                then 'county'::text
                else 'municipality'::text
            end as jurisdiction_type,
            census_geoid, url_sha256,
            state_code, state, document_type, document_url, doc_date,
            meeting_title, body_key, source, created_at,
            content as platform_content
        from {{ ref('stg_platform_meeting_documents') }}

        union all

        -- Files archive.org saved from governments' own websites (#5880).
        select
            event_meeting_document_id, jurisdiction_id,
            jurisdiction_type,
            census_geoid, url_sha256,
            state_code, state, document_type, document_url, doc_date,
            meeting_title, body_key, source, created_at,
            null::text as platform_content
        from {{ ref('int_web_archive_meeting_document') }}
    ) all_docs

),

-- #5880: a file we already have is not listed twice. A 'web_archive' file goes when another source has, for that place,
--   * the same address (with or without "www."); or
--   * a file of the same kind and day whose board is the same, or can't be told from it because either has no name. Two
--     CivicPlus files are told apart by their numbers, so a missing name doesn't matter there.
archived as materialized (
    select
        d.*,
        -- the address of the file itself, without archive.org's in front of it
        regexp_replace(lower(d.document_url),
            '^https?://(web\.archive\.org/web/\d+(if_)?/https?://)?(www\.)?|\?html=true$', '', 'g') as address,
        d.document_url ~* '/agendacenter/viewfile/'                                       as is_numbered,
        {{ meeting_name_words('d.meeting_title') }}                                       as words
    from docs as d
    where d.source = 'web_archive'
),

listed as materialized (
    select
        d.jurisdiction_id, d.doc_date, d.document_type, d.meeting_title, d.body_key,
        regexp_replace(lower(d.document_url), '^https?://(www\.)?|\?html=true$', '', 'g') as address,
        d.document_url ~* '/agendacenter/viewfile/'                                       as is_numbered,
        {{ meeting_name_words('d.meeting_title') }}                                       as words
    from docs as d
    where d.source <> 'web_archive'
      and d.jurisdiction_id in (select a.jurisdiction_id from archived as a)
),

held as materialized (
    select a.event_meeting_document_id
    from archived as a
    inner join listed as l on l.jurisdiction_id = a.jurisdiction_id and l.address = a.address
    union
    select a.event_meeting_document_id
    from archived as a
    inner join listed as l
        on l.jurisdiction_id = a.jurisdiction_id
       and l.doc_date = a.doc_date
       and l.document_type = a.document_type
    where not (l.is_numbered and a.is_numbered)
      and (
          l.meeting_title is null
          or a.meeting_title is null
          or l.body_key = a.body_key
          or (l.words <@ a.words and a.words <@ l.words)
      )
),

-- event_meeting reduced to the columns used for matching. geoid may be NULL
-- (free-text jurisdiction); in that case the state_code + normalized-name
-- fallback carries the join. Multiple analysis rows can share a
-- (jurisdiction, date, body) — the final DISTINCT ON over the document collapses
-- them so a document never fans out.
meetings as (

    select
        event_meeting_id,
        geoid,
        meeting_jtype,
        state_code,
        juris_name_norm,
        meeting_date_d,
        body_key
    from (
        select
            event_meeting_id,
            state_code,
            substring(jurisdiction from '(\d{5,7})')        as geoid,
            -- Normalize event_meeting.jurisdiction_type for type-aware geoid matching (#400).
            -- School districts require an explicit school_district match so a 7-digit NCES id
            -- can never attach to a city meeting with the same 7-digit Census place geoid.
            case
                when lower(coalesce(jurisdiction_type, '')) = 'school_district' then 'school_district'
                when lower(coalesce(jurisdiction_type, '')) = 'county' then 'county'
                when lower(coalesce(jurisdiction_type, '')) in ('city', 'municipality', 'town', 'township', 'village', 'borough') then 'municipality'
                when lower(coalesce(jurisdiction_name, '') || ' ' || coalesce(body_name, ''))
                     ~ '(school\s+(board|district)|board\s+of\s+education|\yisd\y|\yusd\y)' then 'school_district'
                when substring(jurisdiction from '(\d{5,7})') ~ '^\d{5}$' then 'county'
                else null
            end                                             as meeting_jtype,
            -- Normalize jurisdiction_name to the bare city token:
            -- lowercase, drop 'city of '/'town of ' prefix, drop a trailing
            -- state name, reduce punctuation to single spaces, trim.
            trim(
                regexp_replace(
                    regexp_replace(
                        regexp_replace(
                            lower(coalesce(jurisdiction_name, '')),
                            '^\s*(city|town|village|borough|township)\s+of\s+', '', 'i'
                        ),
                        ',?\s*(alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|south carolina|south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming)\s*$', '', 'i'
                    ),
                    '[^a-z0-9]+', ' ', 'g'
                )
            )                                               as juris_name_norm,
            -- meeting_date is free TEXT and can hold 'unknown'/'' etc; only cast
            -- strings that actually look like an ISO date.
            case
                when meeting_date ~ '^\d{4}-\d{2}-\d{2}'
                then substring(meeting_date from '^\d{4}-\d{2}-\d{2}')::date
            end                                             as meeting_date_d,
            {{ normalize_meeting_body_key('body_name') }}   as body_key
        from {{ ref('event_meeting') }}
    ) em
    where meeting_date_d is not null
      and body_key is not null

),

-- Join docs to candidate meetings on date + body, with the jurisdiction matched
-- by geoid (preferred) OR by state_code + normalized name (fallback for the
-- geoid-less free-text rows). geoid_match flags the preferred path so the
-- dedupe can favor it.
--
-- The name fallback is guarded two ways (#392 review):
--   * m.geoid is null — a meeting that carries a geoid is matched on it alone;
--     the name must not override a geoid that says a different government.
--   * d.jurisdiction_type = 'municipality' — canonical county ids drop "County"
--     ('tuscaloosa_01125'), so a county doc's name slug equals the same-named
--     city's normalized name ('tuscaloosa'). County and school-district documents
--     link by geoid only. Test: assert_county_meeting_document_not_linked_to_city.
joined as (

    select
        d.event_meeting_document_id,
        m.event_meeting_id,
        (m.geoid is not null and m.geoid = d.census_geoid) as geoid_match,
        d.jurisdiction_id,
        d.jurisdiction_type,
        d.census_geoid,
        d.state_code,
        d.state,
        d.document_type,
        d.document_url,
        d.doc_date,
        -- Serve the canonical body category as the cleaned body name.
        d.body_key                                          as body_name,
        d.meeting_title,
        -- Extracted PDF text (1:1 per document on jurisdiction_id + url_sha256),
        -- NULL where no text has been extracted yet.
        -- Granicus / Legistar documents (#536) carry the platform-served text instead.
        coalesce(t.content, d.platform_content)             as content,
        coalesce(
            t.word_count::integer,
            case when d.platform_content is not null
                 then array_length(regexp_split_to_array(btrim(d.platform_content), '\s+'), 1)
            end
        )                                                   as word_count,
        d.source,
        d.created_at
    from (
        select * from docs where source <> 'web_archive'
        union all
        select * from docs
        where source = 'web_archive'
          and event_meeting_document_id not in (select event_meeting_document_id from held)
    ) as d
    left join meetings m
        on m.meeting_date_d = d.doc_date
       and m.body_key       = d.body_key
       and (
                -- (a) type-aware geoid match (#400): school_district docs match ONLY
                --     school_district meetings; county/municipality docs never match
                --     a meeting of a different known type.
                (
                    m.geoid is not null
                and m.geoid = d.census_geoid
                and (
                        (d.jurisdiction_type = 'school_district' and m.meeting_jtype = 'school_district')
                     or (d.jurisdiction_type <> 'school_district' and (m.meeting_jtype is null or m.meeting_jtype = d.jurisdiction_type))
                    )
                )
                -- (b) name fallback: same state + same normalized city name,
                --     only for geoid-less meetings and municipality documents
             or (
                    m.geoid is null
                and d.jurisdiction_type = 'municipality'
                and (m.meeting_jtype is null or m.meeting_jtype = 'municipality')
                and m.state_code = d.state_code
                and m.juris_name_norm <> ''
                and m.juris_name_norm = d.juris_name_norm
                )
           )
    -- Per-document extracted text; (jurisdiction_id, url_sha256) is unique in the
    -- text table so this stays 1:1 and does not change grain.
    left join {{ source('bronze', 'bronze_meeting_document_text') }} t
        on t.jurisdiction_id = d.jurisdiction_id
       and t.url_sha256      = d.url_sha256

),

-- One row per document: prefer a geoid match, then lowest event_meeting_id.
-- Orphans (no candidate meeting) keep event_meeting_id NULL and still pass
-- through exactly once.
matched as (

    select distinct on (event_meeting_document_id)
        event_meeting_document_id,
        event_meeting_id,
        jurisdiction_id,
        jurisdiction_type,
        census_geoid,
        state_code,
        state,
        document_type,
        document_url,
        doc_date,
        body_name,
        meeting_title,
        content,
        word_count,
        source,
        created_at
    from joined
    order by
        event_meeting_document_id,
        geoid_match desc nulls last,
        event_meeting_id asc nulls last

)
,

-- Tuscaloosa's SuiteOne documents (2,626, through 2026-06-16) lost their bronze rows in the
-- 2026-11-30 drop and the SuiteOne portal is dead, so they can't be re-crawled. A frozen copy
-- of the served rows keeps them in the table: any document the live SuiteOne staging model
-- no longer produces is served from the snapshot. A live row with the same id always wins.
-- Tuscaloosa's meetings since March 2026 come from CivicClerk (stg_platform_meeting_documents).
served as (

    select * from matched

    union all

    select
        s.event_meeting_document_id,
        s.event_meeting_id,
        s.jurisdiction_id,
        'municipality'::text                                as jurisdiction_type,
        s.census_geoid,
        s.state_code,
        s.state,
        s.document_type,
        s.document_url,
        s.doc_date,
        s.body_name,
        s.meeting_title,
        s.content,
        s.word_count::integer,
        s.source,
        s.created_at
    from {{ source('bronze', 'bronze_suiteone_document_snapshot_20261206') }} s
    where not exists (
        select 1 from matched mt where mt.event_meeting_document_id = s.event_meeting_document_id
    )

)

select
    event_meeting_document_id,
    event_meeting_id,
    jurisdiction_id,
    jurisdiction_type,
    census_geoid,
    state_code,
    state,
    document_type,
    document_url,
    doc_date,
    body_name,
    meeting_title,
    content,
    word_count,
    -- Precomputed full-text vector stored alongside the text so the search API
    -- ts_rank()s without recomputing to_tsvector per match. Covers the extracted
    -- PDF body plus the title/body metadata in one predicate (so text-less
    -- attachments still match on title/body). Indexed by the content_tsv GIN index.
    to_tsvector(
        'english',
        coalesce(content, '') || ' ' || coalesce(meeting_title, '') || ' ' || coalesce(body_name, '')
    )                                                       as content_tsv,
    source,
    created_at::timestamp                                   as created_at
from served
