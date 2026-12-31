{{ config(materialized='table', tags=['intermediate', 'meetings', 'documents', 'internet_archive']) }}

/*
    The agendas and minutes among the addresses archive.org saved from governments' own websites (#5880). An address is all
    we hold (bronze_web_archive_government_document), so its day, its kind and its board are read from the address.

    GRAIN: one row per (jurisdiction_id, original_url). PK event_meeting_document_id = md5(jurisdiction_id | sha256 of the
    original address), as in the other models event_meeting_document unions, so a newer saved copy keeps its row.

    KEPT, only when all of these hold:
      * It opens a document: a PDF or Word file, or CivicPlus's own page of an agenda (/AgendaCenter/ViewFile/...?html=true),
        or a page of a site in agenda_page_hosts, whose pages we opened and found to be the agenda or minutes themselves. The
        other web pages we opened were a page about the file, a calendar entry or a bot check. Lists, calendars, searches and
        CivicPlus's "PreviousVersions" lists are not documents.
      * It names one full day, in the file's name or its own folder. Two different days, a month alone, or the year and month
        folders a website files its uploads under give none. Past days only: a saved copy can't say a meeting to come was
        called off since.
      * It says agenda or minutes: the file's name, or a folder when the file is named by nothing but its day and its board.
      * It is one meeting's own record: not a form, an attachment, a staff report, a bid or a meeting that was cancelled.
      * It is fit to show: nothing about a job applicant, an employee, a student or a private person's case, and nothing
        explicit. Bronze keeps those addresses; they are never served.

    meeting_title is the name in the address, without its date. When the file's name says no board ("01-05-2026 Agenda.pdf")
    and a folder does ("/planning-commission/"), the folder's name goes first. A file whose name holds letters we can't
    explain ("HDC_Minutes") keeps its own name: the folder may be a department's.

    ONE COPY: the same file saved under two addresses, or as a draft and then a final, shows once: the final one, else the
    newest saved. An older agenda CivicPlus moved aside ("ArchivedAgenda") goes when the place has a current one that day.

    document_url, the address a reader gets, is the copy archive.org saved: of 40 original addresses opened on 2026-12-31, 9
    were gone and 15 gave us the file, while all 18 saved copies we tried opened
    (web_docs/docs/development/web-archive-government-documents.md). A PDF's address has "if_" after the time, which gives the
    file itself, so our own viewer can show it. original_url is the address on the government's own site.
*/

{%- set agenda_page_hosts = ['fargond.gov', 'montezumacounty.gov', 'eaglemountain.gov'] %}
{%- set board = "(council|commission|committee|\\mboards?\\M|authority|trustees|selectm[ae]n|aldermen|supervisors|task ?force|legislature)" %}
{%- set versions = ['final', 'approved', 'signed', 'revised', 'updated', 'amended', 'corrected', 'draft', 'copy', 'version'] %}
{%- set noise = ['action', 'original', 'scan', 'scanned', 'web', 'print', 'printed', 'redacted', 'archive', 'archived', 'complete', 'added', 'stamped'] %}
{%- set says_nothing = versions + ['agenda', 'agendas', 'minutes', 'packet', 'packets', 'meeting', 'meetings', 'mtg', 'regular', 'reg', 'special',
    'work', 'works', 'session', 'sessions', 'workshop', 'study', 'full', 'complete', 'public', 'hearing', 'notice', 'joint', 'web', 'the', 'for',
    'of', 'and', 'am', 'pm', 'with', 'attachments'] + noise + ('abcdefghijklmnopqrstuvwxyz' | list) %}
{%- set board_words = ['city', 'town', 'village', 'county', 'council', 'commission', 'commissioners', 'committee', 'board', 'authority', 'trustees',
    'selectmen', 'select', 'selectboard', 'supervisors', 'aldermen', 'planning', 'zoning', 'appeals', 'adjustment', 'school', 'education', 'parks',
    'recreation', 'library', 'historic', 'preservation', 'health', 'finance', 'zba', 'bza', 'boe'] %}

with address as (

    select
        b.jurisdiction_id,
        b.original_url,
        b.archive_url,
        b.capture_time,
        b.mime_type,
        b.loaded_at,
        lower(split_part(split_part(b.original_url, '/', 3), ':', 1))                       as host,
        -- the parts of the address after its host, without the query
        array_remove(string_to_array(
            regexp_replace(regexp_replace(b.original_url, '^https?://[^/]+', ''), '[?#].*$', ''), '/'), '') as parts,
        lower(b.original_url)                                                               as url
    from {{ source('bronze', 'bronze_web_archive_government_document') }} as b

),

-- "/washington/cpo-10-agenda-april-17-2025/download" is named by the part before "download", and ".../1776/2025-01-05-Agenda/2" too
named as (

    select
        a.*,
        case when a.parts[cardinality(a.parts)] ~* '^(download|view|[0-9]{1,4})$' and cardinality(a.parts) > 1
            then a.parts[:cardinality(a.parts) - 1] else a.parts end                        as names
    from address as a
    where cardinality(a.parts) > 0

),

document as materialized (

    select
        n.*,
        {{ web_address_words('n.names[cardinality(n.names)]') }}                            as file_words,
        {{ web_address_words('n.names[cardinality(n.names) - 1]') }}                        as folder_words,
        {{ web_address_words("array_to_string(n.parts, ' / ')") }}                          as path_words
    from named as n
    where url !~ '/(previousversions|rss|calendar|search)(/|$|[?])'
      and url !~ '/agendacenter/viewfile/item/'
      and (
          (coalesce(mime_type, '') ~* '(pdf|msword|wordprocessingml|octet-stream)'
              and (coalesce(mime_type, '') !~* 'octet-stream' or url ~ '[.](pdf|docx?)([?]|$)'))
          or url ~ '/agendacenter/viewfile/[a-z]+/_[0-9]{8}-[0-9]+[?]html=true'
          or (mime_type = 'text/html'
              and regexp_replace(host, '^www[.]', '') in ('{{ agenda_page_hosts | join("', '") }}')
              and names[cardinality(names)] ~* '(agenda|minutes)' and names[cardinality(names)] ~ '[0-9]{4}')
      )

),

read as materialized (

    select
        d.*,
        {{ web_address_dates('d.file_words') }}                                             as file_days,
        {{ web_address_dates('d.folder_words', is_file=false) }}                            as folder_days,
        {{ web_address_month_days('d.file_words') }}                                        as n_month_days,
        {{ web_address_name('d.file_words') }}                                              as file_name,
        regexp_replace(lower(d.path_words), '[^a-z0-9&]+', ' ', 'g')                        as said
    from document as d
    where original_url ~ '[0-9]'

),

one_day as materialized (

    select
        r.*,
        r.days[1]                                                                           as doc_date,
        case
            when r.url ~ '/agendacenter/viewfile/(archived)?agenda/' then 'agenda'
            when r.url ~ '/agendacenter/viewfile/minutes/' then 'minutes'
            when r.file_name ~* 'packet' then 'agenda'
            when r.file_name ~* 'agenda' and r.file_name ~* 'minutes' then null
            when r.file_name ~* 'agenda' then 'agenda'
            when r.file_name ~* 'minutes' then 'minutes'
            else 'folder'
        end                                                                                 as said_kind
    from (
        select d.*, array(select distinct x from unnest(d.file_days || d.folder_days) as x) as days
        from read as d
    ) as r
    where cardinality(r.days) = 1
      and r.n_month_days <= 1
      and r.days[1] < current_date
      -- a file in a day's folder that names neither the day nor its kind is one of the day's papers ("/2014-03-12/8d.pdf")
      and (r.file_name ~* '(agenda|minutes|packet)' or r.url ~ '/viewfile/' or cardinality(r.file_days) = 1)
      and r.file_words !~* '[0-9][-_ ]*minutes?[-_ ]+(a|per|or|to|of)\M|every[-_ ]+[0-9]+[-_ ]+minutes'
      -- one meeting's record
      -- "City Council Mar 10 2025 Agenda P" is the staff's memo on item P of that agenda
      and r.file_words !~ '[Aa]genda[^[:alnum:]]+[A-Z][^[:alnum:]]*$'
      and r.file_name !~* '\m(cancell?ed|cancell?ation|postponed|no meeting|agenda items?|(agenda )?requests?|forms?|templates?|exhibits?|attachment|appendix|reports?|memo|memorandum|presentations?|slides|flyer|addendum|addenda|legislative agenda|resolutions?|ordinances?|contracts?|invoices?|comments?|opposed|letters?|schedule|calendar)\M'
      and r.said !~ '\m(rfps?|rfqs?|bids?|attachment [a-z0-9]|staff reports?)\M'
      -- fit to show: no applicant, employee, student or private person's case, and nothing explicit
      and r.said !~ '\m(jobs?|applications?|applicants?|candidates?|resumes?|personnel (files?|records?|actions?)|disciplin\w*|terminations?|grievances?|expulsions?|suspensions?|truancy|students? (hearing|appeal)s?|magistrates?|(court|criminal|civil) cases?|case (no|number|file)s?|lawsuits?|complaints?|claims?|inmates?|arrests?|autops\w+|obituar\w+)\M'
      and r.said !~ '\m(porn\w*|xxx|nsfw|nud(e|es|ity|ist|ists)|topless|striptease|strip ?clubs?|erotic\w*|escort (services?|agency)|adult (entertainment|films?|videos?|stores?)|onlyfans|fetish\w*|bdsm|online casino|free crypto|payday loans?|viagra)\M'
),

-- each folder's name is read once, however many files are in it
folder as materialized (

    select
        p.part,
        case when p.part ~* '{{ board }}' and p.part !~* '(boards|commissions|committees|councils)([^a-z]|$)'
            then nullif(btrim(regexp_replace({{ web_address_name(web_address_words('p.part')) }},
                '\m(and )?(agendas?|minutes|packets?|meetings?|archives?|documents?|files?|pdf)\M', '', 'gi')), '')
        end                                                                                 as board_name,
        case when (p.part ~* '(agenda|packet)') <> (p.part ~* 'minutes')
            then case when p.part ~* 'minutes' then 'minutes' else 'agenda' end end         as kind
    from (select distinct unnest(names[:cardinality(names) - 1]) as part from one_day) as p

),

foldered as materialized (

    select
        o.*,
        o.file_name ~* '{{ board }}'                                                        as names_a_board,
        array_remove(regexp_split_to_array(lower(o.file_name), '[^a-z]+'), '')
            <@ array['{{ says_nothing | join("', '") }}']                                   as says_nothing_else,
        array_remove(regexp_split_to_array(lower(o.file_name), '[^a-z]+'), '')
            <@ array['{{ (says_nothing + board_words) | join("', '") }}']                   as says_only_its_board,
        -- a file's name without its version and copy number ("..._agenda_1-5-2026-2"); a CivicPlus file by its number. A last
        -- digit among the first five words may be part of the day or the board ("Agenda 1-5 Ward 2"), so it stays.
        array(
            select w.word
            from regexp_split_to_table(lower(o.file_words), '[^a-z0-9]+') with ordinality as w(word, n)
            where w.word not in ('', '{{ versions | join("', '") }}')
              and not (w.word ~ '^[1-9]$' and right(o.file_words, 2) in ('-' || w.word, ' ' || w.word, '_' || w.word)
                       and w.n > 5)
            order by w.n
        )                                                                                   as copy_words,
        f.board_name                                                                        as board_folder,
        f.kind                                                                              as kind_folder
    from one_day as o
    left join lateral (
        -- the nearest folder that is one board's ("planning-commission", never "boards-and-commissions"), and the nearest
        -- that says one kind
        select
            (array_agg(d.board_name order by p.n desc) filter (where d.board_name is not null))[1] as board_name,
            (array_agg(d.kind order by p.n desc) filter (where d.kind is not null))[1]             as kind
        from unnest(o.names[:cardinality(o.names) - 1]) with ordinality as p(part, n)
        inner join folder as d on d.part = p.part
    ) as f on true
    where o.said_kind is not null

),

titled as materialized (

    select
        f.*,
        case when f.said_kind <> 'folder' then f.said_kind
             when f.says_only_its_board then f.kind_folder end                              as document_type,
        case
            when f.url ~ '/agendacenter/viewfile/' then null  -- the address is a number
            when not f.names_a_board and f.says_nothing_else and f.board_folder is not null
                then concat_ws(' ', f.board_folder, f.file_name)
            else f.file_name
        end                                                                                 as full_name
    from foldered as f

),

ranked as (

    select
        t.*,
        row_number() over (
            partition by t.jurisdiction_id, t.doc_date, t.document_type, t.board_folder, t.copy_words
            order by
                (t.url like '%html=true%'),
                case when t.file_words ~* '(final|approved|signed)' then 0
                     when t.file_words ~* '(revised|updated|amended|corrected)' then 1
                     when t.file_words ~* 'draft' then 3 else 2 end,
                t.capture_time desc, t.original_url
        )                                                                                   as copy,
        bool_or(t.url like '%/viewfile/agenda/%') over (partition by t.jurisdiction_id, t.doc_date) as has_current_agenda
    from titled as t
    where t.document_type is not null

),

-- The name as a platform would list it: without agenda, minutes, final or approved, and "city-council" as "City Council"
final as (

    select
        r.*,
        j.jurisdiction_type,
        j.state_code,
        j.state_name,
        nullif(concat_ws(' ',
            -- a county's "BOC" is its Board of Commissioners; a city's may be its Board of Control
            case when j.jurisdiction_type = 'county'
                then regexp_replace(x.title, '\m(bocc?|(?<!of )(?<!county )commissioners)\M', 'Board of Commissioners', 'i')
                else x.title end,
            case when x.title is not null and r.full_name ~* '\mdraft\M' then '(draft)' end), '') as title
    from ranked as r
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = r.jurisdiction_id
    left join lateral (
        select string_agg(
            case
                when w.word = upper(w.word) and (length(w.word) > 5 or w.word in ('CITY', 'TOWN', 'BOARD')) then initcap(w.word)
                when w.word <> lower(w.word) then w.word
                when w.word in ('of', 'and', 'the', 'for', 'on', 'to', 'in', 'with') and w.n > 1 then w.word
                when w.word ~ '^[^aeiouy]{2,5}$' or w.word in ('bos', 'boc', 'bocc', 'boe', 'bza', 'zba', 'drc', 'arb', 'hpac') then upper(w.word)
                else initcap(w.word)
            end, ' ' order by w.n) as title
        from regexp_split_to_table(btrim(regexp_replace(regexp_replace(r.full_name,
                '\m(agendas?|minutes|packets?|{{ (versions + noise) | join('|') }})\M', ' ', 'gi'),
                '^\s*((of|and|for|the|with|&)\s+)+|(\s+(of|and|for|the|with|notice|&))+\s*$', '', 'gi')), '\s+') with ordinality as w(word, n)
        where w.word <> '' and w.word !~* '^[a-z]$'
    ) as x on true
    where r.copy = 1
      and not (r.url like '%/viewfile/archivedagenda/%' and r.has_current_agenda)

)

select
    md5(r.jurisdiction_id || '|' || encode(sha256(convert_to(r.original_url, 'UTF8')), 'hex'))::text as event_meeting_document_id,
    r.jurisdiction_id::text                                                                 as jurisdiction_id,
    (case
        when r.jurisdiction_type = 'county' then 'county'
        when r.jurisdiction_type = 'school_district' then 'school_district'
        else 'municipality'
    end)::text                                                                              as jurisdiction_type,
    substring(r.jurisdiction_id from '_(\d+)$')::text                                       as census_geoid,
    encode(sha256(convert_to(r.original_url, 'UTF8')), 'hex')::text                         as url_sha256,
    r.state_code::text                                                                      as state_code,
    r.state_name::text                                                                      as state,
    r.document_type::text                                                                   as document_type,
    (case
        when r.mime_type ~* '(pdf|octet-stream)' then regexp_replace(r.archive_url, '^(https://web[.]archive[.]org/web/[0-9]+)/', '\1if_/')
        else r.archive_url
    end)::text                                                                              as document_url,
    r.original_url::text                                                                    as original_url,
    r.doc_date::date                                                                        as doc_date,
    r.title::text                                                                           as meeting_title,
    {{ normalize_meeting_body_key('r.title') }}::text                                       as body_key,
    'web_archive'::text                                                                     as source,
    r.loaded_at::timestamp                                                                  as created_at
from final as r
