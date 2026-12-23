-- #5152: nobody from the officials data is on a council by a staff, court or other-board title.
select body_membership_id, jurisdiction_id, member_name, role_title
from {{ ref('body_membership') }}
where source in ('officials', 'council_roster')
  and role_title ~* '\m(library|librarian|fire|police|planning|zoning|cemetery|health|court|judge|justice|constable|attorney|accountant|engineer|inspector|human resources)\M'
  and role_title !~* '\m(council ?(member|man|woman|or|lor)|alder(man|woman|person)|select ?board|selectman|mayor)\M'
