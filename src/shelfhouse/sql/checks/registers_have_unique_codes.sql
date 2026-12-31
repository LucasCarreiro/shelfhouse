with
codes as (
    select
        'stores' as register,
        exported_on,
        store_code as code
    from staging.stores
    union all
    select
        'products' as register,
        exported_on,
        product_code as code
    from staging.products
    union all
    select
        'reps' as register,
        exported_on,
        rep_code as code
    from staging.reps
    union all
    select
        'customers' as register,
        exported_on,
        customer_code as code
    from staging.customers
)

select
    register,
    code,
    exported_on,
    count(*) as copies
from codes
group by register, code, exported_on
having count(*) > 1 or code is null
