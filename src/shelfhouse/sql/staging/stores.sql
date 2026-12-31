select
    rows.load_unit,
    files.exported_on,
    trim(rows.code) as store_code,
    trim(rows.town) as town,
    staging.label(rows.region) as region,
    rows.open_on_sundays::boolean as open_on_sundays
from raw.stores as rows
inner join staging.register_files as files on rows.file = files.file and files.is_complete
where rows.row_number > 1 and rows.code is distinct from 'TOTAL'
