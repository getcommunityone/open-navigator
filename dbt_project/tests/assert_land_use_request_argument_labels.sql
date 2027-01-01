-- #6019: how well the request_argument patterns agree with labels written by hand (by the agent that built them) for the
-- Tuscaloosa requests with an objection on record. Each row is a decision and the arguments a reader found, by slug; an empty one has
-- an objection that the list doesn't name. Fails when fewer than 9 in 10 of the arguments given are right, or fewer than 9 in
-- 10 of the labels are found. It waits until 40 of the labelled requests are in the table (a place can be switched off).
with label (event_decision_id, arguments) as (
    values
        ('12ba62de09c73367575af31c32b199ab', 'neighborhood_fit'),
        ('18966824fe6b60f4fd96933765e0ffd5', 'neighborhood_fit traffic_parking'),
        ('0c107240633186978eae3e1cdbfa2abc', 'density drainage_sewer neighborhood_fit property_values safety traffic_parking'),
        ('27c6aa95518776a769eef3e06c9bf4a7', 'drainage_sewer neighborhood_fit noise traffic_parking'),
        ('5f0197849724cb84d06319dddaa5cd74', 'neighborhood_fit safety traffic_parking'),
        ('e11b85921d5eeb999ecbef31d5f8769b', 'no_hardship precedent'),
        ('fd023575acc22155ba12a2053ac95617', 'neighborhood_fit'),
        ('08846ec83701f5e1d66fb598f0693c2c', 'neighborhood_fit precedent rules_plan'),
        ('569f35c467465cbba294a33b1aa38b97', 'neighborhood_fit property_values rules_plan'),
        ('85eee4dc9d10caacc2b6f05d00bee3fd', 'no_hardship precedent rules_plan'),
        ('89043210aed52f17b3d6ca7c16386761', 'no_hardship rules_plan'),
        ('fe15a435cad49b5554fa108b469d7531', ''),
        ('7eb235aba864adee01864b98861c2cbb', 'precedent rules_plan'),
        ('78010b4ff2573e59c6e330388804169e', 'neighborhood_fit safety traffic_parking'),
        ('38ffc357e3be45f4f136d63b11ab84f7', 'neighborhood_fit property_values rules_plan traffic_parking'),
        ('d3eeef17d92cc94d684f20d6545f2a24', 'neighborhood_fit'),
        ('4a77ebae9cf96b50860008059c7ea1f5', 'no_hardship rules_plan'),
        ('38f3f54c03401d8ad46305d067652f41', 'no_hardship rules_plan'),
        ('8f3e901f46efbad6fef17623aa0ba589', 'no_hardship precedent'),
        ('70cea04b9734176543230ae1060ea708', 'neighborhood_fit noise traffic_parking'),
        ('c2ed9f79b4d2fbb6c661e6b9c497a291', 'density neighborhood_fit traffic_parking'),
        ('4be81f7dc02881604b64c9c5d6225b4b', 'neighborhood_fit'),
        ('28af8266bf1bad782ea030c8acd3260b', 'neighborhood_fit rules_plan'),
        ('37559d461ae81be35395de40c76c65b1', 'rules_plan'),
        ('4018e255f06bf55626a875613f7c3303', 'no_hardship precedent safety'),
        ('1618fee266bdf3e546e0972e3315a6e4', 'noise'),
        ('58d35c2325ea09c56439f664b008a134', 'noise'),
        ('f19a27ccb962651c8fd11cd17303fc6d', 'no_hardship precedent'),
        ('2f97d23a3d586bcb37d819fc23aaa670', 'neighborhood_fit'),
        ('de033bad17ac58e227f694a64581065d', 'density neighborhood_fit'),
        ('23e6b0b0240c4dade0fe45fe41243ee3', 'neighborhood_fit property_values safety traffic_parking'),
        ('e7e8e1c6f7fadfbd0c67d46b3ba935a5', 'neighborhood_fit safety traffic_parking'),
        ('dd9920a95349df41eb6674f2a66cb505', 'neighborhood_fit precedent property_values safety traffic_parking'),
        ('c8806a4e86d962b6f72ca670164ac638', 'safety'),
        ('cabf08ef009e89f5492e5a006279c4fd', 'neighborhood_fit precedent property_values safety traffic_parking'),
        ('ea590ffb774b1918946244cbb30c306d', 'no_hardship rules_plan'),
        ('fbcf4a8919383b342cb9f30912e864c6', 'traffic_parking'),
        ('854388b47afa2793bace5cb97b819a1f', 'neighborhood_fit traffic_parking'),
        ('4ab7146c39f6ced95dae5853fe7ddd32', 'density neighborhood_fit precedent traffic_parking'),
        ('5fa3242171d8a19fa532f3cd65f30766', 'density drainage_sewer neighborhood_fit traffic_parking'),
        ('f4567c756035139b7ad39a429ee94db0', 'density neighborhood_fit traffic_parking'),
        ('010d69e21acd5af07550095e9dc3167d', 'rules_plan'),
        ('191d353dc1a0a96d7861b4c64a829a28', 'density neighborhood_fit'),
        ('8f2dc7c8f68839d3835d8c7a6abc4cda', 'density neighborhood_fit traffic_parking'),
        ('93ce83dea5da675bd1bf0d283e265f75', 'drainage_sewer neighborhood_fit'),
        ('058abd45a997f02d34b7175e5a02f6fe', 'neighborhood_fit noise traffic_parking'),
        ('4ad252a19a5a43fc719b8c549d04aca9', 'traffic_parking'),
        ('94704639acab41eb1971e509ac76cbc0', 'density'),
        ('0a354e98f95dce57b983568d5cd87a1e', 'precedent'),
        ('f15b5a3c1dc1445426de6771bb1035f0', 'neighborhood_fit precedent traffic_parking'),
        ('22d50589972c84be1b184998bf31e0e2', 'traffic_parking'),
        ('629ee2ebf2c1079b8feb30fad73463bb', 'density neighborhood_fit traffic_parking'),
        ('62ee02d4c2446facaddaa672415b6518', 'density drainage_sewer neighborhood_fit noise traffic_parking'),
        ('aa40733d95afcdff9741d2f32e7dbcea', ''),
        ('bf36f16e93f46eb38aa3f8b5a37814cd', ''),
        ('c1eb3dfb2db54fe98af02d42fdf3bb3b', ''),
        ('29305347608d2af1503b06b9cb4cff94', 'density neighborhood_fit no_hardship precedent'),
        ('307def5cf226e4bb62a05f534e3551bc', 'drainage_sewer neighborhood_fit property_values safety'),
        ('3bc636650b79862963a33e63724acac7', ''),
        ('6493c6d30f8371f05493c81ee2038c72', 'neighborhood_fit precedent traffic_parking'),
        ('55123fc6d0894adcc5f0ddf08e13e631', 'neighborhood_fit precedent safety traffic_parking'),
        ('bbfd8b70cb20ffd0258662c5df6c9e60', 'density traffic_parking'),
        ('d7de52d5b771c3fff17cd3b07000bba6', 'no_hardship precedent')
),

present as (
    select l.event_decision_id, string_to_array(l.arguments, ' ') as arguments
    from label as l
    inner join {{ ref('land_use_request') }} as r on r.event_decision_id = l.event_decision_id
),

by_hand as (
    select event_decision_id, unnest(arguments) as argument_slug from present
),

by_rule as (
    select a.event_decision_id, a.argument_slug
    from {{ ref('land_use_request_argument') }} as a
    inner join present as p on p.event_decision_id = a.event_decision_id
),

agreement as (
    select
        (select count(*) from present)          as requests,
        count(*) filter (where h.argument_slug is not null and r.argument_slug is not null) as both_say,
        count(r.argument_slug)                  as rule_says,
        count(h.argument_slug)                  as hand_says
    from by_hand as h
    full join by_rule as r on r.event_decision_id = h.event_decision_id and r.argument_slug = h.argument_slug
)

select *
from agreement
where requests >= 40 and (both_say < 0.9 * rule_says or both_say < 0.9 * hand_says)
