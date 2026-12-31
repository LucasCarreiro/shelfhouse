select
    rows.load_unit,
    files.exported_on,
    staging.customer_code(rows.code) as customer_code,
    trim(rows.name) as customer_name,
    staging.label(rows.kind) as kind,
    trim(rows.rep) as rep_code,
    lower(trim(rows.status)) as status,
    rows.since::date as customer_since,
    rows.changed_on::date as changed_on
from raw.customers as rows
inner join staging.register_files as files on rows.file = files.file and files.is_complete
where rows.row_number > 1 and rows.code is distinct from 'TOTAL'
