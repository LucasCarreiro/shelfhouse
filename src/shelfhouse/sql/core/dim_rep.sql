with
latest as (
    select
        rep_code as rep_key,
        rep_name,
        store_code as store_key
    from staging.reps
    qualify row_number() over (partition by rep_code order by exported_on desc) = 1
),

special as (
    select
        'no-rep' as rep_key,
        'Sold in the store' as rep_name
)

from latest
union all by name
from special
