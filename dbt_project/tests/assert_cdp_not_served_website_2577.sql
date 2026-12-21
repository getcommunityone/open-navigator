{{ config(severity='error') }}

/*
#2577: census-designated and other statistical places (FUNCSTAT S) are not served a
website_url. Coverage counts only is_government rows; a CDP URL is dropped until an
own-site check lands it deliberately.

Output: one row when any FUNCSTAT S place still has a website_url.
*/

select
    'statistical_place_served_website:' || jurisdiction_id as check_name
from {{ ref('jurisdictions') }}
where funcstat = 'S'
  and nullif(trim(website_url), '') is not null
