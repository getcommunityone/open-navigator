{#-
    point_outside_jurisdiction(lat, lon, j_lat, j_lon, j_area_sq_miles): is a mapped point outside its government (#5528)?

    The warehouse holds no boundary polygons, so this is a distance: farther from the government's own centre point than
    twice the radius of a circle of its area. 69 miles to a degree, with longitude narrowed by latitude.
    False, never null, when any value is missing: nothing shows the point is outside.
-#}
{% macro point_outside_jurisdiction(lat, lon, j_lat, j_lon, j_area_sq_miles) -%}
coalesce(
    sqrt(
        power(({{ lat }} - {{ j_lat }})::double precision * 69.0, 2)
        + power(({{ lon }} - {{ j_lon }})::double precision * 69.0 * cos(radians({{ j_lat }}::double precision)), 2)
    ) > 2 * sqrt({{ j_area_sq_miles }}::double precision / pi()),
    false
)
{%- endmacro %}
