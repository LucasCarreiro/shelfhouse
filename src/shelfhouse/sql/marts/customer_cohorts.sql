with
newcomers as (
    select distinct customer_code
    from core.dim_customer
    where
        customer_since >= (
            select min(months.first_day)
            from marts.months as months
        )
),

first_purchases as (
    select
        purchases.customer_code,
        min(purchases.month) as cohort
    from marts.customer_purchases as purchases
    semi join newcomers on purchases.customer_code = newcomers.customer_code
    where purchases.is_purchase
    group by purchases.customer_code
),

cohorts as (
    select
        cohort,
        count(*) as customers
    from first_purchases
    group by cohort
),

bought as (
    select
        first_purchases.cohort,
        purchases.month,
        count(distinct purchases.customer_code) filter (where purchases.is_purchase) as buyers,
        sum(purchases.total) as bought
    from marts.customer_purchases as purchases
    inner join first_purchases
        on purchases.customer_code = first_purchases.customer_code
    group by all
)

select
    cohorts.cohort,
    months.month,
    datediff('month', cohorts.cohort, months.month) as months_later,
    months.is_complete,
    cohorts.customers,
    coalesce(bought.buyers, 0) as buyers,
    coalesce(bought.bought, 0) as bought,
    coalesce(bought.buyers, 0) / cohorts.customers as retention
from cohorts
inner join marts.months as months on cohorts.cohort <= months.month
left join bought on cohorts.cohort = bought.cohort and months.month = bought.month
