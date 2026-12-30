select
    'till' as channel,
    file,
    row_number,
    document,
    line,
    rejected_for,
    written
from staging.till_lines
where outcome = 'rejected'

union all by name

select
    'order' as channel,
    file,
    row_number,
    document,
    line,
    coalesce(rejected_for, 'unknown_status') as rejected_for,
    null as written
from staging.order_lines
where outcome = 'rejected'
