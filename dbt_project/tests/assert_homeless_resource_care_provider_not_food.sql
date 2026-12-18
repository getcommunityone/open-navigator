-- #4281: a hospice, dialysis center, home health agency or nursing home is never listed as food unless something says it
-- hands out food: a directory page of its own, or a food word in its name. Plain words here on purpose, not the macro the
-- model uses, so a mistake in the macro still fails.
select resource_id, name, resource_type
from {{ ref('homeless_resource') }}
where source = 'feedam'
  and is_food_pantry
  and website_url is null
  and name ~* '\m(hospice|dialysis|davita|fresenius|home health|palliative|nursing (home|center))\M'
  and name !~* '(pantry|pantries|food|meal|kitchen|feeding)'
