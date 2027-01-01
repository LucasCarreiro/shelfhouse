with
sales_by_month as (
    select
        date_trunc('month', sold_on)::date as month,
        sum(total) as total,
        coalesce(sum(total) filter (where rep_key <> 'no-rep'), 0) as total_of_reps,
        coalesce(
            sum(total) filter (where customer_key not in ('walk-in', 'unregistered')), 0
        ) as total_of_customers
    from core.fct_sales
    group by all
),

sales_by_year as (
    select
        months.month,
        sum(sales.total) as total
    from marts.months as months
    inner join sales_by_month as sales on sales.month between months.year_from and months.month
    group by all
),

compared as (
    select
        'rep_results' as mart,
        coalesce(sales.month, marts.month) as month,
        sales.total_of_reps as in_the_sales,
        sum(marts.sold) as in_the_mart
    from sales_by_month as sales
    full join marts.rep_results as marts on sales.month = marts.month
    group by all
    union all
    select
        'customer_purchases' as mart,
        coalesce(sales.month, marts.month) as month,
        sales.total_of_customers as in_the_sales,
        sum(marts.total) as in_the_mart
    from sales_by_month as sales
    full join marts.customer_purchases as marts on sales.month = marts.month
    group by all
    union all
    select
        'product_classes' as mart,
        coalesce(sales.month, marts.month) as month,
        sales.total as in_the_sales,
        sum(marts.sold) as in_the_mart
    from sales_by_year as sales
    full join marts.product_classes as marts on sales.month = marts.month
    group by all
)

select *
from compared
where coalesce(in_the_sales, 0) <> coalesce(in_the_mart, 0)
