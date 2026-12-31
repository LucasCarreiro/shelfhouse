select
    store_code as store_key,
    town,
    region,
    open_on_sundays
from staging.stores
qualify row_number() over (partition by store_code order by exported_on desc) = 1
