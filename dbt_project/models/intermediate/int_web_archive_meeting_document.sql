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
        called off since. For the same reason a copy saved more than 14 days before the day is out: CivicPlus lists a year of
        empty agendas in advance, and two of those opened were a page with no text. Minutes saved before their day are out too.
      * It says agenda or minutes: the file's name, or a folder when the file is named by nothing but its day and its board.
      * It is one meeting's own record: not a form, an attachment, a staff report, a bid or a meeting that was cancelled.
      * It is this government's: not on a website that is another place's (the lookup gave Los Altos' to Los Altos Hills), nor a
        county's file on a city's website (Lancaster County's personnel board, on Lincoln's).
      * It is fit to show: nothing about a job applicant, an employee, a student or a private person's case, and nothing
        explicit. Bronze keeps those addresses; they are never served.

    WITHDRAWN: archive.org keeps what a government took down. When a government put a redacted copy in a file's place, no other
    copy of that place, day, kind and board is shown, and none with the redacted file's name, on any day. An address can't say
    why a file with no redacted copy is gone; what we do then is in the page named below.

    meeting_title is the board's name in the address, or null when the address names none in plain words. The file's name comes
    first ("City Council 1-5-2026 Agenda.pdf"). When it says no board ("01-05-2026 Agenda.pdf"), or only the start or the
    initials of the folder's ("hlc_agenda" in "/historic_landmark_committee/"), the folder's name is used. Every word of a name
    must be one a board's name can hold, or the place's own: a scrap of a file name ("Subpost"), initials nothing explains ("PB")
    and a person's name give no name at all, so the file is never called a meeting's own.

    ONE COPY: the same file saved under two addresses or in two boards' folders, or as a draft and then a final, shows once: the
    redacted one, else the final one, else the newest saved. A file name that says nothing but its day is told apart by its
    folder's board. An older agenda CivicPlus moved aside ("ArchivedAgenda") goes when the place has a current one that day.

    document_url, the address a reader gets, is the copy archive.org saved: of 40 original addresses opened on 2026-12-31, 9
    were gone and 15 gave us the file, while all 18 saved copies we tried opened
    (web_docs/docs/development/web-archive-government-documents.md). A PDF's address has "if_" after the time, which gives the
    file itself, so our own viewer can show it. original_url is the address on the government's own site.
*/

{%- set agenda_page_hosts = ['fargond.gov', 'montezumacounty.gov', 'eaglemountain.gov'] %}
{%- set board = "(council|commission|committee|\\mboards?\\M|authority|trustees|selectm[ae]n|aldermen|supervisors|task ?force|legislature)" %}
{%- set redacted = ['redacted', 'redact', 'redaction', 'redactions'] %}
{%- set versions = redacted + ['final', 'approved', 'approve', 'approv', 'signed', 'signe', 'revised', 'revision', 'rev', 'updated', 'update', 'amended',
    'corrected', 'draft', 'copy', 'version', 'ada', 'accessible', 'sub', 'subpost', 'substitute'] %}
{%- set noise = ['action', 'original', 'scan', 'scanned', 'web', 'website', 'print', 'printed', 'archive', 'archived', 'complete', 'added', 'stamped',
    'post', 'posted', 'pub', 'published', 'official', 'unofficial', 'compressed', 'compresse', 'merge', 'merged', 'edited', 'only', 'pdf', 'docx',
    'attachment', 'attachments', 'telecconfrence', 'teleconference', 'decemeber', 'decmber', 'novenber', 'feburary', 'febrary', 'febuary', 'januray', 'janauary'] %}
{%- set says_nothing = versions + ['agenda', 'agendas', 'minutes', 'packet', 'packets', 'meeting', 'meetings', 'mtg', 'regular', 'reg', 'special',
    'work', 'works', 'session', 'sessions', 'workshop', 'study', 'full', 'complete', 'public', 'hearing', 'notice', 'joint', 'web', 'the', 'for',
    'of', 'and', 'am', 'pm', 'with', 'attachments', 'attachment', 'spec'] + noise + ('abcdefghijklmnopqrstuvwxyz' | list) %}
{%- set board_words = ['city', 'town', 'village', 'county', 'council', 'commission', 'commissioners', 'committee', 'board', 'authority', 'trustees',
    'selectmen', 'select', 'selectboard', 'supervisors', 'aldermen', 'planning', 'zoning', 'appeals', 'adjustment', 'school', 'education', 'parks',
    'recreation', 'library', 'historic', 'preservation', 'health', 'finance', 'zba', 'bza', 'boe'] %}
{#- The words of a name a reader is shown (web_archive_board_name_is_plain_words_5880). One of the first list, a kind of body, must
    be there: "Water" or "Budget" alone names no board. -#}
{%- set subject_words = ['council', 'councils', 'commission', 'commissions', 'commissioners', 'commissioner', 'committee', 'committees',
    'subcommittee', 'board', 'boards', 'selectboard', 'authority', 'authorities', 'trustees', 'supervisors', 'selectmen', 'aldermen',
    'taskforce', 'force', 'group', 'legislature', 'panel', 'alliance', 'court', 'caucus', 'directors', 'assessors', 'canvassers', 'roundtable',
    'planning', 'zoning'] %}
{%- set topic_words = ['mayor', 'adjustment', 'adjustments', 'appeals', 'subdivision', 'conservation', 'historic', 'historical', 'preservation',
    'heritage', 'landmark', 'landmarks', 'parks', 'recreation', 'library', 'airport', 'airports', 'finance', 'budget', 'health', 'housing',
    'arts', 'culture', 'cultural', 'energy', 'sustainability', 'climate', 'environmental', 'tree', 'arbor', 'forestry', 'water', 'sewer',
    'stormwater', 'utilities', 'utility', 'transportation', 'transit', 'traffic', 'parking', 'bicycle', 'pedestrian', 'cemetery', 'audit',
    'ethics', 'elections', 'election', 'education', 'school', 'police', 'fire', 'firefighters', 'safety', 'veterans', 'veteran', 'youth', 'teen',
    'senior', 'seniors', 'aging', 'women', 'disability', 'accessibility', 'tourism', 'redevelopment', 'personnel', 'retirement', 'pension',
    'investment', 'charter', 'annexation', 'homeless', 'homelessness', 'opioid', 'weed', 'pest', 'animal', 'humane', 'recycling', 'museum',
    'auditorium', 'stadium', 'food', 'hospital', 'ambulance', 'emergency', 'technology', 'broadband', 'farm', 'agriculture', 'agricultural',
    'streetcar', 'equalization', 'park', 'medical', 'solutions', 'governance', 'system', 'port', 'revision'] %}
{%- set joining_words = ['city', 'town', 'village', 'county', 'counties', 'borough', 'township', 'municipal', 'metropolitan', 'metro', 'regional', 'region', 'district', 'state',
    'area', 'community', 'public', 'joint', 'citizen', 'citizens', 'resident', 'residents', 'stakeholder', 'advisory', 'executive', 'steering', 'standing', 'governing',
    'working', 'team', 'task', 'select', 'special', 'regular', 'called', 'general', 'annual', 'meeting', 'meetings', 'session', 'sessions', 'work',
    'workshop', 'worksession', 'study', 'retreat', 'conference', 'hearing', 'hearings', 'officer', 'closed', 'open', 'strategic', 'master', 'plan', 'policy', 'service',
    'services', 'social', 'human', 'relations', 'affairs', 'economic', 'development', 'business', 'improvement', 'infrastructure', 'capital', 'project', 'projects',
    'program', 'building', 'buildings', 'code', 'codes', 'enforcement', 'licensing', 'license', 'control', 'review', 'oversight', 'voluntary', 'stewardship', 'corridor',
    'downtown', 'waterfront', 'neighborhood', 'neighborhoods', 'sister', 'cities', 'diversity', 'equity', 'inclusion', 'alcohol', 'drug', 'abuse', 'prevention',
    'legislative', 'land', 'use', 'design', 'architectural', 'appearance', 'aesthetics', 'comprehensive', 'long', 'range', 'technical', 'resources', 'resource',
    'natural', 'space', 'lake', 'river', 'beach', 'beaches', 'highway', 'street', 'streets', 'roads', 'fair', 'fund', 'cost', 'measure', 'clean', 'convention', 'center',
    'boundary', 'civil', 'service', 'rights', 'employee', 'employees', 'affordable', 'rental', 'short', 'term', 'the', 'of', 'and', 'on', 'for', 'to', 'in', '&'] %}
{%- set whole_words = {'mtg': 'Meeting', 'meerting': 'Meeting', 'reg': 'Regular', 'spec': 'Special', 'rec': 'Recreation', 'adv': 'Advisory', 'pz': 'Planning and Zoning',
    'p&z': 'Planning and Zoning'} %}
{#- Two counties whose joint board meets in Fargo -#}
{%- set local_words = ['cass', 'clay'] %}
{#- Places whose CivicPlus "Agenda" entries are something else. South Fulton, Georgia: the five we could read were two ordinances, a
    resolution, a contract and a map. Montgomery County, Indiana: both we opened were minutes (2026-12-31). -#}
{%- set not_agendas = ['south_fulton_1372122', 'montgomery_18107'] %}
{#- Original addresses we were asked to take out (a government, or a person named in the file). None on 2026-12-31. -#}
{%- set asked_to_remove = [] %}

with place_name as materialized (

    select
        j.jurisdiction_id,
        regexp_replace(lower(split_part(regexp_replace(j.website_url, '^https?://', '', 'i'), '/', 1)), '^www[.]', '') as host,
        regexp_replace(regexp_replace(lower(j.name), '\m(county|city|town|township|village|borough|and|of)\M', '', 'g'), '[^a-z]', '', 'g') as letters
    from {{ ref('jurisdictions') }} as j
    where j.jurisdiction_type <> 'school_district'

),

-- A website that is another place's: that place lists it as its own, and the website's name holds that place's name and not
-- this one's. A county and its city may share a website, and so do two places of one name.
neighbours_site as materialized (

    select distinct s.jurisdiction_id, s.host
    from (
        select distinct b.jurisdiction_id, regexp_replace(lower(split_part(split_part(b.original_url, '/', 3), ':', 1)), '^www[.]', '') as host
        from {{ source('bronze', 'bronze_web_archive_government_document') }} as b
    ) as s
    inner join place_name as own on own.jurisdiction_id = s.jurisdiction_id
    cross join lateral unnest(array[s.host, regexp_replace(s.host, '^[^.]+[.]', '')]) as h(host)
    inner join place_name as other on other.host = h.host and other.jurisdiction_id <> s.jurisdiction_id
    where other.letters <> ''
      and strpos(regexp_replace(s.host, '[^a-z]', '', 'g'), other.letters) > 0
      and strpos(regexp_replace(s.host, '[^a-z]', '', 'g'), own.letters) = 0

),

-- the words in the names of a state's counties, between spaces: "Montezuma County Fair Board"
county as materialized (

    select j.state_code, ' ' || string_agg(lower(j.name), ' ') || ' ' as names
    from {{ ref('jurisdictions') }} as j
    where j.jurisdiction_type = 'county'
    group by j.state_code

),

address as (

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
    where not exists (
        select 1 from neighbours_site as n
        where n.jurisdiction_id = b.jurisdiction_id
          and n.host = regexp_replace(lower(split_part(split_part(b.original_url, '/', 3), ':', 1)), '^www[.]', '')
    )

),

-- "/washington/cpo-10-agenda-april-17-2025/download" is named by the part before "download", and ".../1776/2025-01-05-Agenda/2" too
named as (

    select
        a.*,
        case when a.parts[cardinality(a.parts)] ~* '^(download|view|[0-9]{1,4})$' and cardinality(a.parts) > 1
            then a.parts[:cardinality(a.parts) - 1] else a.parts end                        as names
    from address as a
    where cardinality(a.parts) > 0
{%- if asked_to_remove %}
      and a.original_url not in ('{{ asked_to_remove | join("', '") }}')
{%- endif %}

),

-- The sorts in the next steps make each step finish before the next begins. Postgres keeps 32 compiled patterns; run row by
-- row together, the steps need more, and compiling them anew for every address took ten times as long.
document as materialized (

    select
        n.*,
        {{ web_address_words('n.names[cardinality(n.names)]') }}                            as file_words,
        {{ web_address_words('n.names[cardinality(n.names) - 1]') }}                        as folder_words,
        {{ web_address_words("array_to_string(n.parts, ' / ')") }}                          as path_words,
        {{ web_address_file_key('n.names[cardinality(n.names)]') }}                         as file_key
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
    order by n.original_url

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
    order by d.original_url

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
      and r.capture_time::date >= r.days[1] - 14
      -- a file in a day's folder that names neither the day nor its kind is one of the day's papers ("/2014-03-12/8d.pdf")
      and (r.file_name ~* '(agenda|minutes|packet)' or r.url ~ '/viewfile/' or cardinality(r.file_days) = 1)
      and r.file_words !~* '[0-9][-_ ]*minutes?[-_ ]+(a|per|or|to|of)\M|every[-_ ]+[0-9]+[-_ ]+minutes'
      -- one meeting's record
      -- "City Council Mar 10 2025 Agenda P" is the staff's memo on item P of that agenda
      and r.file_words !~ '[Aa]genda[^[:alnum:]]+[A-Z][^[:alnum:]]*$'
      and r.file_name !~* '\m(cancell?ed|cancell?ation|postponed|no meeting|agenda items?|(agenda )?requests?|forms?|templates?|exhibits?|attachment|appendix|reports?|memo|memorandum|presentations?|slides|flyer|addendum|addenda|legislative agenda|resolutions?|ordinances?|contracts?|invoices?|comments?|opposed|letters?|schedule|calendar|(1st|2nd|3rd|first|second|third) addition)\M'
      and r.said !~ '\m(rfps?|rfqs?|bids?|attachment [a-z0-9]|staff reports?)\M'
      -- fit to show: no applicant, employee, student or private person's case, and nothing explicit
      and r.said !~ '\m(jobs?|applications?|applicants?|candidates?|resumes?|personnel (files?|records?|actions?)|disciplin\w*|terminations?|grievances?|expulsions?|suspensions?|truancy|students? (hearing|appeal)s?|magistrates?|(court|criminal|civil) cases?|case (no|number|file)s?|lawsuits?|complaints?|claims?|inmates?|arrests?|autops\w+|obituar\w+)\M'
      and r.said !~ '\m(porn\w*|xxx|nsfw|nud(e|es|ity|ist|ists)|topless|striptease|strip ?clubs?|erotic\w*|escort (services?|agency)|adult (entertainment|films?|videos?|stores?)|onlyfans|fetish\w*|bdsm|online casino|free crypto|payday loans?|viagra)\M'
    order by r.original_url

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

placed as materialized (

    select
        f.*,
        case when f.said_kind <> 'folder' then f.said_kind
             when f.says_only_its_board then f.kind_folder end                              as document_type,
        f.said ~ '\mredact(ed|ions?)?\M'                                                   as is_redacted,
        j.name                                                                              as place_name,
        j.jurisdiction_type,
        j.state_code,
        j.state_name,
        -- the file says only the start of the folder's words ("airport comm") or their initials ("hlc", and "murac" or
        -- "urac" for McMinnville's Urban Renewal Advisory Committee, with or without "of" and "and")
        f.board_folder is not null and not f.names_a_board and not f.says_nothing_else and (
            not exists (
                select 1 from unnest(c.words) as w(word)
                where length(w.word) < 3 or lower(f.board_folder) !~ ('\m' || w.word)
            )
            or (cardinality(c.words) = 1 and c.words[1] in (
                select string_agg(left(w.word, 1), '' order by w.n) filter (where k.keep_small or w.word not in ('of', 'and', 'the', 'for', 'on'))
                from regexp_split_to_table(lower(f.board_folder), '[^a-z]+') with ordinality as w(word, n)
                cross join (values (true, true), (true, false), (false, true), (false, false)) as k(keep_small, keep_place)
                where w.word <> '' and (k.keep_place or strpos(lower(j.name), w.word) = 0)
                group by k.keep_small, k.keep_place
            ))
        )                                                                                   as says_folder_board
    from foldered as f
    inner join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = f.jurisdiction_id
    cross join lateral (
        select array(
            select w.word from regexp_split_to_table(lower(f.file_name), '[^a-z]+') as w(word)
            where w.word <> '' and w.word <> all (array['{{ says_nothing | join("', '") }}'])
        ) as words
    ) as c
    where not (f.jurisdiction_id in ('{{ not_agendas | join("', '") }}') and f.url ~ '/agendacenter/viewfile/(archived)?agenda/')
      -- a city's website may hold its county's boards; "joint county and city meeting" is the city's own too
      and not (j.jurisdiction_type not in ('county', 'school_district') and j.name !~* '\mcounty\M'
               and f.said ~ '\mcounty\M' and f.said !~ '\m(joint|city|cities)\M')
    order by f.original_url

),

titled as materialized (

    select
        p.*,
        case
            when p.url ~ '/agendacenter/viewfile/' then null  -- the address is a number
            when not p.names_a_board and p.says_nothing_else and p.board_folder is not null
                then concat_ws(' ', p.board_folder, p.file_name)
            when p.says_folder_board then p.board_folder
            else p.file_name
        end                                                                                 as full_name,
        -- the folder tells two files apart only when their own names don't
        case when p.says_nothing_else or p.says_folder_board then p.board_folder end        as own_folder
    from placed as p
    where p.document_type is not null
      and (p.document_type <> 'minutes' or p.capture_time::date >= p.doc_date)

),

ranked as (

    select
        t.*,
        row_number() over (
            partition by t.jurisdiction_id, t.doc_date, t.document_type, t.own_folder, t.copy_words
            order by
                t.is_redacted desc,
                (t.url like '%html=true%'),
                case when t.file_words ~* '(final|approved|signed)' then 0
                     when t.file_words ~* '(revised|updated|amended|corrected|subpost)' then 1
                     when t.file_words ~* 'draft' then 3 else 2 end,
                t.capture_time desc, t.original_url
        )                                                                                   as copy,
        bool_or(t.url like '%/viewfile/agenda/%') over (partition by t.jurisdiction_id, t.doc_date) as has_current_agenda
    from titled as t

),

-- A name a reader can use, or none: without agenda, minutes, final or approved, "city-council" as "City Council"
final as materialized (

    select
        r.*,
        x.title || case when r.full_name ~* '\mdraft\M' then ' (draft)' else '' end         as title,
        -- "City Council Special Meeting" and "Council" are one board
        btrim(regexp_replace(lower(x.title),
            '\m(city|town|village|county|regular|special|called|emergency|joint|meetings?|work|study|sessions?|workshop|mayor|and)\M ?', '', 'g')) as board
    from ranked as r
    left join county as cn on cn.state_code = r.state_code
    left join lateral (
        select case when bool_and(w.is_known) and bool_or(w.is_subject) then
            string_agg(
                case
                    when lower(w.shown) in ('of', 'and', 'the', 'for', 'on', 'to', 'in') and w.n > 1 then lower(w.shown)
                    when w.place_at > 0 then substr(r.place_name, w.place_at, length(w.shown))
                    when w.shown <> lower(w.shown) and (w.shown <> upper(w.shown) or length(w.shown) < 3) then w.shown
                    else initcap(w.shown)
                end, ' ' order by w.n)
            end                                                                             as title
        from (
            select
                t.n,
                strpos(' ' || lower(r.place_name) || ' ', ' ' || lower(t.word) || ' ')       as place_at,
                case lower(t.word) {% for short, whole in whole_words.items() %}when '{{ short }}' then '{{ whole }}' {% endfor %}else t.word end as shown,
                lower(t.word) in ('{{ (subject_words + ['pz', 'p&z']) | join("', '") }}')     as is_subject,
                lower(t.word) in ('{{ (subject_words + topic_words + joining_words + local_words + (whole_words.keys() | list)) | join("', '") }}')
                    or strpos(' ' || lower(r.place_name) || ' ', ' ' || lower(t.word) || ' ') > 0
                    or strpos(cn.names, ' ' || lower(t.word) || ' ') > 0                    as is_known
            from regexp_split_to_table(btrim(regexp_replace(regexp_replace(
                    -- a county's "BOC" is its Board of Commissioners; a city's may be its Board of Control
                    case when r.jurisdiction_type = 'county'
                        then regexp_replace(r.full_name, '\m(bocc?|(?<!of )(?<!county )commissioners)\M', 'Board of Commissioners', 'i')
                        else r.full_name end,
                    '\m(agendas?|minutes|packets?|{{ (versions + noise) | join('|') | replace('|revision|', '|revision(?! commission)|') }})\M', ' ', 'gi'),
                    '^\s*((of|and|for|the|with|&)\s+)+|(\s+(of|and|for|the|with|notice|&))+\s*$', '', 'gi')), '\s+') with ordinality as t(word, n)
            where t.word <> '' and t.word !~* '^[a-z]$'
        ) as w
    ) as x on true
    where r.copy = 1
      and not (r.url like '%/viewfile/archivedagenda/%' and r.has_current_agenda)

),

-- a copy the government took down: it put up this board's file of the day again without something, or this file's name
-- ("PB-Agenda-Packet-11-17-26-REDACTED.pdf"). A board either address leaves out may be the same one.
redacted_file as materialized (

    select distinct a.jurisdiction_id, {{ web_address_file_key('a.names[cardinality(a.names)]') }} as file_key
    from named as a
    where a.url ~ 'redact'
      -- "agenda-redacted.pdf" says nothing of which day's agenda it was: only its own day (below) is taken out
      and {{ web_address_file_key('a.names[cardinality(a.names)]') }} ~ '[0-9]{4}'

),

redacted_day as materialized (

    select distinct jurisdiction_id, doc_date, document_type, board from final where is_redacted

),

withdrawn as materialized (

    select r.jurisdiction_id, r.original_url
    from final as r
    where not r.is_redacted
      and (
          exists (
              select 1 from redacted_day as c
              where c.jurisdiction_id = r.jurisdiction_id and c.doc_date = r.doc_date and c.document_type = r.document_type
                and (c.board is null or r.board is null or strpos(c.board, r.board) > 0 or strpos(r.board, c.board) > 0)
          )
          or exists (
              select 1 from redacted_file as c where c.jurisdiction_id = r.jurisdiction_id and c.file_key = r.file_key
          )
      )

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
where not exists (
    select 1 from withdrawn as w
    where w.jurisdiction_id = r.jurisdiction_id and w.original_url = r.original_url
)
