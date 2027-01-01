with
sold_by_month as (
    select
        date_trunc('month', sold_on)::date as month,
        product_code,
        sum(total) as sold
    from core.fct_sales
    group by all
),

offered_or_sold as (
    select
        months.month,
        sales.product_code,
        sales.sold
    from marts.months as months
    inner join sold_by_month as sales
        on sales.month between months.year_from and months.month
    union all
    select
        months.month,
        products.product_code,
        0 as sold
    from marts.months as months
    inner join core.dim_product as products
        on months.last_day >= products.valid_from and months.last_day < products.valid_to
    where products.product_code is not null
),

yearly as (
    select
        month,
        product_code,
        sum(sold) as sold
    from offered_or_sold
    group by all
),

ranked as (
    select
        *,
        row_number() over by_amount as position,
        sum(greatest(sold, 0)) over by_amount as sold_so_far,
        sum(greatest(sold, 0)) over (partition by month) as sold_by_all
    from yearly
    window by_amount as (partition by month order by sold desc, product_code asc)
),

names as (
    select distinct
        product_code,
        product_name,
        category
    from core.dim_product
    where product_code is not null
)

select
    ranked.month,
    months.has_full_year,
    ranked.position,
    ranked.product_code,
    coalesce(names.product_name, 'Product not in the register') as product_name,
    coalesce(names.category, 'Unknown') as category,
    ranked.sold,
    ranked.sold_so_far / nullif(ranked.sold_by_all, 0) as share_so_far,
    case
        when (ranked.sold_so_far - ranked.sold) * 100 < ranked.sold_by_all * 80 then 'A'
        when (ranked.sold_so_far - ranked.sold) * 100 < ranked.sold_by_all * 95 then 'B'
        else 'C'
    end as class
from ranked
inner join marts.months as months on ranked.month = months.month
left join names on ranked.product_code = names.product_code
