select
    rows.load_unit,
    files.exported_on,
    trim(rows.code) as rep_code,
    trim(rows.name) as rep_name,
    trim(rows.store) as store_code
from raw.reps as rows
inner join staging.register_files as files on rows.file = files.file and files.is_complete
where rows.row_number > 1 and rows.code is distinct from 'TOTAL'
