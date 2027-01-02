with
till_files as (
    select
        file,
        sum(amount) filter (where step = 'loaded') as loaded,
        bool_or(step = 'rejected') as has_rejected_lines
    from audit.movements
    where flow = 'tills'
    group by file
),

tills as (
    select
        'sum of the day in the till files' as total,
        files.file as part,
        files.total_announced as expected,
        coalesce(till_files.loaded, 0) as found,
        case
            when not files.is_complete then 'cut file'
            when till_files.has_rejected_lines then 'rejected lines'
        end as explanation
    from staging.till_files as files
    left join till_files on files.file = till_files.file
    where files.is_current
),

current_versions as (
    select
        'customers' as register,
        count(*) as versions
    from core.dim_customer
    where is_current and customer_code is not null
    union all
    select
        'products' as register,
        count(*) as versions
    from core.dim_product
    where is_current and product_code is not null
),

registers as (
    select
        files.register || ' in the last register' as total,
        files.file as part,
        files.rows_announced as expected,
        current_versions.versions as found
    from staging.register_files as files
    inner join current_versions on files.register = current_versions.register
    where files.is_complete
    qualify row_number() over (partition by files.register order by files.exported_on desc) = 1
),

sales_by_month as (
    select
        date_trunc('month', sold_on)::date as month,
        sum(total) as total,
        sum(total) filter (where rep_key <> 'no-rep') as total_of_reps,
        sum(total) filter (where customer_key not in ('walk-in', 'unregistered'))
            as total_of_customers
    from core.fct_sales
    group by all
),

below_the_marts as (
    select
        'sold in rep_results' as total,
        month,
        total_of_reps as amount
    from sales_by_month
    union all
    select
        'bought in customer_purchases' as total,
        month,
        total_of_customers as amount
    from sales_by_month
    union all
    select
        'sold in product_classes' as total,
        months.month,
        sum(sales.total) as amount
    from marts.months as months
    inner join sales_by_month as sales on sales.month between months.year_from and months.month
    group by months.month
    union all
    select
        unnest(['customers in rep_coverage', 'customers in customer_segments']) as total,
        month,
        count(*) as amount
    from marts.portfolio
    group by month
),

in_the_marts as (
    select
        'sold in rep_results' as total,
        month,
        sum(sold) as amount
    from marts.rep_results
    group by month
    union all
    select
        'bought in customer_purchases' as total,
        month,
        sum(total) as amount
    from marts.customer_purchases
    group by month
    union all
    select
        'sold in product_classes' as total,
        month,
        sum(sold) as amount
    from marts.product_classes
    group by month
    union all
    select
        'customers in rep_coverage' as total,
        month,
        sum(customers) as amount
    from marts.rep_coverage
    group by month
    union all
    select
        'customers in customer_segments' as total,
        month,
        count(*) as amount
    from marts.customer_segments
    group by month
),

marts as (
    select
        coalesce(below.total, above.total) as total,
        strftime(coalesce(below.month, above.month), '%Y-%m') as part,
        coalesce(below.amount, 0) as expected,
        coalesce(above.amount, 0) as found
    from below_the_marts as below
    full join in_the_marts as above on below.total = above.total and below.month = above.month
)

select
    total,
    part,
    expected,
    found,
    explanation
from (
    from tills
    union all by name
    from registers
    union all by name
    from marts
)
