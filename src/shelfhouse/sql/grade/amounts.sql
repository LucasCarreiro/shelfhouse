with
delivered_lines as (
    select warehouse.staging.amount(total) as total
    from warehouse.raw.till_rows
    where record = 'L'
    union all
    select total
    from warehouse.staging.order_lines
    where sold_on is not null
),

amounts as (
    select
        (select sum(total) from key.sales) as sold,
        (select sum(total) from delivered_lines) as delivered,
        (select sum(total) from warehouse.core.fct_sales) as loaded
)

select
    sold,
    delivered,
    delivered - sold as delivered_difference,
    loaded,
    loaded - sold as loaded_difference
from amounts
