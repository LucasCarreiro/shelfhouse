with
latest as (
    select
        product_code,
        product_name,
        category
    from staging.products
    qualify row_number() over (partition by product_code order by exported_on desc) = 1
),

registered as (
    select
        versions.code || '@' || versions.valid_from as product_key,
        versions.code as product_code,
        latest.product_name,
        latest.category,
        records.list_price,
        versions.valid_from,
        versions.valid_to
    from staging.record_versions as versions
    inner join staging.products as records
        on versions.code = records.product_code and versions.first_seen_on = records.exported_on
    inner join latest on versions.code = latest.product_code
    where versions.register = 'products'
),

special as (
    select
        'unregistered' as product_key,
        'Product not in the register' as product_name,
        'Unknown' as category,
        date '0001-01-01' as valid_from,
        date '9999-12-31' as valid_to
)

select
    *,
    valid_to = date '9999-12-31' as is_current
from (
    from registered
    union all by name
    from special
)
