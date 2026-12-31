select
    rows.load_unit,
    files.exported_on,
    lpad(trim(rows.code), 6, '0') as product_code,
    trim(rows.name) as product_name,
    staging.label(rows.category) as category,
    rows.list_price::decimal(12, 2) as list_price,
    rows.changed_on::date as changed_on
from raw.products as rows
inner join staging.register_files as files on rows.file = files.file and files.is_complete
where rows.row_number > 1 and rows.code is distinct from 'TOTAL'
