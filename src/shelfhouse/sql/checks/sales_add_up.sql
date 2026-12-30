select
    channel,
    document,
    line,
    quantity,
    unit_price,
    discount,
    total
from core.fct_sales
where (quantity * unit_price - discount = total) is not true
