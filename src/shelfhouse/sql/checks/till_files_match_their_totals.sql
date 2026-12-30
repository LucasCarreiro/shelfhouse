with
loaded as (
    select
        file,
        sum(total) filter (where outcome = 'sale') as total,
        count(*) filter (where outcome = 'rejected') as rejected
    from staging.till_lines
    group by file
)

select
    files.file,
    files.total_announced,
    coalesce(loaded.total, 0) as total_loaded
from staging.till_files as files
left join loaded on files.file = loaded.file
where
    files.is_current
    and files.is_complete
    and coalesce(loaded.rejected, 0) = 0
    and files.total_announced <> coalesce(loaded.total, 0)
