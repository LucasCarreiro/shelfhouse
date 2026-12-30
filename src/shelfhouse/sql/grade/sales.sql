with
unrecoverable as (
    select distinct
        document,
        line
    from key.defects
    where defect in ('conflicting_copies', 'unreadable_amounts')
),

expected as (
    select
        sales.*,
        1 as copy
    from key.sales as sales
    anti join unrecoverable
        on sales.document = unrecoverable.document and sales.line = unrecoverable.line
),

loaded as (
    select
        *,
        row_number() over (partition by channel, document, line) as copy
    from warehouse.core.fct_sales
),

compared as (
    select
        coalesce(expected.channel, loaded.channel) as channel,
        expected.document is not null as is_expected,
        loaded.document is not null as is_loaded,
        (
            expected.sold_at::date,
            expected.store_code,
            expected.rep_code,
            expected.customer_code,
            expected.product_code,
            expected.quantity,
            expected.unit_price,
            expected.discount,
            expected.total
        ) is not distinct from (
            loaded.sold_on,
            loaded.store_code,
            loaded.rep_code,
            loaded.customer_code,
            loaded.product_code,
            loaded.quantity,
            loaded.unit_price,
            loaded.discount,
            loaded.total
        )
        and coalesce(expected.sold_at = loaded.sold_at, true) as is_equal
    from expected
    full join loaded
        on
            expected.channel = loaded.channel
            and expected.document = loaded.document
            and expected.line = loaded.line
            and expected.copy = loaded.copy
)

select
    channel,
    count(*) filter (where is_expected) as expected,
    count(*) filter (where is_loaded) as loaded,
    count(*) filter (where not is_loaded) as missing,
    count(*) filter (where not is_expected) as extra,
    count(*) filter (where is_expected and is_loaded and not is_equal) as different
from compared
group by channel
order by channel desc
