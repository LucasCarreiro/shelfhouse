select
    trim(code) as store_code,
    trim(town) as town,
    staging.label(region) as region,
    open_on_sundays::boolean as open_on_sundays
from raw.stores
