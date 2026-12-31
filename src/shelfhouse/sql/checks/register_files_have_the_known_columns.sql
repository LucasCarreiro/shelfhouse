with
headers as (
    select
        file,
        concat_ws(',', code, town, region, open_on_sundays) as found,
        'code,town,region,open_on_sundays' as expected
    from raw.stores
    where row_number = 1
    union all
    select
        file,
        concat_ws(',', code, name, category, list_price, changed_on) as found,
        'code,name,category,list_price,changed_on' as expected
    from raw.products
    where row_number = 1
    union all
    select
        file,
        concat_ws(',', code, name, store) as found,
        'code,name,store' as expected
    from raw.reps
    where row_number = 1
    union all
    select
        file,
        concat_ws(',', code, name, kind, rep, status, since, changed_on) as found,
        'code,name,kind,rep,status,since,changed_on' as expected
    from raw.customers
    where row_number = 1
)

select
    headers.file,
    headers.expected,
    headers.found
from headers
semi join staging.register_files as files on headers.file = files.file and files.is_complete
where headers.found <> headers.expected
