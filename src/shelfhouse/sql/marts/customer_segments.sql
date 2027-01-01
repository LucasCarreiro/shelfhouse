with
bought as (
    select
        months.month,
        purchases.customer_code,
        max(purchases.sold_on) filter (where purchases.is_purchase) as last_purchase_on,
        count(*) filter (where purchases.is_purchase) as purchases,
        sum(purchases.total) as bought
    from marts.months as months
    inner join marts.customer_purchases as purchases
        on purchases.month between months.year_from and months.month
    group by all
    having bool_or(purchases.is_purchase)
),

ranked as (
    select
        bought.*,
        count(*) over by_month as customers,
        rank() over (by_month order by bought.last_purchase_on) as rank_by_date,
        rank() over (by_month order by bought.purchases) as rank_by_purchases,
        rank() over (by_month order by bought.bought) as rank_by_amount
    from marts.portfolio as portfolio
    inner join bought
        on portfolio.month = bought.month and portfolio.customer_code = bought.customer_code
    window by_month as (partition by portfolio.month)
),

scored as (
    select
        *,
        1 + 5 * (rank_by_date - 1) // customers as recency,
        1 + 5 * (rank_by_purchases - 1) // customers as frequency,
        1 + 5 * (rank_by_amount - 1) // customers as amount
    from ranked
),

described as (
    select
        portfolio.*,
        months.has_full_year,
        scored.last_purchase_on,
        months.last_day - scored.last_purchase_on as days_without_buying,
        coalesce(scored.purchases, 0) as purchases,
        coalesce(scored.bought, 0) as bought,
        scored.recency,
        scored.frequency,
        scored.amount
    from marts.portfolio as portfolio
    inner join marts.months as months on portfolio.month = months.month
    left join scored
        on portfolio.month = scored.month and portfolio.customer_code = scored.customer_code
)

select
    *,
    case
        when customer_since >= month - interval 2 months then 'new'
        when purchases = 0 then 'quiet'
        when days_without_buying > 45 and frequency + amount >= 7 then 'at risk'
        when days_without_buying > 45 then 'quiet'
        when frequency + amount >= 8 then 'best'
        else 'steady'
    end as segment
from described
