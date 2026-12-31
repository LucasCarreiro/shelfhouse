with
versions as (
    select
        customer_code as code,
        valid_from,
        valid_to
    from core.dim_customer
    where customer_code is not null
    union all
    select
        product_code as code,
        valid_from,
        valid_to
    from core.dim_product
    where product_code is not null
),

in_order as (
    select
        *,
        lead(valid_from) over (partition by code order by valid_from) as next_valid_from
    from versions
)

select *
from in_order
where valid_from >= valid_to or valid_to > next_valid_from
