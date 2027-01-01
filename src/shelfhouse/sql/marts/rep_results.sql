with
sold as (
    select
        date_trunc('month', sold_on)::date as month,
        rep_key,
        sum(total) as sold
    from core.fct_sales
    where rep_key <> 'no-rep'
    group by all
),

results as (
    select
        coalesce(targets.month, sold.month) as month,
        coalesce(targets.rep_key, sold.rep_key) as rep_key,
        targets.target,
        coalesce(sold.sold, 0) as sold
    from core.fct_targets as targets
    full join sold on targets.month = sold.month and targets.rep_key = sold.rep_key
),

to_date as (
    select
        results.*,
        months.is_complete,
        (results.target * months.working_days_loaded / months.working_days)::decimal(14, 2)
            as target_to_date
    from results
    inner join marts.months as months on results.month = months.month
)

select
    to_date.month,
    to_date.is_complete,
    to_date.rep_key,
    reps.rep_name,
    to_date.target,
    to_date.target_to_date,
    to_date.sold,
    to_date.sold / nullif(to_date.target, 0) as achieved,
    to_date.sold / nullif(to_date.target_to_date, 0) as achieved_to_date
from to_date
inner join core.dim_rep as reps on to_date.rep_key = reps.rep_key
