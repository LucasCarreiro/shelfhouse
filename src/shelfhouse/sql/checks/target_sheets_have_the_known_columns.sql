with
headers as (
    select
        file,
        concat_ws(
            ';',
            rep,
            name,
            regexp_replace(first_month, '^\d{4}-(0[1-9]|1[0-2])$', 'month'),
            regexp_replace(second_month, '^\d{4}-(0[1-9]|1[0-2])$', 'month'),
            regexp_replace(third_month, '^\d{4}-(0[1-9]|1[0-2])$', 'month')
        ) as found,
        'rep;name;month;month;month' as expected
    from raw.targets
    where row_number = 1
)

select *
from headers
where found <> expected
