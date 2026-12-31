with
unpacked as (
    select
        * exclude (lines),
        unnest(
            from_json(
                lines,
                '[{
                    "line": "INTEGER",
                    "product": "VARCHAR",
                    "quantity": "INTEGER",
                    "unit_price": "VARCHAR",
                    "discount": "VARCHAR"
                }]'
            )
        ) as item
    from staging.order_events
),

typed as (
    select
        load_unit,
        file,
        row_number,
        order_number as document,
        item.line,
        store_code,
        rep_code,
        invoiced_at as sold_at,
        lpad(nullif(trim(item.product), ''), 6, '0') as product_code,
        written_customer,
        staging.customer_code(written_customer) as customer_code,
        item.quantity,
        staging.app_amount(item.unit_price) as unit_price,
        staging.app_amount(item.discount) as discount,
        contains(item.unit_price, ',') or contains(item.discount, ',') as has_decimal_comma,
        outcome as event_outcome
    from unpacked
),

judged as (
    select
        *,
        (quantity * unit_price - discount)::decimal(12, 2) as total,
        case
            when document is null then 'missing_number'
            when event_outcome = 'rejected' then 'unknown_status'
            when quantity is null or unit_price is null or discount is null
                then 'unreadable_amounts'
            when product_code is null then 'missing_product'
            when sold_at is null then 'missing_date'
        end as problem
    from typed
)

select
    file,
    row_number,
    document,
    line,
    store_code,
    rep_code,
    sold_at::date as sold_on,
    sold_at,
    product_code,
    customer_code,
    quantity,
    unit_price,
    discount,
    total,
    case
        when event_outcome = 'sale' and problem is not null then 'rejected'
        else event_outcome
    end as outcome,
    case when event_outcome in ('sale', 'rejected') then problem end as rejected_for,
    list_filter(
        [
            case when has_decimal_comma then 'decimal_comma' end,
            case when written_customer <> customer_code then 'customer_code_format' end
        ],
        lambda flag: flag is not null
    ) as flags,
    load_unit
from judged
