with
delivered as (
    select
        parse_filename(filename, false, 'both_slash') as file,
        row_number() over () as position,
        json as event
    from read_ndjson_objects(
        getvariable('deliveries') || '/orders/*.jsonl',
        filename = true
    )
)

select
    file,
    row_number() over (partition by file order by position) as row_number,
    event
from delivered
