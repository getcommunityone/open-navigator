/*
    #2780: possible (public comment, vote) pairs in the same Open Publica meeting, for Jev to confirm (#2779).

    GRAIN: one row per (openpublica_meeting_comment_id, openpublica_meeting_vote_id), at most 5 per comment.

    A pair shares at least one distinctive word between the comment and the vote's item label: 5+ letters, not a
    number, not a generic meeting word (approved, ordinance, budget, council, ...). Words in the label's parentheses
    (item numbers, mover names) are left out. Labels over 160 characters are notes, not items, and are skipped.
    A comment that names a vote's item number (same rule as openpublica_meeting_vote.item_key) is linked exactly in
    openpublica_meeting_comment and gets no candidates here.

    Word overlap alone was about 80% right on a 25-row check (2026-12-09): place names and common nouns match the
    wrong item. So a candidate is a question for Jev, never a link by itself.
*/

{%- set stop_words = [
    'approved','approve','approves','adopted','adopt','adopts','motion','second','reading','council','ordinance',
    'ordinances','resolution','resolutions','amendment','amendments','meeting','items','calendar','consent','public',
    'hearing','hearings','denied','passed','continued','minutes','agenda','unanimously','unanimous','request',
    'requests','including','related','first','final','update','updates','report','reports','discussion','action',
    'actions','other','general','street','avenue','approval','approvals','contract','contracts','business',
    'presentation','presentations','presented','comments','comment','members','member','board','commission',
    'committee','subcommittee','county','department','program','programs','project','projects','staff','authorized',
    'accepted','tabled','postponed','referred','votes','voted','three','plans','order','session','special','regular',
    'after','under','about','their','which','directed','proposed','proposal','review','services','service','funding',
    'budget','fiscal','annual','policy','process','agreement','agreements','element','international','awareness',
    'month','national','despite','neighborhood','opposition','several','speakers','property','district','system',
    'change','changes','school','schools','community','residents','support','concerns','financial','recreation',
    'parks','there','these','those','would','could','should','within','without','between','following','further',
    'during','before','because','against','concern','spoke','asked','urged','requested','expressed','noted','stated',
    'city','town','village','mayor','vote','item','plan'
] -%}

with

c as (
    select openpublica_meeting_comment_id, meeting_id, lower(coalesce(comment_text, '')) as t
    from {{ ref('int_openpublica_comment__speaker') }}
),

v as (
    select openpublica_meeting_vote_id, meeting_id, item_label, item_key
    from {{ ref('openpublica_meeting_vote') }}
),

-- Comments that name a vote's item number are linked exactly downstream: no candidates.
exact as (
    select distinct c.openpublica_meeting_comment_id
    from c
    join v on v.meeting_id = c.meeting_id
    where v.item_key is not null
      and (regexp_match(c.t, '\m(\d{3,4}-\d{1,5}|\d{2}-\d{2,5})\M'))[1] = v.item_key
),

vote_words as (
    select v.openpublica_meeting_vote_id, v.meeting_id, v.item_label, w.word
    from v
    cross join lateral (
        select distinct word
        from regexp_split_to_table(lower(regexp_replace(coalesce(v.item_label, ''), '\([^)]*\)', '', 'g')), '[^a-z0-9]+') as word
        where length(word) >= 5
          and word !~ '^\d+$'
          and word not in ({% for w in stop_words %}'{{ w }}'{% if not loop.last %},{% endif %}{% endfor %})
    ) w
    where length(coalesce(v.item_label, '')) <= 160
),

pairs as (
    select
        c.openpublica_meeting_comment_id,
        vw.openpublica_meeting_vote_id,
        c.meeting_id,
        vw.item_label,
        count(*)::integer as shared_words
    from c
    join vote_words vw on vw.meeting_id = c.meeting_id
    where c.t ~ ('\m' || vw.word || '\M')
      and not exists (select 1 from exact e where e.openpublica_meeting_comment_id = c.openpublica_meeting_comment_id)
    group by 1, 2, 3, 4
),

ranked as (
    select
        p.*,
        row_number() over (
            partition by p.openpublica_meeting_comment_id
            order by p.shared_words desc, p.openpublica_meeting_vote_id
        )::integer as candidate_rank
    from pairs p
)

select
    openpublica_meeting_comment_id::text as openpublica_meeting_comment_id,
    openpublica_meeting_vote_id::text    as openpublica_meeting_vote_id,
    meeting_id::text                     as meeting_id,
    item_label::text                     as item_label,
    shared_words::integer                as shared_words,
    candidate_rank::integer              as candidate_rank
from ranked
where candidate_rank <= 5
