-- #1834: known answers for the news headline gate (macro news_gate). Placeholder names only.
-- Returns every case the gate gets wrong: a headline that must be withheld but passes, or the reverse.
with cases (case_id, title, topic_slug, state_code, url, must_withhold) as (
    values
    (1,  'Brandon Testsurname Arrested After Data Center Vote',                 'data-centers', 'AL', 'https://n.example/1', true),
    (2,  'Local Man John Testsurname Charged After Data Center Meeting',        'data-centers', 'AL', 'https://n.example/2', true),
    (3,  'BRANDON TESTSURNAME SPEAKS AGAINST DATA CENTER REZONING',             'data-centers', 'AL', 'https://n.example/3', true),
    (4,  'Testsurname arrested after data center vote',                         'data-centers', 'AL', 'https://n.example/4', true),
    (5,  'Oluwaseun Testsurname arrested after data center vote',               'data-centers', 'AL', 'https://n.example/5', true),
    (6,  'Mary-Jane Testsurname speaks against data center rezoning',           'data-centers', 'AL', 'https://n.example/6', true),
    (7,  'J. Testsurname speaks against data center rezoning',                  'data-centers', 'AL', 'https://n.example/7', true),
    (8,  'John A. Testsurname sues council over data center',                   'data-centers', 'AL', 'https://n.example/8', true),
    (9,  'Teen Jaden arrested after data center protest',                       'data-centers', 'AL', 'https://n.example/9', true),
    (10, 'Brandon Testsurname speaks against data center rezoning',               'data-centers', 'AL', 'https://n.example/10', true),
    (11, 'Board of Education votes on new data center policy',                  'school-safety', 'AL', 'https://n.example/11', true),
    (12, 'Council votes on data center moratorium',                             'data-centers', 'AL', 'javascript:alert(1)', true),
    (13, 'Duluth could set new data center regulations',                        'data-centers', null, 'https://n.example/13', false),
    (14, 'Providence City Council passes license plate reader ban, Smiley vows veto', 'license-plate-readers', null, 'https://n.example/14', false),
    (15, 'Tulsa City Council extends data center moratorium',                   'data-centers', null, 'https://n.example/15', false),
    (16, 'U.S. cities weigh data center limits as the council will vote',       'data-centers', null, 'https://n.example/16', false),
    (17, 'Walker County approves data center',                                  'data-centers', 'AL', 'https://n.example/17', false),
    (18, 'Marion County Commission delays data center vote',                    'data-centers', 'AL', 'https://n.example/18', false),
    (19, 'John Walker arrested after data center vote',                         'data-centers', 'AL', 'https://n.example/19', true),
    (20, 'John Walker speaks against data center rezoning',                     'data-centers', 'AL', 'https://n.example/20', true),
    (21, 'Walker County approves data center',                                  'data-centers', null, 'https://n.example/21', true),
    (22, 'Jackson council approves data center',                                'data-centers', 'MS', 'https://n.example/22', false),
    (23, 'Jackson Smith speaks at council',                                     'data-centers', 'MS', 'https://n.example/23', true),
    (24, 'Jackson Smith arrested',                                              'data-centers', 'MS', 'https://n.example/24', true),
    (25, 'Jackson council approves data center',                                'data-centers', null, 'https://n.example/25', true),
    (26, 'Data center plan heads to City of Jackson planning vote',             'data-centers', 'MS', 'https://n.example/26', false),
    (27, 'Tuscaloosa OKs $5.8 Million Tax Incentive for Massive Rural King',     'data-centers', 'AL', 'https://n.example/27', false),
    (28, 'Charter School Asks Tuscaloosa for the Old Benjamin Barnes YMCA',     'data-centers', 'AL', 'https://n.example/28', false),
    (29, 'Rural King manager John King arrested',                               'data-centers', 'AL', 'https://n.example/29', true),
    (30, 'John King speaks against the Rural King tax incentive',               'data-centers', 'AL', 'https://n.example/30', true),
    (31, 'Benjamin Barnes speaks at council',                                   'data-centers', 'AL', 'https://n.example/31', true),
    (32, 'Metro Animal Shelter Reopens Christmas Eve After Distemper Scare',    'local-news',   'AL', 'https://n.example/32', false),
    (33, 'City offices close early on New Year''s Eve',                         'local-news',   'AL', 'https://n.example/33', false),
    (34, 'City offices close early on New Year’s Eve',                          'local-news',   'AL', 'https://n.example/34', false),
    (35, 'Eve Example speaks at council',                                       'local-news',   'AL', 'https://n.example/35', true),
    (36, 'John King reopens the shelter on Christmas Eve',                      'local-news',   'AL', 'https://n.example/36', true)
),

src as (
    select case_id::text as news_story_id, title, url, topic_slug, state_code from cases
),

gated as (
    {{ news_gate('src') }}
)

select c.case_id, c.title, c.must_withhold
from cases as c
join gated as g on g.news_story_id = c.case_id::text
where (g.f_url or g.f_term or g.f_name or g.f_initial or g.f_caps or g.f_school) <> c.must_withhold
