with
sold as (
    select
        'till' as channel,
        load_unit,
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
        load_unit,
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

looked_up as (
    select
        sold.*,
        case when sold.channel = 'till' then 'no-rep' else sold.rep_code end as rep_key,
        case
            when customers.customer_key is not null then customers.customer_key
            when sold.channel = 'till' and sold.customer_code is null then 'walk-in'
            else 'unregistered'
        end as customer_key,
        coalesce(products.product_key, 'unregistered') as product_key
    from sold
    left join core.dim_customer as customers
        on
            sold.customer_code = customers.customer_code
            and sold.sold_on >= customers.valid_from
            and sold.sold_on < customers.valid_to
    left join core.dim_product as products
        on
            sold.product_code = products.product_code
            and sold.sold_on >= products.valid_from
            and sold.sold_on < products.valid_to
)

select
    channel,
    document,
    line,
    sold_on,
    sold_at,
    store_code as store_key,
    rep_key,
    customer_key,
    product_key,
    customer_code,
    product_code,
    quantity,
    unit_price,
    discount,
    total,
    flags || list_filter(
        [
            case when product_key = 'unregistered' then 'unknown_product' end,
            case when customer_key = 'unregistered' then 'unknown_customer' end
        ],
        lambda flag: flag is not null
    ) as flags,
    file,
    load_unit
from looked_up
