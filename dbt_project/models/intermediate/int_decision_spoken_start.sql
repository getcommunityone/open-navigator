{{
    config(
        materialized='table',
        tags=['intermediate', 'clips'],
        indexes=[
            {'columns': ['decision_media_anchor_id'], 'unique': True},
            {'columns': ['analysis_id', 'decision_id']},
            {'columns': ['video_id']}
        ],
        pre_hook=["set local enable_nestloop = off"]
    )
}}

/*
    Where a recording's own timed words introduce each decision (#5989), so a clip starts on its item.

    GRAIN: one row per decision with a discussion window (stg_decision_media_anchor) whose recording has timed words.
    PK   : decision_media_anchor_id.

    The start the AI reading gave (read_start_seconds) is often wrong. Where the reading had a transcript with no times
    it was a guess, and with times about half of 282 starts were not where the item is. So the start is checked against
    the words, by rule, with no AI:

      1. Each word of the headline and the statement (decision_start_common_words left out, a final s dropped) is worth
         more the fewer caption lines of the recording say it; a word only in the statement counts for 0.6.
      2. Every line that says one of them is a possible start, worth the different words said in the 45 seconds from it.
      3. as_read: the words near the reading's own start (5 seconds before it to 30 after) are worth at least 0.6 of the
         best place in the recording. The reading's start stays.
      4. moved: otherwise the start is the first line of the best passage. Places worth 0.75 of the best count, those
         within two minutes of each other are one passage, and the passage nearest the reading's window wins. Where the
         headline's own words were said earlier, at most ten minutes before and with no other item called or voted on in
         between, the item was already open: it starts there. Last, the line that calls the item ("item number 5", "an
         ordinance") is taken when it is at most 20 seconds before, or the line that ends the item before when it comes
         in the 45 seconds after.
      5. not_found: the best place says under half of what the words are worth, or too little to tell. No start.

    A start found within a minute of the reading's own, with half the best place's worth already there, is as_read: the
    two agree, and the reading's is kept.

    spoken_end_seconds keeps the length the reading gave, and never passes the last timed words. Never rewrites the
    reading: stg_decision_media_anchor still says what it gave.

    enable_nestloop is off because Postgres expects a handful of words and then compares every pair in a loop.
*/

with decision as (
    select
        a.decision_media_anchor_id,
        a.analysis_id,
        a.decision_id,
        m.video_id::text                     as video_id,
        a.window_start_seconds::float8       as read_start,
        a.window_end_seconds::float8         as read_end,
        d.headline,
        d.decision_statement
    from {{ ref('stg_decision_media_anchor') }} as a
    inner join {{ ref('event_meeting') }} as m on m.event_meeting_id = a.analysis_id
    inner join {{ ref('event_decision') }} as d on d.analysis_id = a.analysis_id and d.decision_id = a.decision_id
    where a.window_start_seconds is not null
),

line as (
    select video_id, line_no, start_seconds::float8 as start_seconds, cue_text
    from {{ ref('int_decision_recording_line') }}
),

recording as (
    select video_id, count(*) as line_count, max(start_seconds) as last_start
    from line
    group by video_id
),

decision_word as materialized (
    select
        d.decision_media_anchor_id,
        d.video_id,
        {{ spoken_word_stem('w.word') }} as word,
        bool_or(w.in_headline)           as in_headline
    from decision as d
    cross join lateral (
        select unnest({{ spoken_words('d.headline') }}) as word, true as in_headline
        union all
        select unnest({{ spoken_words('d.decision_statement') }}), false
    ) as w
    where d.video_id in (select video_id from recording)
      and (length(w.word) > 2 or w.word ~ '^[0-9]+$')
      and w.word <> all ({{ decision_start_common_words() }})
    group by 1, 2, 3
),

wanted as (
    select distinct video_id, word from decision_word
),

line_token as materialized (
    select l.video_id, l.line_no, l.start_seconds, {{ spoken_word_stem('w.word') }} as word
    from line as l
    cross join lateral unnest({{ spoken_words('l.cue_text') }}) as w(word)
),

line_word as materialized (
    select distinct t.video_id, t.line_no, t.start_seconds, t.word
    from line_token as t
    inner join wanted as q on q.video_id = t.video_id and q.word = t.word
),

word_lines as (
    select video_id, word, count(*) as lines_with_word from line_word group by video_id, word
),

hit as materialized (
    select
        dw.decision_media_anchor_id,
        lw.line_no,
        lw.start_seconds,
        lw.word,
        dw.in_headline,
        ln(1 + r.line_count::float8 / wl.lines_with_word) * case when dw.in_headline then 1.0 else 0.6 end as worth
    from decision_word as dw
    inner join word_lines as wl on wl.video_id = dw.video_id and wl.word = dw.word
    inner join recording as r on r.video_id = dw.video_id
    inner join line_word as lw on lw.video_id = dw.video_id and lw.word = dw.word
),

decision_worth as (
    select decision_media_anchor_id, sum(worth) as total_worth
    from (select distinct decision_media_anchor_id, word, worth from hit) as w
    group by decision_media_anchor_id
),

-- Each word counts once in the 45 seconds from a line: only its last time there.
hit_next as (
    select *, floor(start_seconds / 45)::integer as block, lead(start_seconds) over (partition by decision_media_anchor_id, word order by line_no) as said_again_at
    from hit
),

place as materialized (
    -- Matched on 45-second blocks first, so a line meets only the words near it.
    select
        p.decision_media_anchor_id,
        p.line_no,
        p.start_seconds,
        sum(h.worth)                                          as worth,
        coalesce(sum(h.worth) filter (where h.in_headline), 0) as headline_worth
    from (
        select distinct h.decision_media_anchor_id, h.line_no, h.start_seconds, floor(h.start_seconds / 45)::integer + n.step as block
        from hit as h
        cross join (values (0), (1)) as n(step)
    ) as p
    inner join hit_next as h
        on h.decision_media_anchor_id = p.decision_media_anchor_id
       and h.block = p.block
       and h.line_no >= p.line_no
       and h.start_seconds <= p.start_seconds + 45
       and (h.said_again_at is null or h.said_again_at > p.start_seconds + 45)
    group by 1, 2, 3
),

best as (
    select
        p.decision_media_anchor_id,
        max(p.worth) as best_worth,
        max(p.headline_worth) as best_headline_worth,
        coalesce(max(p.worth) filter (
            where p.start_seconds between d.read_start - 5 and d.read_start + 30
        ), 0)        as near_worth
    from place as p
    inner join decision as d using (decision_media_anchor_id)
    group by 1
),

good as (
    select
        p.*,
        case when p.start_seconds - lag(p.start_seconds) over w <= 120 then 0 else 1 end as starts_passage
    from place as p
    inner join best as b using (decision_media_anchor_id)
    where p.worth >= 0.75 * b.best_worth
    window w as (partition by p.decision_media_anchor_id order by p.line_no)
),

passage as (
    select decision_media_anchor_id, min(start_seconds) as first_start, max(start_seconds) as last_start
    from (
        select *, sum(starts_passage) over (partition by decision_media_anchor_id order by line_no) as passage_no from good
    ) as g
    group by decision_media_anchor_id, passage_no
),

chosen as (
    select distinct on (p.decision_media_anchor_id) p.decision_media_anchor_id, d.video_id, p.first_start
    from passage as p
    inner join decision as d using (decision_media_anchor_id)
    order by
        p.decision_media_anchor_id,
        case
            when p.last_start < d.read_start - 60 then d.read_start - p.first_start
            when p.first_start > greatest(d.read_end, d.read_start + 60) then p.first_start - greatest(d.read_end, d.read_start + 60)
            else 0
        end,
        p.first_start
),

-- Where the item before was still going, in the ten minutes before the passage.
item_before as (
    select c.decision_media_anchor_id, c.video_id, c.first_start, max(l.start_seconds) as last_over
    from chosen as c
    left join line as l
        on l.video_id = c.video_id
       and l.start_seconds between c.first_start - 600 and c.first_start - 5
       and l.cue_text ~* {{ item_over_pattern() }}
    group by 1, 2, 3
),

opened as (
    select i.decision_media_anchor_id, i.video_id, coalesce(min(p.start_seconds), i.first_start) as first_start
    from item_before as i
    inner join best as b using (decision_media_anchor_id)
    left join place as p
        on p.decision_media_anchor_id = i.decision_media_anchor_id
       and b.best_headline_worth >= 6
       and p.headline_worth >= 0.75 * b.best_headline_worth
       and p.start_seconds >= greatest(i.first_start - 600, coalesce(i.last_over, 0) - 15)
       and p.start_seconds < i.first_start - 60
    group by i.decision_media_anchor_id, i.video_id, i.first_start
),

-- A start up to 45 seconds early can begin in the vote on the item before. It waits for the last line that ends that item
-- or calls this one, when the words from there are still worth as much.
turned as (
    select o.decision_media_anchor_id, max(l.start_seconds) as turn_start
    from opened as o
    inner join line as l
        on l.video_id = o.video_id
       and l.start_seconds > o.first_start
       and l.start_seconds <= o.first_start + 45
       and l.cue_text ~* {{ item_over_pattern() }}
    inner join good as g
        on g.decision_media_anchor_id = o.decision_media_anchor_id
       and g.start_seconds between l.start_seconds and l.start_seconds + 10
    group by o.decision_media_anchor_id
),

called as (
    select
        o.decision_media_anchor_id,
        coalesce(
            max(t.turn_start),
            max(l.start_seconds) filter (where l.cue_text ~* {{ item_called_pattern() }}),
            o.first_start
        ) as found_start
    from opened as o
    inner join line as l
        on l.video_id = o.video_id
       and l.start_seconds between o.first_start - 20 and o.first_start
    left join turned as t on t.decision_media_anchor_id = o.decision_media_anchor_id
    group by o.decision_media_anchor_id, o.first_start
),

judged as (
    select
        d.*,
        r.last_start,
        c.found_start,
        b.best_worth / nullif(w.total_worth, 0) as match_share,
        case
            when b.best_worth is null then 'not_found'
            when b.best_worth >= 6 and b.near_worth >= 0.6 * b.best_worth then 'as_read'
            when b.best_worth >= 6 and b.near_worth >= 0.5 * b.best_worth and abs(c.found_start - d.read_start) <= 60 then 'as_read'
            when b.best_worth >= 8 and b.best_worth >= 0.5 * w.total_worth then 'moved'
            else 'not_found'
        end as start_source
    from decision as d
    inner join recording as r using (video_id)
    left join best as b using (decision_media_anchor_id)
    left join decision_worth as w using (decision_media_anchor_id)
    left join called as c using (decision_media_anchor_id)
),

placed as (
    select
        *,
        case start_source when 'as_read' then read_start when 'moved' then found_start end as spoken_start
    from judged
)

select
    decision_media_anchor_id,
    analysis_id,
    decision_id,
    video_id,
    read_start::numeric(12, 3)                                                        as read_start_seconds,
    read_end::numeric(12, 3)                                                          as read_end_seconds,
    spoken_start::numeric(12, 3)                                                      as spoken_start_seconds,
    -- The last timed line has no end, so it is given 15 seconds.
    case when spoken_start is not null
        then greatest(spoken_start, least(spoken_start + read_end - read_start, last_start + 15))
    end::numeric(12, 3)                                                               as spoken_end_seconds,
    match_share::numeric(5, 4)                                                        as match_share,
    start_source
from placed
