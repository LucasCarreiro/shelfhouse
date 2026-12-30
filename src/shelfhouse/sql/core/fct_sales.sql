with
sold as (
    select
        'till' as channel,
        file,
        document,
        line,
        sold_on,
        sold_at,
        store_code,
        null as rep_code,
        customer_code,
        product_code,
        quantity,
        unit_price,
        discount,
        total,
        flags
    from staging.till_lines
    where outcome = 'sale'

    union all by name

    select
        'order' as channel,
        file,
        document,
        line,
        sold_on,
        sold_at,
        store_code,
        rep_code,
        customer_code,
        product_code,
        quantity,
        unit_price,
        discount,
        total,
        flags
    from staging.order_lines
    where outcome = 'sale'
),

compared_with_registers as (
    select
        sold.*,
        products.product_code is null as lacks_product,
        customers.customer_code is null
        and (sold.customer_code is not null or sold.channel = 'order') as lacks_customer
    from sold
    left join staging.products as products on sold.product_code = products.product_code
    left join staging.customers as customers on sold.customer_code = customers.customer_code
)

select
    channel,
    document,
    line,
    sold_on,
    sold_at,
    store_code,
    rep_code,
    customer_code,
    product_code,
    quantity,
    unit_price,
    discount,
    total,
    flags || list_filter(
        [
            case when lacks_product then 'unknown_product' end,
            case when lacks_customer then 'unknown_customer' end
        ],
        lambda flag: flag is not null
    ) as flags,
    file
from compared_with_registers
