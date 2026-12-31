with
in_sales as (
    select
        unnest(flags) as finding,
        'sale' as outcome,
        file,
        document,
        line
    from core.fct_sales
),

in_rejected_lines as (
    select
        rejected_for as finding,
        'rejected' as outcome,
        file,
        document,
        line
    from core.rejected_lines
),

in_other_till_lines as (
    select
        case outcome
            when 'repeated' then 'repeated_line'
            when 'training' then 'training_receipt'
        end as finding,
        outcome,
        file,
        document,
        line
    from staging.till_lines
    where outcome in ('repeated', 'training')
),

in_till_files as (
    select
        case when is_complete then 'repeated_file' else 'cut_file' end as finding,
        case when is_current then 'incomplete' else 'superseded' end as outcome,
        file
    from staging.till_files
    where not (is_current and is_complete)
),

in_order_events as (
    select
        event_flag as finding,
        outcome,
        file,
        event_id as document
    from staging.order_events
    where event_flag is not null
),

in_register_files as (
    select
        'cut_register' as finding,
        'ignored' as outcome,
        file
    from staging.register_files
    where not is_complete
),

in_registers as (
    select
        'late_registration' as finding,
        'backdated' as outcome,
        files.file,
        versions.code as document
    from staging.record_versions as versions
    inner join staging.register_files as files
        on
            versions.register = files.register
            and versions.first_seen_on = files.exported_on
            and files.is_complete
    where versions.is_late
)

select distinct
    finding,
    outcome,
    file,
    document,
    line
from (
    from in_sales
    union all by name
    from in_rejected_lines
    union all by name
    from in_other_till_lines
    union all by name
    from in_till_files
    union all by name
    from in_order_events
    union all by name
    from in_register_files
    union all by name
    from in_registers
)
