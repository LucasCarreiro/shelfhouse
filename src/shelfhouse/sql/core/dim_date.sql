with
loaded as (
    select
        min(day) as first_day,
        max(day) as last_day
    from (
        select exported_on as day
        from staging.register_files
        union all
        select sold_on as day
        from core.fct_sales
    )
),

years as (
    select
        date_trunc('year', min(day))::date as first_day,
        (date_trunc('year', max(day)) + interval 1 year - interval 1 day)::date as last_day
    from (
        select unnest([first_day, last_day]) as day
        from loaded
        union all
        select month as day
        from core.fct_targets
    )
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
    described.*,
    not described.is_weekend and not described.is_holiday as is_working_day,
    described.day between loaded.first_day and loaded.last_day as is_loaded
from described
cross join loaded
