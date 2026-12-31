{#- enable_nestloop is off because Postgres expects one file a day here and then compares every pair in a loop. -#}
{{
    config(
        materialized='table',
        pre_hook=["set local enable_nestloop = off"],
        indexes=[
            {'columns': ['video_id']},
            {'columns': ['document_url']}
        ],
        tags=['marts', 'meeting', 'documents']
    )
}}

/*
    public.meeting_official_document: the government's own agendas and minutes for a recorded meeting (#5714), so a
    meeting page can show them beside its video. GET /api/meeting-documents?video_id=... reads it.

    GRAIN: one row per (video_id, document_url). PK: meeting_official_document_id, the md5 of the two.
    video_id is the key of meeting_body_type: a YouTube id, or 'openpublica:<meeting_id>'.

    WHICH FILE IS WHICH MEETING'S (precision first: a file is called this meeting's only when the record says so).
    A file and a recording must be of the same place and the same date: the date in the recording's title ("Feb 04, 2025"),
    or else the recording's own. Then match_basis says why:
      * same_board            the file's name and the recording's name are the same board (same body type, and for boards that
                              share a type also a word of the name and the same kind: "Zoning Board of Appeals" is not
                              "Planning and Zoning"), in the same sitting (a work session's agenda is not the evening
                              meeting's, and a council's own agenda is not its briefing's). A file the source ties to the
                              recording (the same Granicus clip, or an analyzed meeting that links it, when the two
                              names agree) goes first; of two such files of one type, the one whose name is nearer the
                              recording's. When a board has two files of one type that day, the one
                              whose name is nearer the recording's is taken; on a tie, neither. A recording filed under
                              the council whose title is another board's ("Planning Board Meeting") has no council file;
      * same_place_and_day    everything else of that place and day. is_this_meeting is false: the page lists these apart,
                              as other files from that day.
    A file with no board in its name (CivicPlus files read before #5716) is never this meeting's: taken as the day's only
    meeting, 29 of 32 checked were right (2026-12-30), under the 95 in 100 asked of this table. same_board: 38 of 40.

    FILES ARCHIVE.ORG SAVED (source 'web_archive', #5880) come from the government's own website. They follow the same rules,
    and only fill gaps: one goes when another source has the board's file of that kind. Their name is read from an address, so
    they have one rule more: the name may hold no word the recording's lacks, and the recording may not name another town.

    ONE COPY: a place that lists a meeting on two platforms (Granicus and Legistar) shows its file once.

    LEFT OUT: files whose name says the meeting was cancelled, and Swagit's agenda links, which no longer open at the
    source (6 of 7 tried on 2026-12-30 were 404).

    SOURCE: meeting_body_type, int_recorded_meeting, meeting_source_map, event_meeting_document,
            event_meeting, jurisdictions, meeting_body_type_pattern.
*/

with recording as materialized (
    select
        b.video_id,
        b.jurisdiction_id,
        b.state_code,
        b.state,
        -- the date in the recording's title, when the recording was put up after it: a video's date is often the next day's.
        -- A title that gives a later day than ours was wrong each time we checked, and one much earlier is another date
        -- ("Canvass of November 3, 2026 General Election Results").
        case
            when t.title_date between b.meeting_date - 10 and b.meeting_date then t.title_date
            else b.meeting_date
        end::date                                 as meeting_date,
        b.body_type,
        coalesce(s.meeting_key, b.video_id)       as meeting_key,
        concat_ws(' ', b.body_name, r.title)      as recording_name,
        -- filed under the council, but the title is another board's: "Planning Board Meeting", "Boston School Committee",
        -- "Police Pension Board". The word before "board" says which: "City Commission" and "Miramar Commission" are the
        -- council itself, and so is any title that names the council. A recording with no title keeps its board.
        coalesce(b.body_type in ('council', 'county_commission')
            and r.title ~* '\m(board|commission|committee|authority|agency)\M'
            and r.title !~* '\m(council|alder\w*|commissioners|select ?(board|men)|trustees|supervisors|(city|town|county|village) (board|commission)|court|legislature|mayor|joint)\M'
            and (
                r.title ~* '\m(planning|zoning|appeals|adjustments?|human services?|parks|recreation|library|historic\w*|preservation|railroad|housing|health|redevelopment|utilit\w+|ethics|airport|transit|conservation|school)\M[^,;:]{0,30}\m(board|commission|committee|authority|agency)\M'
                or exists (
                    select 1
                    from regexp_matches(r.title, '([a-z.'']+)\s+(?:board|commission|authority|agency)\M', 'gi') as w(word)
                    where lower(w.word[1]) !~ '^(the|a|of|and|city|town|township|county|parish|village|borough|municipal|metro|metropolitan|regular|special|called|emergency|full|entire|governing|executive|monthly|weekly|first|second|third|fourth|fifth|morning|afternoon|evening|night|live|virtual|hybrid|draft|(jan|febr)uary|march|april|may|june|july|august|(septem|octo|novem|decem)ber|jan|feb|mar|apr|jun|jul|aug|sept?|oct|nov|dec|(mon|tues|wednes|thurs|fri|satur|sun)day)$'
                      and position(regexp_replace(lower(w.word[1]), 's$', '') in lower(coalesce(p.name, ''))) = 0
                )
            ), false)                             as is_other_board
    from {{ ref('meeting_body_type') }} as b
    left join {{ ref('int_recorded_meeting') }} as r on r.video_id = b.video_id
    left join {{ ref('meeting_source_map') }} as s on s.source_id = b.video_id
    left join {{ ref('jurisdictions') }} as p on p.jurisdiction_id = b.jurisdiction_id
    left join lateral (
        select {{ date_in_title('r.title') }} as title_date
        where r.title ~ '20[0-9]{2}|[0-9][./-][0-9]{1,2}[./-][0-9]'  -- no date is written without one of these
        offset 0  -- so the title is read once
    ) as t on true
    where b.meeting_date is not null
      and b.jurisdiction_id in (select d.jurisdiction_id from {{ ref('event_meeting_document') }} as d)
),

recording_day as materialized (
    select distinct jurisdiction_id, meeting_date
    from recording
),

document as materialized (
    -- one file is listed under its address with and without "www." (3,962 in the other files of the day, 30 December 2026)
    select distinct on (d.jurisdiction_id, d.doc_date, regexp_replace(d.document_url, '^https?://(www\.)?', '', 'i'))
        d.jurisdiction_id,
        d.doc_date,
        d.document_url,
        d.document_type,
        nullif(btrim(d.meeting_title), '') as document_title,
        -- a file on the government's own site often says more in its file name than its link did
        nullif(btrim(concat_ws(' ', d.meeting_title,
            case when d.source = 'own_website' then regexp_replace(substring(d.document_url from '[^/]+$'), '%20|[-_+.]', ' ', 'g') end)), '')
                                           as full_name,
        d.source,
        -- a 'web_archive' file was linked by the board in its address, which says no more than the name compared below
        case when d.source <> 'web_archive' then e.video_id end as linked_video_id
    from {{ ref('event_meeting_document') }} as d
    inner join recording_day as y on y.jurisdiction_id = d.jurisdiction_id and y.meeting_date = d.doc_date
    left join {{ ref('event_meeting') }} as e on e.event_meeting_id = d.event_meeting_id
    where d.document_type in ('agenda', 'minutes')
      and d.document_url ~* '^https?://'
      and d.source <> 'swagit'
      and coalesce(d.meeting_title, '') !~* '\mcancell?(ed|ation)\M'
    order by d.jurisdiction_id, d.doc_date, regexp_replace(d.document_url, '^https?://(www\.)?', '', 'i'),
        (e.video_id is not null) desc, (d.meeting_title is not null) desc, d.document_url
),

-- each name is read once, however many files carry it
document_name as materialized (
    select
        n.full_name,
        (
            select p.body_type
            from {{ ref('meeting_body_type_pattern') }} as p
            where n.full_name ~* p.pattern and p.body_type <> 'none'
            order by p.priority::int
            limit 1
        )                                                        as raw_type,
        {{ meeting_name_words('n.full_name') }}             as words,
        {{ meeting_name_kinds('n.full_name') }}             as kinds,
        {{ meeting_name_sitting('n.full_name') }}           as sitting,
        {{ meeting_name_all_words('n.full_name') }}              as all_words
    from (select distinct full_name from document where full_name is not null) as n
),

recording_name as materialized (
    select
        n.recording_name,
        {{ meeting_name_words('n.recording_name') }}             as words,
        {{ meeting_name_kinds('n.recording_name') }}             as kinds,
        {{ meeting_name_sitting('n.recording_name') }}           as sitting,
        {{ meeting_name_all_words('n.recording_name') }}         as all_words
    from (
        select distinct r.recording_name
        from recording as r
        inner join (select distinct jurisdiction_id, doc_date from document) as y
            on y.jurisdiction_id = r.jurisdiction_id and y.doc_date = r.meeting_date
    ) as n
),

typed as materialized (
    select
        d.*,
        -- an agenda and its packet, saved from the government's own site by archive.org, are two files of one meeting (#5880)
        d.source = 'web_archive' and concat_ws(' ', d.document_title, d.document_url) ~* 'packet' as is_own_packet,
        case
            when n.raw_type <> 'governing_board' then n.raw_type
            when n.raw_type is null then null
            when j.jurisdiction_type ilike '%county%' then 'county_commission'
            when j.jurisdiction_type ilike '%school%' then 'school_board'
            else 'council'
        end                                as body_type,
        coalesce(n.words, '{}'::text[])    as words,
        coalesce(n.kinds, '')              as kinds,
        n.sitting,
        coalesce(n.all_words, '{}'::text[]) as all_words,
        -- one platform writes "5:00 p.m. City Council" where the other writes "City Council Meeting"
        coalesce(nullif({{ platform_meeting_body_key("regexp_replace(d.document_title, '\s+meeting\M', '', 'gi')") }}, ''), 'url:' || d.document_url) as body_key,
        {{ meeting_name_words('j.name') }} as place_words,
        j.name                             as place_name
    from document as d
    left join {{ ref('jurisdictions') }} as j on j.jurisdiction_id = d.jurisdiction_id
    left join document_name as n on n.full_name = d.full_name
),

matched as materialized (
    select
        r.video_id, r.meeting_key, r.jurisdiction_id, r.state_code, r.state, r.meeting_date,
        d.document_url, d.document_type, d.document_title, d.source, d.body_type, d.body_key, d.is_own_packet,
        -- 'granicus:<host>:clip<n>' is the recording whose own agenda page is https://<host>/AgendaViewer.php?...clip_id=<n>
        coalesce(
            r.video_id like 'granicus:%'
            and split_part(d.document_url, '/', 3) = split_part(r.video_id, ':', 2)
            and substring(d.document_url from 'clip_id=(\d+)') = substring(r.video_id from 'clip(\d+)$'),
            false
        )                                                           as is_same_clip,
        coalesce(d.linked_video_id = r.video_id, false)             as is_same_record,
        coalesce(d.words && rn.words, false)                        as is_word_shared,
        coalesce(d.sitting = rn.sitting, false)                     as is_same_sitting,
        -- the file is the council's own meeting and the recording its briefing, or the other way round
        coalesce((d.sitting = 'work') <> (rn.sitting = 'work'), false) as is_other_sitting,
        -- not even when it is the only file: the council's agenda on its briefing, or a work session's on the evening
        -- meeting, unless the file is of both ("Workshop and Regular Meeting")
        coalesce(
            (d.sitting = 'work') <> (rn.sitting = 'work')
            and not (d.sitting = 'work' and d.full_name ~* '\mregular\M'),
            false
        )                                                           as is_wrong_sitting,
        coalesce(
            r.body_type = d.body_type
            and not r.is_other_board
            and d.kinds = coalesce(rn.kinds, '')
            and (
                r.body_type in ('council', 'county_commission', 'school_board', 'board_of_health', 'housing_authority')
                or exists (
                    select 1 from unnest(d.words) as w(word)
                    where w.word = any(rn.words) and not w.word = any(d.place_words)
                )
            )
            and (d.source <> 'web_archive' or (
                -- #5880: a file known only by its address must hold no word the recording's name lacks ("Canoe Launch City
                -- Council" is one item's paper), and neither may be a sitting the other isn't
                not exists (
                    select 1 from unnest(d.all_words) as w(word)
                    where not w.word = any(rn.all_words)
                      and w.word !~ '^(council|board|commission|commissioners|committee|mayor|select|selectmen|regular|reg|special|session|work|workshop|study|mtg|public|hearing|notice|draft|rev|revision|edited|ada)$'
                )
                and (r.recording_name ~* '\m(conference|trustees)\M') = (d.full_name ~* '\m(conference|trustees)\M')
                -- an Indiana county has a council and commissioners, both read as county_commission
                and not (
                    r.body_type = 'county_commission'
                    and (d.full_name ~* '\mcouncil\M' and r.recording_name ~* '\mcommission(ers?)?\M' and r.recording_name !~* '\mcouncil\M'
                        or d.full_name ~* '\mcommission(ers?)?\M' and r.recording_name ~* '\mcouncil\M' and r.recording_name !~* '\mcommission(ers?)?\M')
                )
                -- "Montezuma County Board of Health Meeting" is filed under the county's board, whose minutes these are not
                and coalesce(lower(d.full_name) like '%' || substring(lower(r.recording_name)
                    from '\mboard of (health|education|appeals|adjustment|elections?|equalization|assessors|review|ethics)\M') || '%', true)
                -- a channel that films its neighbours too: "Village of Armada Planning Commission" filed under Memphis
                and not exists (
                    select 1 from regexp_matches(r.recording_name, '\m(?:city|town|township|village|borough|county) of ([a-z]+)', 'gi') as g(place)
                    where position(lower(g.place[1]) in lower(d.place_name)) = 0
                )
                -- "Franklin Township" filed under Franklin borough: a place with a 7-digit code is not a township
                and not (d.jurisdiction_id ~ '_[0-9]{7}$' and strpos(lower(r.recording_name), lower(d.place_name) || ' township') > 0)
            )),
            false
        )                                                           as is_same_board,
        -- how near the two names are: a shared word counts for the file, a word only the file has counts against it
        (
            select count(*) filter (where w.word = any(rn.all_words)) * 2
                   - count(*) filter (where not w.word = any(rn.all_words))
            from unnest(d.all_words) as w(word)
        ) + case when d.sitting = rn.sitting then 3 else 0 end      as name_score
    from recording as r
    inner join typed as d on d.jurisdiction_id = r.jurisdiction_id and d.doc_date = r.meeting_date
    left join recording_name as rn on rn.recording_name = r.recording_name
),

-- the analyzed meeting that carries a file was sometimes another one of that day ("Public Projects Committee" on the
-- Public Safety Committee's), so its link counts only when the names agree
linked as (
    select
        m.*,
        m.is_same_clip
            or (m.is_same_record and (m.is_same_board or m.is_word_shared) and not m.is_other_sitting) as is_linked
    from matched as m
),

-- one copy of a file: of the platforms that list the same name that day, the one tied to the recording, else the first here
ranked as (
    select
        m.*,
        first_value(m.source) over (
            partition by m.video_id, m.document_type, m.body_key
            order by
                m.is_linked desc,
                array_position(array['legistar', 'civicclerk', 'granicus', 'suiteone'], m.source) nulls last,
                m.source
        )                                                                                         as kept_source,
        -- Granicus lists a finished meeting by its event and by its clip: the clip's page is the one that stays
        bool_or(m.source = 'granicus' and m.document_url ~ 'clip_id=') over (
            partition by m.video_id, m.document_type, m.body_key
        )                                                                                         as has_clip,
        -- #5880: another source has this board's file of this kind, so the copy archive.org saved is not a second one
        bool_or(m.source <> 'web_archive' and (m.is_same_board or m.is_linked)) over (
            partition by m.video_id, m.document_type
        )                                                                                         as is_held
    from linked as m
),

pair as materialized (
    select *
    from ranked
    where source = kept_source
      and not (source = 'granicus' and has_clip and document_url !~ 'clip_id=')
      and not (source = 'web_archive' and is_same_board and is_held)
),

board_day as (
    select jurisdiction_id, meeting_date, body_type, count(distinct meeting_key) as n_recordings
    from pair
    where is_same_board
    group by 1, 2, 3
),

scored as (
    select
        p.*,
        b.n_recordings                                                                            as n_board_recordings,
        bool_or(p.is_linked) over w                                                               as has_linked,
        count(*) filter (where p.is_same_board) over w                                            as n_board_files,
        max(p.name_score) filter (where p.is_same_board) over w                                   as best_score,
        max(p.name_score) filter (where p.is_linked) over w                                       as best_linked_score
    from pair as p
    left join board_day as b
        on b.jurisdiction_id = p.jurisdiction_id and b.meeting_date = p.meeting_date and b.body_type = p.body_type
    window w as (partition by p.video_id, p.document_type, p.is_own_packet)
),

judged as (
    select
        s.*,
        case
            when s.is_linked and s.name_score = s.best_linked_score then 'same_board'
            when s.has_linked then 'same_place_and_day'
            when s.is_same_board
                and s.name_score = s.best_score
                and count(*) filter (where s.is_same_board and s.name_score = s.best_score)
                    over (partition by s.video_id, s.document_type, s.is_own_packet) = 1
                and (s.is_same_sitting or (s.n_board_recordings = 1 and s.n_board_files = 1 and not s.is_wrong_sitting)) then 'same_board'
            else 'same_place_and_day'
        end as match_basis
    from scored as s
)

select
    md5(j.video_id || '|' || j.document_url)::text  as meeting_official_document_id,
    j.video_id::text                                as video_id,
    j.jurisdiction_id::text                         as jurisdiction_id,
    j.state_code::text                              as state_code,
    j.state::text                                   as state,
    j.meeting_date::date                            as meeting_date,
    (case
        when j.document_type = 'agenda' and concat_ws(' ', j.document_title, j.document_url) ~* 'packet' then 'packet'
        else j.document_type
    end)::text                                      as document_type,
    j.document_url::text                            as document_url,
    -- "Event, Board of Commissioners on 2025-12-02 9:00 AM Open Video Only in Windows Media Player" reads "Board of Commissioners"
    nullif(btrim(regexp_replace(
        regexp_replace(
            regexp_replace(j.document_title, '^\s*(meeting\s+)?(name|body|type|event|meeting)\s*,\s*', '', 'i'),
            '\s*open video only in windows media player.*$', '', 'i'),
        '\s+on \d{4}-\d{2}-\d{2}(\s+\d{1,2}:\d{2}\s*[ap]m)?', '', 'i')), '')::text as document_title,
    j.body_type::text                               as body_type,
    j.match_basis::text                             as match_basis,
    (j.match_basis <> 'same_place_and_day')::boolean as is_this_meeting,
    j.source::text                                  as source
from judged as j
