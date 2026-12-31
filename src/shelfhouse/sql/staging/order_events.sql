with
typed as (
    select
        load_unit,
        file,
        row_number,
        regexp_extract(file, '(\d{4}-\d{2}-\d{2})', 1)::date as delivered_on,
        event ->> '$.event_id' as event_id,
        (event ->> '$.sent_at')::timestamptz at time zone 'America/Sao_Paulo' as sent_at,
        event ->> '$.status' as status,
        event ->> '$.order.number' as order_number,
        (event ->> '$.order.placed_at')::timestamptz at time zone 'America/Sao_Paulo'
            as placed_at,
        (event ->> '$.order.invoiced_at')::timestamptz at time zone 'America/Sao_Paulo'
            as invoiced_at,
        event ->> '$.order.customer' as written_customer,
        event ->> '$.order.rep' as rep_code,
        event ->> '$.order.ships_from' as store_code,
        event -> '$.order.lines' as lines
    from raw.order_events
),

numbered as (
    select
        *,
        row_number() over (
            partition by load_unit, coalesce(event_id, file || ' ' || row_number)
            order by delivered_on, file, row_number
        ) as copy
    from typed
),

versioned as (
    select
        *,
        row_number() over (
            partition by load_unit, copy = 1
            order by sent_at desc, event_id desc, delivered_on desc, file desc, row_number desc
        ) as versions_ago
    from numbered
)

select
    * exclude (copy, versions_ago),
    case
        when copy > 1 then 'repeated'
        when order_number is null then 'rejected'
        when versions_ago > 1 then 'superseded'
        when status = 'cancelled' then 'cancelled'
        when status = 'placed' then 'open'
        when status = 'invoiced' then 'sale'
        else 'rejected'
    end as outcome,
    case
        when copy > 1 then 'repeated_event'
        when delivered_on > sent_at::date then 'late_event'
    end as event_flag
from versioned
