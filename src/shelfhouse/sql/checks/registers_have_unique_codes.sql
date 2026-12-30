with
codes as (
    select
        'stores' as register,
        store_code as code
    from staging.stores
    union all
    select
        'products' as register,
        product_code as code
    from staging.products
    union all
    select
        'reps' as register,
        rep_code as code
    from staging.reps
    union all
    select
        'customers' as register,
        customer_code as code
    from staging.customers
)

select
    register,
    code,
    count(*) as copies
from codes
group by register, code
having count(*) > 1 or code is null
