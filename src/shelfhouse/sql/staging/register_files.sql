with
delivered as (
    select
        file,
        row_number,
        code,
        town as second_column
    from raw.stores
    union all
    select
        file,
        row_number,
        code,
        name as second_column
    from raw.products
    union all
    select
        file,
        row_number,
        code,
        name as second_column
    from raw.reps
    union all
    select
        file,
        row_number,
        code,
        name as second_column
    from raw.customers
),

counted as (
    select
        file,
        count(*) filter (where row_number > 1 and code is distinct from 'TOTAL') as rows_received,
        max(try_cast(second_column as integer)) filter (where code = 'TOTAL') as rows_announced
    from delivered
    group by file
)

select
    files.load_unit,
    files.file,
    files.feed as register,
    regexp_extract(files.file, '(\d{4}-\d{2}-\d{2})', 1)::date as exported_on,
    coalesce(counted.rows_received, 0) as rows_received,
    counted.rows_announced,
    coalesce(counted.rows_received = counted.rows_announced, false) as is_complete
from raw.files as files
left join counted on files.file = counted.file
where files.feed in ('stores', 'products', 'reps', 'customers')
