select
    channel,
    document,
    line,
    count(*) as copies
from core.fct_sales
group by channel, document, line
having count(*) > 1
