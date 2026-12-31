select
    sales.document,
    sales.line,
    sales.store_key,
    sales.rep_key,
    sales.sold_on
from core.fct_sales as sales
left join core.dim_store as stores on sales.store_key = stores.store_key
left join core.dim_rep as reps on sales.rep_key = reps.rep_key
left join core.dim_date as dates on sales.sold_on = dates.day
where
    stores.store_key is null
    or reps.rep_key is null
    or dates.day is null
