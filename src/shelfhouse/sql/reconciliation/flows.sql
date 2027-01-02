select
    flow,
    step,
    count(*) as files,
    sum(lines) as lines,
    sum(amount) as amount
from audit.movements
group by flow, step
order by
    flow = 'tills' desc,
    flow = 'orders' desc,
    step = 'loaded',
    step = 'delivered' desc,
    sum(lines),
    step
