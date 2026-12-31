with
records as (
    select
        'customers' as register,
        customer_code as code,
        exported_on,
        changed_on,
        customer_since as declared_start,
        [kind, rep_code, status] as tracked
    from staging.customers
    union all
    select
        'products' as register,
        product_code as code,
        exported_on,
        changed_on,
        changed_on as declared_start,
        [list_price::varchar] as tracked
    from staging.products
),

nights as (
    select
        register,
        exported_on,
        lag(exported_on) over nights_in_order as night_before,
        lead(exported_on) over nights_in_order as night_after
    from staging.register_files
    where is_complete
    window nights_in_order as (partition by register order by exported_on)
),

compared as (
    select
        records.*,
        nights.night_before,
        lag(records.exported_on) over history as seen_before,
        lag(records.tracked) over history as tracked_before,
        case
            when lead(records.exported_on) over history is distinct from nights.night_after
                then nights.night_after
        end as gone_on
    from records
    inner join nights
        on records.register = nights.register and records.exported_on = nights.exported_on
    window history as (partition by records.register, records.code order by records.exported_on)
),

dated as (
    select
        *,
        case
            when seen_before is null then least(declared_start, exported_on)
            when changed_on > night_before and changed_on <= exported_on then changed_on
            else exported_on
        end as valid_from,
        min(gone_on) over (
            partition by register, code
            order by exported_on
            rows between current row and unbounded following
        ) as next_gone_on
    from compared
),

starts as (
    select *
    from dated
    where
        seen_before is null
        or seen_before < night_before
        or tracked is distinct from tracked_before
)

select
    register,
    code,
    exported_on as first_seen_on,
    valid_from,
    coalesce(
        least(
            lead(valid_from) over (partition by register, code order by exported_on),
            next_gone_on
        ),
        date '9999-12-31'
    ) as valid_to,
    seen_before is null
    and night_before is not null
    and changed_on > declared_start as is_late
from starts
