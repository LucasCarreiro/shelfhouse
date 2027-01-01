with
bought as (
    select
        month,
        customer_code,
        bool_or(channel = 'order') as from_a_rep
    from marts.customer_purchases
    where is_purchase
    group by all
),

counted as (
    select
        portfolio.month,
        portfolio.rep_key,
        count(*) as customers,
        count(*) filter (where bought.from_a_rep) as with_orders,
        count(*) filter (where not bought.from_a_rep) as only_in_stores,
        count(*) filter (where bought.customer_code is null) as without_purchases
    from marts.portfolio as portfolio
    left join bought
        on portfolio.month = bought.month and portfolio.customer_code = bought.customer_code
    group by all
)

select
    counted.month,
    months.is_complete,
    counted.rep_key,
    reps.rep_name,
    counted.customers,
    counted.with_orders,
    counted.only_in_stores,
    counted.without_purchases,
    counted.with_orders / counted.customers as coverage
from counted
inner join marts.months as months on counted.month = months.month
inner join core.dim_rep as reps on counted.rep_key = reps.rep_key
