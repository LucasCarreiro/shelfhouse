with
delivered as (
    select
        files.store_code,
        files.business_date,
        files.is_current,
        rows.*
    from raw.till_rows as rows
    inner join staging.till_files as files on rows.file = files.file
    where rows.row_number > 1 and rows.record is distinct from 'T'
),

typed as (
    select
        load_unit,
        file,
        row_number,
        is_current,
        store_code,
        business_date,
        try_cast(till as integer) as till,
        try_cast(receipt as integer) as receipt,
        try_cast(line as integer) as line,
        coalesce(cashier = 'TRAIN', false) as is_training,
        sold_at as written_sold_at,
        try_strptime(sold_at, '%d/%m/%Y %H:%M') as day_first,
        try_strptime(sold_at, '%m/%d/%Y %H:%M') as month_first,
        trim(product) as written_product,
        lpad(nullif(trim(product), ''), 6, '0') as product_code,
        nullif(customer, '') as written_customer,
        staging.customer_code(customer) as customer_code,
        try_cast(quantity as integer) as written_quantity,
        staging.amount(unit_price) as written_price,
        staging.amount(discount) as discount,
        staging.amount(total) as total,
        concat_ws(';', sold_at, product, customer, quantity, unit_price, discount, total)
            as content
    from delivered
),

dated as (
    select
        *,
        case
            when day_first::date = business_date then day_first
            when month_first::date = business_date then month_first
        end as sold_at,
        case
            when day_first::date = business_date then null
            when month_first::date = business_date then 'month_first_date'
            else 'wrong_clock'
        end as date_flag
    from typed
),

priced as (
    select
        *,
        case
            when written_quantity is not null then written_quantity
            when written_price > 0 and (total + discount) % written_price = 0
                then ((total + discount) / written_price)::integer
        end as quantity,
        case
            when
                written_quantity * written_price - discount <> total
                and written_quantity * written_price - discount * 100 = total * 100
                then (written_price * 0.01)::decimal(12, 2)
            else written_price
        end as unit_price
    from dated
),

compared as (
    select
        *,
        row_number() over (copies order by row_number) as copy,
        count(distinct content) over (copies) as versions,
        quantity is null or unit_price is null or discount is null or total is null
            as has_unreadable_amounts
    from priced
    window copies as (partition by file, till, receipt, line)
),

judged as (
    select
        *,
        case
            when not is_current then 'superseded'
            when is_training then 'training'
            when till is null or receipt is null or line is null then 'rejected'
            when versions > 1 then 'rejected'
            when copy > 1 then 'repeated'
            when has_unreadable_amounts then 'rejected'
            when quantity * unit_price - discount is distinct from total then 'rejected'
            when product_code is null then 'rejected'
            else 'sale'
        end as outcome,
        case
            when till is null or receipt is null or line is null then 'unreadable_receipt'
            when versions > 1 then 'conflicting_copies'
            when has_unreadable_amounts then 'unreadable_amounts'
            when quantity * unit_price - discount is distinct from total then 'wrong_total'
            when product_code is null then 'missing_product'
        end as problem
    from compared
)

select
    file,
    row_number,
    concat_ws('-', store_code, business_date, till, lpad(receipt::varchar, 4, '0')) as document,
    line,
    store_code,
    business_date as sold_on,
    sold_at,
    product_code,
    customer_code,
    quantity,
    unit_price,
    discount,
    total,
    outcome,
    case when outcome = 'rejected' then problem end as rejected_for,
    list_filter(
        [
            date_flag,
            case when written_product <> product_code then 'lost_zeros' end,
            case when written_quantity is null and quantity is not null then 'missing_quantity' end,
            case when unit_price <> written_price then 'price_without_decimals' end,
            case when written_customer <> customer_code then 'customer_code_format' end
        ],
        lambda flag: flag is not null
    ) as flags,
    content as written,
    load_unit
from judged
