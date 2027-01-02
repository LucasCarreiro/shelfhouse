with
till_lines as (
    select
        file,
        'delivered' as step,
        count(*) as lines,
        sum(staging.amount(total)) as amount
    from raw.till_rows
    where row_number > 1 and record is distinct from 'T'
    group by file

    union all

    select
        file,
        outcome as step,
        -count(*) as lines,
        -sum(total) as amount
    from staging.till_lines
    where outcome <> 'sale'
    group by file, outcome

    union all

    select
        file,
        'loaded' as step,
        count(*) as lines,
        sum(total) as amount
    from core.fct_sales
    where channel = 'till'
    group by file
),

delivered_order_lines as (
    select
        file,
        unnest(
            from_json(
                event -> '$.order.lines',
                '[{"quantity": "INTEGER", "unit_price": "VARCHAR", "discount": "VARCHAR"}]'
            )
        ) as item
    from raw.order_events
),

order_lines as (
    select
        file,
        'delivered' as step,
        count(*) as lines,
        sum(
            (
                item.quantity * staging.app_amount(item.unit_price)
                - staging.app_amount(item.discount)
            )::decimal(12, 2)
        ) as amount
    from delivered_order_lines
    group by file

    union all

    select
        file,
        outcome as step,
        -count(*) as lines,
        -sum(total) as amount
    from staging.order_lines
    where outcome <> 'sale'
    group by file, outcome

    union all

    select
        file,
        'loaded' as step,
        count(*) as lines,
        sum(total) as amount
    from core.fct_sales
    where channel = 'order'
    group by file
),

delivered_targets as (
    select
        file,
        written
    from raw.targets
    unpivot (written for month_column in (first_month, second_month, third_month))
    where row_number > 1 and upper(trim(rep)) <> 'TOTAL'
),

targets as (
    select
        file,
        'delivered' as step,
        count(*) as lines,
        sum(staging.amount(written)) as amount
    from delivered_targets
    group by file

    union all

    select
        file,
        'repaired' as step,
        0 as lines,
        sum(amount - staging.amount(written)) as amount
    from staging.target_cells
    where was_in_thousands
    group by file

    union all

    select
        file,
        outcome as step,
        -count(*) as lines,
        -sum(amount) as amount
    from staging.target_cells
    where outcome <> 'target'
    group by file, outcome

    union all

    select
        cells.file,
        'replaced' as step,
        -count(*) as lines,
        -sum(cells.amount) as amount
    from staging.target_cells as cells
    anti join core.fct_targets as targets
        on
            cells.file = targets.file
            and cells.rep_code = targets.rep_key
            and cells.month = targets.month
    where cells.outcome = 'target'
    group by cells.file

    union all

    select
        file,
        'loaded' as step,
        count(*) as lines,
        sum(target) as amount
    from core.fct_targets
    group by file
)

select
    flow,
    file,
    step,
    lines,
    coalesce(amount, 0) as amount
from (
    select
        'tills' as flow,
        *
    from till_lines
    union all
    select
        'orders' as flow,
        *
    from order_lines
    union all
    select
        'targets' as flow,
        *
    from targets
)
