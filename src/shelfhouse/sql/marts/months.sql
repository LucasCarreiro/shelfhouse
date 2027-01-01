with
loaded as (
    select
        month,
        min(day) filter (where is_loaded) as first_day,
        max(day) filter (where is_loaded) as last_day,
        bool_and(is_loaded) as is_complete,
        count(*) filter (where is_working_day) as working_days,
        count(*) filter (where is_working_day and is_loaded) as working_days_loaded,
        (month - interval 11 months)::date as year_from
    from core.dim_date
    group by month
    having bool_or(is_loaded)
)

select
    *,
    year_from >= min(first_day) over () as has_full_year
from loaded
