select
    staging.customer_code(code) as customer_code,
    trim(name) as customer_name,
    staging.label(kind) as kind,
    trim(rep) as rep_code,
    since::date as customer_since
from raw.customers
