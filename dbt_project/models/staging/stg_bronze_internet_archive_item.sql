{{ config(materialized='view', tags=['staging', 'internet_archive']) }}

/*
    Staging: archive.org Community Media items (#4740). One row per identifier.

    Typed and trimmed, plus what the matcher (int_internet_archive_meeting) needs:

      * youtube_video_id: the loader's 11-character identifier tail, kept only when it can be a YouTube id. A real id
        ends in one of the 16 characters YouTube's last 4 bits allow ([AEIMQUYcgkosw048]) and has no ordinary word
        between separators. Titles that end "..._-_06_16_2026", "...No-Kill_Status" or "..._Joshua_Pak" give 11
        characters too; they come out NULL here (bronze keeps what the loader wrote).
      * channel_prefix: the identifier before its first '-', only when that part is letters and digits
        ("auscitx-2025_..." -> 'auscitx'). Identifiers made from a title ("City_Council_Meeting_-_01_06_2026") have
        no channel prefix: their first part is shared by many channels.
      * access_type: 'government' | 'public' | 'educational' from the subject tags 'Government Access TV',
        'Public Access TV', 'Educational Access TV' (they never appear together), else NULL. Only a government's
        own channel is an official source of its meetings (AGENTS.md), so only 'government' items are matched to a
        place by creator.
      * creator parsing (the rules measured on the 2026-12-19 pull):
          1. drop a trailing " - <station>" ("City of Albert Lea - ALTV" -> "City of Albert Lea");
          2. read a trailing state: ", CA" / " NC" (a valid 2-letter code, upper case) or ", Maine" / " Colorado"
             (a full state name). That is state_code; it is dropped when the name only parses without it
             ("City of Washington" is not "City of" in WA);
          3. read the government: "City|Town|Township|Village|Borough|County|Parish|Municipality of X",
             "City and County of X" (and borough, consolidated, unified or metropolitan government) -> 'city_county',
             or "X County|Parish|Borough|Township|Village" with an optional trailing Government, Board,
             Commission or Board of Commissioners.
        creator_place_key is X lower-cased, with saint -> st, mount -> mt and fort -> ft, and everything but letters
        and digits removed ("LaPorte" = "La Porte"). int_internet_archive_meeting normalises jurisdictions.name the
        same way.
      * subject_states: the state codes named in the subject tags, for information only. They can be wrong
        ("Access LaPorte County Media" is tagged Michigan; LaPorte is in Indiana), so nothing is matched on them.

    PK : identifier
*/

with

source as (
    select * from {{ source('bronze', 'bronze_internet_archive_item') }}
),

state_ref as (
    select * from (values
        ('AL', 'Alabama'), ('AK', 'Alaska'), ('AZ', 'Arizona'), ('AR', 'Arkansas'), ('CA', 'California'),
        ('CO', 'Colorado'), ('CT', 'Connecticut'), ('DE', 'Delaware'), ('DC', 'District of Columbia'),
        ('FL', 'Florida'), ('GA', 'Georgia'), ('HI', 'Hawaii'), ('ID', 'Idaho'), ('IL', 'Illinois'),
        ('IN', 'Indiana'), ('IA', 'Iowa'), ('KS', 'Kansas'), ('KY', 'Kentucky'), ('LA', 'Louisiana'),
        ('ME', 'Maine'), ('MD', 'Maryland'), ('MA', 'Massachusetts'), ('MI', 'Michigan'), ('MN', 'Minnesota'),
        ('MS', 'Mississippi'), ('MO', 'Missouri'), ('MT', 'Montana'), ('NE', 'Nebraska'), ('NV', 'Nevada'),
        ('NH', 'New Hampshire'), ('NJ', 'New Jersey'), ('NM', 'New Mexico'), ('NY', 'New York'),
        ('NC', 'North Carolina'), ('ND', 'North Dakota'), ('OH', 'Ohio'), ('OK', 'Oklahoma'), ('OR', 'Oregon'),
        ('PA', 'Pennsylvania'), ('RI', 'Rhode Island'), ('SC', 'South Carolina'), ('SD', 'South Dakota'),
        ('TN', 'Tennessee'), ('TX', 'Texas'), ('UT', 'Utah'), ('VT', 'Vermont'), ('VA', 'Virginia'),
        ('WA', 'Washington'), ('WV', 'West Virginia'), ('WI', 'Wisconsin'), ('WY', 'Wyoming'),
        ('PR', 'Puerto Rico')
    ) as t(state_code, state)
),

renamed as (
    select
        btrim(identifier)::text                                             as identifier,
        nullif(btrim(title), '')::text                                      as title,
        meeting_date::date                                                  as meeting_date,
        nullif(btrim(regexp_replace(creator, '\s+', ' ', 'g')), '')::text  as creator,
        coalesce(subjects, '{}'::text[])                                    as subjects,
        coalesce(collections, '{}'::text[])                                 as collections,
        coalesce(formats, '{}'::text[])                                     as formats,
        nullif(btrim(youtube_video_id), '')::text                           as youtube_tail,
        nullif(btrim(mp3_file), '')::text                                   as mp3_file,
        mp3_bytes::bigint                                                   as mp3_bytes,
        item_bytes::bigint                                                  as item_bytes,
        files_count::integer                                                as files_count,
        fetched_at::timestamptz                                             as fetched_at
    from source
),

-- Step 1 of the creator rules: drop " - <station>" and a leading "The ".
creator_base as (
    select
        r.*,
        nullif(btrim(regexp_replace(regexp_replace(r.creator, '\s+-\s+.*$', ''), '^the\s+', '', 'i')), '')
            as creator_core
    from renamed as r
),

-- Step 2: a trailing state, by code (", CA" / " NC") or by full name (", Maine" / " Colorado"); the longest wins
-- ("West Virginia" over "Virginia").
creator_state as (
    select
        b.*,
        st.state_code as suffix_state_code,
        st.rest       as suffix_rest
    from creator_base as b
    left join lateral (
        select s.state_code, btrim(substr(b.creator_core, 1, length(b.creator_core) - length(m.suffix))) as rest
        from state_ref as s
        cross join lateral (
            select coalesce(
                (regexp_match(b.creator_core, '((?:,\s*|\s+)' || s.state_code || ')$'))[1],
                (regexp_match(b.creator_core, '((?:,\s*|\s+)' || s.state || ')$', 'i'))[1]
            ) as suffix
        ) as m
        where m.suffix is not null
        order by length(m.suffix) desc
        limit 1
    ) as st on true
),

-- Step 3: the government named, tried first without the state suffix, then on the whole text.
creator_parsed as (
    select
        c.*,
        p.priority  as parsed_priority,
        p.kind_raw,
        p.place_raw
    from creator_state as c
    left join lateral (
        select
            cand.priority,
            lower(coalesce(r.m1[1], r.m2[2])) as kind_raw,
            btrim(coalesce(r.m1[2], r.m2[1])) as place_raw
        from (values (1, c.suffix_rest), (2, c.creator_core)) as cand(priority, txt)
        cross join lateral (
            select
                regexp_match(
                    cand.txt,
                    '^(city and county|city and borough|consolidated government|unified government'
                    || '|metropolitan government|city|town|township|village|borough|county|parish|municipality)'
                    || '\s+of\s+(?:the\s+)?(.+)$',
                    'i'
                ) as m1,
                regexp_match(
                    cand.txt,
                    '^(.+)\s+(county|parish|borough|township|village)'
                    || '(?:\s+(?:government|board of commissioners|board|commission|commissioners))?$',
                    'i'
                ) as m2
        ) as r
        where cand.txt is not null
          and (r.m1 is not null or r.m2 is not null)
        order by cand.priority
        limit 1
    ) as p on true
),

derived as (
    select
        identifier,
        title,
        meeting_date,
        extract(year from meeting_date)::integer                            as meeting_year,
        creator,
        subjects,
        collections,
        formats,
        case
            when youtube_tail ~ '^[A-Za-z0-9_-]{10}[AEIMQUYcgkosw048]$'
             and youtube_tail !~ '^([A-Z]?[a-z]+|[A-Z]+)$'
             and youtube_tail !~ '(^|[-_])[A-Z]?[a-z]{3,}([-_]|$)'
                then youtube_tail
        end::text                                                           as youtube_video_id,
        case when identifier ~ '^[A-Za-z0-9]+-' then split_part(identifier, '-', 1) end::text
                                                                            as channel_prefix,
        case
            when exists (select 1 from unnest(subjects) as s where lower(btrim(s)) = 'government access tv')
                then 'government'
            when exists (select 1 from unnest(subjects) as s where lower(btrim(s)) = 'public access tv')
                then 'public'
            when exists (select 1 from unnest(subjects) as s where lower(btrim(s)) = 'educational access tv')
                then 'educational'
        end::text                                                           as access_type,
        -- The suffix state holds unless the name parses only with the suffix left on (see step 2).
        case
            when parsed_priority = 2 and suffix_state_code is not null then null
            else suffix_state_code
        end::text                                                           as state_code,
        case
            when kind_raw in ('city and county', 'city and borough', 'consolidated government',
                              'unified government', 'metropolitan government') then 'city_county'
            else kind_raw
        end::text                                                           as creator_kind,
        place_raw::text                                                     as creator_place,
        nullif(regexp_replace(
            regexp_replace(regexp_replace(regexp_replace(lower(place_raw),
                '\msaint\M', 'st', 'g'), '\mmount\M', 'mt', 'g'), '\mfort\M', 'ft', 'g'),
            '[^a-z0-9]', '', 'g'), '')::text                                as creator_place_key,
        array(
            select distinct sr.state_code
            from unnest(subjects) as s
            join state_ref as sr on lower(btrim(s)) = lower(sr.state)
            order by sr.state_code
        )::text[]                                                           as subject_states,
        mp3_file,
        mp3_bytes,
        item_bytes,
        files_count,
        fetched_at
    from creator_parsed
),

final as (
    select
        d.identifier,
        ('https://archive.org/details/' || d.identifier)::text             as archive_url,
        d.title,
        d.meeting_date,
        d.meeting_year,
        d.creator,
        d.creator_kind,
        d.creator_place,
        d.creator_place_key,
        d.state_code,
        sr.state::text                                                      as state,
        d.access_type,
        d.channel_prefix,
        d.youtube_video_id,
        d.subjects,
        d.subject_states,
        d.collections,
        d.formats,
        d.mp3_file,
        d.mp3_bytes,
        d.item_bytes,
        d.files_count,
        d.fetched_at
    from derived as d
    left join state_ref as sr on sr.state_code = d.state_code
)

select * from final
