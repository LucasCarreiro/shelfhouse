with
delivered as (
    select
        parse_filename(filename, false, 'both_slash') as file,
        row_number() over () as position,
        json as event
    from read_ndjson_objects(
        getvariable('arriving_paths'),
        filename = true
    )
)

select
    file,
    row_number() over (partition by file order by position) as row_number,
    event,
    coalesce(event ->> '$.order.number', file) as load_unit
from delivered
