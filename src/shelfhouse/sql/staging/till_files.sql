with
contents as (
    select
        file,
        count(distinct row(till, receipt, line)) filter (
            where record = 'L' and cashier <> 'TRAIN'
        ) as lines_received,
        max(try_cast(quantity as integer)) filter (where record = 'T') as lines_announced,
        max(staging.amount(total)) filter (where record = 'T' and contains(total, ','))
            as total_announced
    from raw.till_rows
    group by file
),

named as (
    select
        file,
        load_unit,
        regexp_extract(
            file,
            '^(S\d+)_(\d{4}-\d{2}-\d{2})(?:_(\d+))?\.csv$',
            ['store', 'day', 'delivery']
        ) as parts
    from raw.files
    where feed = 'till_rows'
),

judged as (
    select
        named.load_unit,
        named.file,
        case
            when named.parts.store <> '' then named.parts.store
            else error('no store and day in the name of ' || named.file)
        end as store_code,
        named.parts.day::date as business_date,
        coalesce(try_cast(named.parts.delivery as integer), 1) as delivery,
        coalesce(contents.lines_received, 0) as lines_received,
        contents.lines_announced,
        contents.total_announced,
        coalesce(
            contents.lines_received = contents.lines_announced
            and contents.total_announced is not null,
            false
        ) as is_complete
    from named
    left join contents on named.file = contents.file
)

select
    *,
    row_number() over (
        partition by store_code, business_date
        order by is_complete desc, delivery desc
    ) = 1 as is_current
from judged
