with
latest as (
    select
        customer_code,
        customer_name,
        customer_since
    from staging.customers
    qualify row_number() over (partition by customer_code order by exported_on desc) = 1
),

registered as (
    select
        versions.code || '@' || versions.valid_from as customer_key,
        versions.code as customer_code,
        latest.customer_name,
        records.kind,
        records.rep_code as rep_key,
        records.status,
        latest.customer_since,
        versions.valid_from,
        versions.valid_to
    from staging.record_versions as versions
    inner join staging.customers as records
        on versions.code = records.customer_code and versions.first_seen_on = records.exported_on
    inner join latest on versions.code = latest.customer_code
    where versions.register = 'customers'
),

special as (
    select
        customer_key,
        customer_name,
        'Unknown' as kind,
        'no-rep' as rep_key,
        'unknown' as status,
        date '0001-01-01' as valid_from,
        date '9999-12-31' as valid_to
    from (
        values
            ('walk-in', 'Walk-in customer'),
            ('unregistered', 'Customer not in the register')
    ) as members (customer_key, customer_name)
)

select
    *,
    valid_to = date '9999-12-31' as is_current
from (
    from registered
    union all by name
    from special
)
