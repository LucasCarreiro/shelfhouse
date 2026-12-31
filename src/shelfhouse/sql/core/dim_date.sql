with
years as (
    select
        date_trunc('year', min(sold_on))::date as first_day,
        (date_trunc('year', max(sold_on)) + interval 1 year - interval 1 day)::date as last_day
    from core.fct_sales
),

days as (
    select unnest(generate_series(first_day, last_day, interval 1 day))::date as day
    from years
),

described as (
    select
        day,
        year(day) as year,
        quarter(day) as quarter,
        date_trunc('month', day)::date as month,
        monthname(day) as month_name,
        isodow(day) as weekday,
        dayname(day) as weekday_name,
        isodow(day) >= 6 as is_weekend,
        strftime(day, '%m-%d') in ('01-01', '12-25') as is_holiday
    from days
)

select
    *,
    not is_weekend and not is_holiday as is_working_day
from described
