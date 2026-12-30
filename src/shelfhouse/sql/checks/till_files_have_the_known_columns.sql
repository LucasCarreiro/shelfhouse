with
headers as (
    select rows.*
    from raw.till_rows as rows
    semi join staging.till_files as files on rows.file = files.file and files.is_current
    where rows.row_number = 1
)

select
    file,
    expected,
    found
from headers
unpivot include nulls (
    found for expected in (columns(* exclude (file, row_number)))
)
where found is distinct from expected
