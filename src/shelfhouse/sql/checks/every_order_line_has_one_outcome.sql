with
delivered as (
    select
        file,
        row_number,
        coalesce(json_array_length(event, '$.order.lines'), 0) as lines
    from raw.order_events
),

staged as (
    select
        file,
        row_number,
        count(outcome) as outcomes
    from staging.order_lines
    group by file, row_number
)

select
    delivered.file,
    delivered.row_number,
    delivered.lines,
    coalesce(staged.outcomes, 0) as outcomes
from delivered
left join staged
    on delivered.file = staged.file and delivered.row_number = staged.row_number
where delivered.lines <> coalesce(staged.outcomes, 0)
