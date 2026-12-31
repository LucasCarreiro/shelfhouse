with
unrecoverable as (
    select distinct
        document,
        line
    from key.defects
    where defect in ('conflicting_copies', 'unreadable_amounts')
),

expected as (
    select
        sales.channel,
        sales.document,
        sales.line,
        sales.sold_at,
        (
            sales.sold_at::date,
            sales.store_code,
            sales.rep_code,
            sales.customer_code,
            customers.valid_from,
            sales.product_code,
            products.valid_from,
            sales.quantity,
            sales.unit_price,
            sales.discount,
            sales.total
        ) as content,
        1 as copy
    from key.sales as sales
    anti join unrecoverable
        on sales.document = unrecoverable.document and sales.line = unrecoverable.line
    left join key.customers as customers
        on
            sales.customer_code = customers.customer_code
            and sales.sold_at >= customers.valid_from
            and sales.sold_at < customers.valid_to
    left join key.products as products
        on
            sales.product_code = products.product_code
            and sales.sold_at >= products.valid_from
            and sales.sold_at < products.valid_to
),

loaded as (
    select
        sales.channel,
        sales.document,
        sales.line,
        sales.sold_at,
        (
            sales.sold_on,
            sales.store_key,
            nullif(sales.rep_key, 'no-rep'),
            sales.customer_code,
            case when customers.customer_code is not null then customers.valid_from end,
            sales.product_code,
            case when products.product_code is not null then products.valid_from end,
            sales.quantity,
            sales.unit_price,
            sales.discount,
            sales.total
        ) as content,
        row_number() over (partition by sales.channel, sales.document, sales.line) as copy
    from warehouse.core.fct_sales as sales
    left join warehouse.core.dim_customer as customers
        on sales.customer_key = customers.customer_key
    left join warehouse.core.dim_product as products
        on sales.product_key = products.product_key
),

compared as (
    select
        coalesce(expected.channel, loaded.channel) as channel,
        expected.document is not null as is_expected,
        loaded.document is not null as is_loaded,
        expected.content is not distinct from loaded.content
        and coalesce(expected.sold_at = loaded.sold_at, true) as is_equal
    from expected
    full join loaded
        on
            expected.channel = loaded.channel
            and expected.document = loaded.document
            and expected.line = loaded.line
            and expected.copy = loaded.copy
)

select
    channel,
    count(*) filter (where is_expected) as expected,
    count(*) filter (where is_loaded) as loaded,
    count(*) filter (where not is_loaded) as missing,
    count(*) filter (where not is_expected) as extra,
    count(*) filter (where is_expected and is_loaded and not is_equal) as different
from compared
group by channel
order by channel desc
