select
    'till' as channel,
    file,
    row_number,
    document,
    line,
    rejected_for,
    written,
    load_unit
from staging.till_lines
where outcome = 'rejected'

union all by name

select
    'order' as channel,
    file,
    row_number,
    document,
    line,
    rejected_for,
    null as written,
    load_unit
from staging.order_lines
where outcome = 'rejected'

union all by name

select
    'target' as channel,
    file,
    row_number,
    rep_code || strftime(month, ' %Y-%m') as document,
    null as line,
    rejected_for,
    written,
    load_unit
from staging.target_cells
where outcome = 'rejected'
