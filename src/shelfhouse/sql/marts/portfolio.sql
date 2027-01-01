select
    months.month,
    customers.customer_code,
    customers.customer_name,
    customers.kind,
    customers.customer_since,
    customers.rep_key
from marts.months as months
inner join core.dim_customer as customers
    on months.last_day >= customers.valid_from and months.last_day < customers.valid_to
where customers.status = 'active'
