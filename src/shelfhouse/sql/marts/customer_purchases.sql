select
    channel,
    document,
    sold_on,
    date_trunc('month', sold_on)::date as month,
    customer_code,
    sum(total) as total,
    sum(total) > 0 as is_purchase
from core.fct_sales
where customer_key not in ('walk-in', 'unregistered')
group by channel, document, sold_on, customer_code
