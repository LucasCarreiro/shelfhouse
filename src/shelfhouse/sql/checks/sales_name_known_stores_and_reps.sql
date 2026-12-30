select
    sales.channel,
    sales.document,
    sales.line,
    sales.store_code,
    sales.rep_code
from core.fct_sales as sales
left join staging.stores as stores on sales.store_code = stores.store_code
left join staging.reps as reps on sales.rep_code = reps.rep_code
where
    stores.store_code is null
    or (sales.channel = 'order' and reps.rep_code is null)
