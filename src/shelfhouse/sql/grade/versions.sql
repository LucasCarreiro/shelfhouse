with
expected as (
    select
        'customer' as dimension,
        customer_code as code,
        valid_from,
        (valid_to, kind, rep_code, status)::varchar as content
    from key.customers
    union all
    select
        'product' as dimension,
        product_code as code,
        valid_from,
        (valid_to, category, list_price)::varchar as content
    from key.products
),

loaded as (
    select
        'customer' as dimension,
        customer_code as code,
        valid_from,
        (valid_to, kind, rep_key, status)::varchar as content
    from warehouse.core.dim_customer
    where customer_code is not null
    union all
    select
        'product' as dimension,
        product_code as code,
        valid_from,
        (valid_to, category, list_price)::varchar as content
    from warehouse.core.dim_product
    where product_code is not null
)

select
    coalesce(expected.dimension, loaded.dimension) as dimension,
    count(expected.code) as expected,
    count(loaded.code) as loaded,
    count(*) filter (where loaded.code is null) as missing,
    count(*) filter (where expected.code is null) as extra,
    count(*) filter (where expected.content <> loaded.content) as different
from expected
full join loaded
    on
        expected.dimension = loaded.dimension
        and expected.code = loaded.code
        and expected.valid_from = loaded.valid_from
group by all
order by dimension
