-- Seed for the `db` tests (#1662). SYNTHETIC rows: the place names are real so the awkward forms are realistic, but
-- every video, meeting, company and count here is invented for the test and describes nothing that happened.
-- Each table has only the columns the queries under test read. A new database bug adds its awkward rows here.

create table data_center_meeting_mention (
    video_id text not null,
    state_code text not null,
    jurisdiction_name text
);

create table topic_transcript_link (
    topic_transcript_link_id bigint primary key,
    topic_id int not null,
    video_id text not null,
    state_code text,
    city text,
    jurisdiction_name text,
    event_title text
);

-- The columns of public.jurisdictions that the canonical city name reads (#1354).
create table jurisdictions (
    jurisdiction_id text primary key,
    name text,
    display_name text,
    state_code text not null,
    jurisdiction_type text not null,
    population int
);

create table topic_company (
    topic_company_id bigint primary key,
    topic_query_id text not null,
    company_key text not null,
    company_name text not null,
    aliases text,
    website_url text,
    master_org_id text
);

create table topic_company_mention (
    topic_company_id bigint not null,
    mention_kind text not null,
    title text,
    event_date date,
    jurisdiction_name text,
    state_code text,
    url text,
    evidence text
);

-- One city stored three ways (4 meetings), its county (3), its school district (2), a neighbour (1),
-- and the same city name in another state (1).
insert into data_center_meeting_mention (video_id, state_code, jurisdiction_name) values
    ('syn-v01', 'AL', 'Tuscaloosa'),
    ('syn-v02', 'AL', 'Tuscaloosa'),
    ('syn-v03', 'AL', 'City of Tuscaloosa'),
    ('syn-v04', 'AL', 'Tuscaloosa city'),
    ('syn-v05', 'AL', 'Tuscaloosa County'),
    ('syn-v06', 'AL', 'Tuscaloosa County'),
    ('syn-v07', 'AL', 'Tuscaloosa County'),
    ('syn-v08', 'AL', 'Tuscaloosa City School District'),
    ('syn-v09', 'AL', 'Tuscaloosa City School District'),
    ('syn-v10', 'AL', 'Northport'),
    ('syn-v11', 'GA', 'Tuscaloosa'),
    ('syn-v12', 'AL', null);

insert into topic_transcript_link (topic_transcript_link_id, topic_id, video_id, state_code, city, jurisdiction_name) values
    (1, 100001, 'syn-v01', 'AL', 'Tuscaloosa', 'Tuscaloosa'),
    (2, 100001, 'syn-v03', 'AL', null, 'City of Tuscaloosa'),
    (3, 100001, 'syn-v04', 'AL', 'Tuscaloosa', 'Tuscaloosa city'),
    (4, 100001, 'syn-v05', 'AL', null, 'Tuscaloosa County'),
    (5, 100001, 'syn-v08', 'AL', null, 'Tuscaloosa City School District'),
    (6, 100001, 'syn-v10', 'AL', 'Northport', 'Northport'),
    (7, 100002, 'syn-v02', 'AL', 'Tuscaloosa', 'Tuscaloosa');

insert into topic_company (topic_company_id, topic_query_id, company_key, company_name) values
    (1, 'syn-topic', 'syn-co-a', 'Synthetic Company A'),
    (2, 'syn-topic', 'syn-co-b', 'Synthetic Company B');

insert into topic_company_mention (topic_company_id, mention_kind, title, event_date, jurisdiction_name, state_code) values
    (1, 'meeting',  'Synthetic meeting 1',  '2026-01-05', 'Tuscaloosa',         'AL'),
    (1, 'meeting',  'Synthetic meeting 2',  '2026-02-05', 'City of Tuscaloosa', 'AL'),
    (1, 'decision', 'Synthetic decision 1', '2026-03-05', 'Tuscaloosa County',  'AL'),
    (2, 'meeting',  'Synthetic meeting 3',  '2026-04-05', 'Tuscaloosa County',  'AL');

insert into jurisdictions (jurisdiction_id, name, state_code, jurisdiction_type, population) values
    ('syn-j-city',   'Tuscaloosa',                      'AL', 'city',            100000),
    ('syn-j-county', 'Tuscaloosa County',               'AL', 'county',          230000),
    ('syn-j-school', 'Tuscaloosa City School District', 'AL', 'school_district',  null),
    ('syn-j-ga',     'Tuscaloosa',                      'GA', 'town',               500);
