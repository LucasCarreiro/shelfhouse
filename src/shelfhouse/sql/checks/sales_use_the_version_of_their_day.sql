with
customers as (
    select
        sales.load_unit,
        sales.document,
        sales.line,
        sales.customer_key as key_in_use,
        versions.customer_key as key_of_the_day
    from core.fct_sales as sales
    left join core.dim_customer as versions
        on
            sales.customer_code = versions.customer_code
            and sales.sold_on >= versions.valid_from
            and sales.sold_on < versions.valid_to
    where
        sales.customer_key is null
        or versions.customer_key is distinct from
        case when sales.customer_key not in ('walk-in', 'unregistered') then sales.customer_key end
),

products as (
    select
        sales.load_unit,
        sales.document,
        sales.line,
        sales.product_key as key_in_use,
        versions.product_key as key_of_the_day
    from core.fct_sales as sales
    left join core.dim_product as versions
        on
            sales.product_code = versions.product_code
            and sales.sold_on >= versions.valid_from
            and sales.sold_on < versions.valid_to
    where
        sales.product_key is null
        or versions.product_key is distinct from nullif(sales.product_key, 'unregistered')
)

from customers
union all
from products
