with
written_cells as (
    select
        file,
        row_number,
        load_unit,
        upper(trim(rep)) as rep_code,
        month_column,
        written
    from raw.targets
    unpivot (written for month_column in (first_month, second_month, third_month))
),

months as (
    select
        file,
        month_column,
        try_cast(trim(written) || '-01' as date) as month
    from written_cells
    where row_number = 1
),

typed as (
    select
        cells.*,
        months.month,
        regexp_extract(cells.file, '(\d{4}-\d{2}-\d{2})', 1)::date as sent_on,
        staging.amount(cells.written) as amount
    from written_cells as cells
    inner join months
        on cells.file = months.file and cells.month_column = months.month_column
    where cells.row_number > 1
),

totals as (
    select
        file,
        month,
        max(amount) filter (where rep_code = 'TOTAL')
        - sum(amount) filter (where rep_code <> 'TOTAL') as missing
    from typed
    group by file, month
),

compared as (
    select
        typed.*,
        coalesce(totals.missing = 0, false) as total_is_right,
        coalesce(totals.missing = typed.amount * 999, false) and typed.amount <> 0
            as would_make_the_total_right
    from typed
    inner join totals on typed.file = totals.file and typed.month = totals.month
    where typed.rep_code <> 'TOTAL'
),

judged as (
    select
        *,
        count(*) filter (where would_make_the_total_right) over (partition by file, month) = 1
            as has_one_way_to_be_right
    from compared
)

select
    file,
    row_number,
    rep_code,
    month,
    sent_on,
    written,
    case
        when has_one_way_to_be_right and would_make_the_total_right then amount * 1000
        else amount
    end::decimal(14, 2) as amount,
    case
        when amount is null or not (total_is_right or has_one_way_to_be_right) then 'rejected'
        when sent_on > last_day(month) then 'too_late'
        else 'target'
    end as outcome,
    case
        when amount is null then 'unreadable_amounts'
        when not (total_is_right or has_one_way_to_be_right) then 'wrong_total'
    end as rejected_for,
    has_one_way_to_be_right and would_make_the_total_right as was_in_thousands,
    load_unit
from judged
