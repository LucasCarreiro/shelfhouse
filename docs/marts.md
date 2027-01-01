# Marts

The tables in `marts` answer the questions of a sales team. This page says what each one counts, because most of the disagreements about these numbers are about the definition and not about the sum.

All of them have one row for each month, from the first to the last one loaded. So each answer can be read as it was at the end of any month, and compared with the others. The queries below use the two years that `shelfhouse generate` writes.

## Months, customers and purchases

Three small tables hold the definitions that the others share.

- `marts.months`: the last day loaded in each month, if the month is complete, and its working days.
- `marts.portfolio`: the active customers of each rep **on the last day of the month**, from the history in `core.dim_customer`. A customer that went from Bento to Aline on the 10th counts for Aline. Each customer counts once, so the reps add up to the company.
- `marts.customer_purchases`: each receipt or order of a registered customer. It is a purchase when its total is above zero. A receipt with only a return is not, but its amount is still subtracted.

## Target against result: `marts.rep_results`

What each rep sold in the month, through orders, and how much of the target that is.

```console
$ duckdb shelfhouse.duckdb "
    select rep_name,
           sum(target) as target,
           sum(sold) as sold,
           round(100 * sum(sold) / sum(target), 1) as percent,
           count(*) filter (achieved >= 1) as months_on_target
    from marts.rep_results
    where year(month) = 2025
    group by rep_name
    order by percent desc"
┌────────────────┬───────────────┬───────────────┬─────────┬──────────────────┐
│    rep_name    │    target     │     sold      │ percent │ months_on_target │
│    varchar     │ decimal(38,2) │ decimal(38,2) │ double  │      int64       │
├────────────────┼───────────────┼───────────────┼─────────┼──────────────────┤
│ Heitor Amaral  │    3340500.00 │    3635781.24 │   108.8 │                9 │
│ Caio Guedes    │    1489500.00 │    1616287.98 │   108.5 │                8 │
│ Bento Paiva    │    3581000.00 │    3637493.05 │   101.6 │                6 │
│ Débora Queiroz │    2507500.00 │    2531058.55 │   100.9 │                7 │
│ Fábio Cordeiro │    2297000.00 │    2307723.54 │   100.5 │                6 │
│ Aline Falcão   │    2622500.00 │    2624423.01 │   100.1 │                8 │
│ Elisa Brandão  │    2721500.00 │    2660904.34 │    97.8 │                6 │
│ Íris Medeiros  │    3023000.00 │    2734474.21 │    90.5 │                4 │
└────────────────┴───────────────┴───────────────┴─────────┴──────────────────┘
```

- **A target counts if it was sent before the month ended.** The manager sends a new sheet of targets every three months, and sometimes corrects it. Some corrections change a month that is already over. Those are in `core.findings` as `late_target`, and the target stays as it was.
- In the month in progress, `target` is the one of the whole month, and `target_to_date` is the part for the working days already loaded. Orders are only invoiced on working days. `achieved` and `achieved_to_date` are the two comparisons.
- A rep with a target and no orders has `sold = 0`. A rep with orders and no target has an empty target, not zero.

In the two years, 16 targets were changed after the end of their month, all of them to a lower value. This is what would happen to the three that decide if the target was reached:

```console
$ duckdb shelfhouse.duckdb "
    with last_written as (
        select rep_code as rep_key, month, arg_max(amount, sent_on) as amount
        from staging.target_cells
        group by all
    )
    select results.rep_name,
           strftime(results.month, '%Y-%m') as month,
           round(100 * results.achieved, 1) as percent,
           round(100 * results.sold / last_written.amount, 1) as with_the_late_target
    from marts.rep_results as results
    join last_written using (rep_key, month)
    where results.achieved < 1 and results.sold >= last_written.amount
    order by results.month"
┌────────────────┬─────────┬─────────┬──────────────────────┐
│    rep_name    │  month  │ percent │ with_the_late_target │
│    varchar     │ varchar │ double  │        double        │
├────────────────┼─────────┼─────────┼──────────────────────┤
│ Caio Guedes    │ 2024-02 │    95.2 │                111.0 │
│ Fábio Cordeiro │ 2025-02 │    82.8 │                100.5 │
│ Caio Guedes    │ 2025-10 │    90.5 │                101.5 │
└────────────────┴─────────┴─────────┴──────────────────────┘
```

## Coverage: `marts.rep_coverage`

How many of the customers of a rep placed an order in the month. In Brazil this is the *positivação*.

```console
$ duckdb shelfhouse.duckdb "
    select rep_name, customers, with_orders, only_in_stores, without_purchases,
           round(100 * coverage, 1) as coverage
    from marts.rep_coverage
    where month = '2025-12-01'
    order by rep_name"
┌────────────────┬───────────┬─────────────┬────────────────┬───────────────────┬──────────┐
│    rep_name    │ customers │ with_orders │ only_in_stores │ without_purchases │ coverage │
│    varchar     │   int64   │    int64    │     int64      │       int64       │  double  │
├────────────────┼───────────┼─────────────┼────────────────┼───────────────────┼──────────┤
│ Aline Falcão   │        29 │          24 │              5 │                 0 │     82.8 │
│ Bento Paiva    │        38 │          29 │              7 │                 2 │     76.3 │
│ Caio Guedes    │        27 │          22 │              3 │                 2 │     81.5 │
│ Débora Queiroz │        32 │          26 │              6 │                 0 │     81.3 │
│ Elisa Brandão  │        32 │          24 │              6 │                 2 │     75.0 │
│ Fábio Cordeiro │        26 │          18 │              6 │                 2 │     69.2 │
│ Heitor Amaral  │        45 │          41 │              1 │                 3 │     91.1 │
│ Íris Medeiros  │        34 │          26 │              6 │                 2 │     76.5 │
└────────────────┴───────────┴─────────────┴────────────────┴───────────────────┴──────────┘
```

- Only an invoiced order makes a customer covered. A hotel that bought a glass in the store was not visited by anyone, so it is in `only_in_stores`.
- The customers are the ones of the last day of each month. With the register of today, the coverage of last year would change every time a customer changes rep.
- A customer that stopped buying stays in the portfolio until someone closes it in the ERP. The coverage goes down until then, and it should.

## ABC curve: `marts.product_classes`

Products in the order of what they sold in the last 12 months, and the share of everything that is sold up to each one.

```console
$ duckdb shelfhouse.duckdb "
    select class,
           count(*) as products,
           sum(sold) as sold,
           round(100 * sum(sold) / sum(sum(sold)) over (), 1) as percent
    from marts.product_classes
    where month = '2025-12-01'
    group by class
    order by class"
┌─────────┬──────────┬───────────────┬─────────┐
│  class  │ products │     sold      │ percent │
│ varchar │  int64   │ decimal(38,2) │ double  │
├─────────┼──────────┼───────────────┼─────────┤
│ A       │       58 │   38480120.66 │    80.1 │
│ B       │       29 │    7240179.46 │    15.1 │
│ C       │       23 │    2333466.08 │     4.9 │
└─────────┴──────────┴───────────────┴─────────┘
```

- A product is A when the ones before it have less than 80% of the amount, and B when they have less than 95%. So the product that crosses the line belongs to the class it completes, and there is always an A.
- A product in the register that sold nothing is a C with zero. Leaving it out would hide exactly the products that this table should find.
- Products that are not in the register have a row for each code, because they were sold.
- The comparison uses `before * 100 < total * 80`, without a division, because in DuckDB a division gives a floating-point number.

Each month has its own classes, so a product can be followed. These are all the changes in a year:

```console
$ duckdb shelfhouse.duckdb "
    select before.class as class_in_2024, after.class as class_in_2025, count(*) as products
    from marts.product_classes as before
    join marts.product_classes as after using (product_code)
    where before.month = '2024-12-01' and after.month = '2025-12-01'
      and before.class <> after.class
    group by all
    order by all"
┌───────────────┬───────────────┬──────────┐
│ class_in_2024 │ class_in_2025 │ products │
│    varchar    │    varchar    │  int64   │
├───────────────┼───────────────┼──────────┤
│ A             │ B             │        4 │
│ B             │ A             │        5 │
│ B             │ C             │        2 │
│ C             │ B             │        3 │
└───────────────┴───────────────┴──────────┘
```

## RFM: `marts.customer_segments`

The recency, frequency and amount of each customer in the last 12 months, a score from 1 to 5 for each of the three, and a segment.

The score is 1 + 5 × the share of customers that are worse, rounded down. A 4 means that at least 60% of the customers are worse. The usual `ntile(5)` cuts the list in five equal parts, so two customers that bought exactly the same can have different scores, and which one gets the better score depends on the order in which the database reads them.

| Segment | Rule, in this order |
| --- | --- |
| `new` | Customer since this month or the two before |
| `at risk` | More than 45 days without buying, and the scores of frequency and amount add up to 7 or more |
| `quiet` | More than 45 days without buying, or no purchases in the 12 months |
| `best` | The scores of frequency and amount add up to 8 or more |
| `steady` | Everyone else |

```console
$ duckdb shelfhouse.duckdb "
    select segment,
           count(*) as customers,
           sum(bought) as bought,
           round(avg(days_without_buying)) as days_without_buying
    from marts.customer_segments
    where month = '2025-12-01'
    group by segment
    order by bought desc"
┌─────────┬───────────┬───────────────┬─────────────────────┐
│ segment │ customers │    bought     │ days_without_buying │
│ varchar │   int64   │ decimal(38,2) │       double        │
├─────────┼───────────┼───────────────┼─────────────────────┤
│ best    │        90 │   14600137.27 │                 4.0 │
│ steady  │       146 │    6442332.50 │                 8.0 │
│ new     │        21 │     607741.52 │                 5.0 │
│ at risk │         1 │     211133.87 │                69.0 │
│ quiet   │         5 │     101598.02 │                78.0 │
└─────────┴───────────┴───────────────┴─────────────────────┘
```

### Who stopped buying

Most RFM tables take the risk from the recency score: a good customer with a 1 or a 2 is at risk. That score is relative, so about 40% of the customers have it in every month, even if all of them bought last week.

In these data the truth is known. Each customer that leaves stops buying up to four months before the ERP closes it, and the answer key has the day. [scripts/who_stopped.py](../scripts/who_stopped.py) tries three rules on every customer at the end of every month:

```console
$ python scripts/who_stopped.py
rule                            warnings   right   customers found
a recency score of 1 or 2          2,301      8%          80 of 81
five times the usual interval        154     60%          56 of 81
more than 45 days                    174     53%          53 of 81
```

With the score, 92% of the warnings are about customers that are still buying. The other two rules are about equal. I chose the number of days using four other chains (seeds 101 to 104), where neither was clearly better, and because anyone can check it without a calculator. The customers of this chain stop from one day to the next, so 45 is a good number here and nothing more. A real one should come from the history of the company.

## Cohorts: `marts.customer_cohorts`

Customers grouped by the month of their first purchase, and how many of each group bought again in each month after it.

```console
$ duckdb shelfhouse.duckdb "
    select months_later,
           sum(customers) as customers,
           sum(buyers) as buyers,
           round(100 * sum(buyers) / sum(customers), 1) as retention
    from marts.customer_cohorts
    where months_later in (1, 3, 6, 12)
    group by months_later
    order by months_later"
┌──────────────┬───────────┬────────┬───────────┐
│ months_later │ customers │ buyers │ retention │
│    int64     │  int128   │ int128 │  double   │
├──────────────┼───────────┼────────┼───────────┤
│            1 │       153 │    139 │      90.8 │
│            3 │       132 │    120 │      90.9 │
│            6 │       115 │     96 │      83.5 │
│           12 │        75 │     59 │      78.7 │
└──────────────┴───────────┴────────┴───────────┘
```

- **Only customers that arrived after the first day loaded are in a cohort.** The first purchase in the files is not the first purchase of an old customer. Without this rule, January 2024 would have a cohort of 164 customers instead of 1, and most of them had been buying for years.
- A month in which nobody of the group bought is a row with zero. A month that has not happened yet has no row. Confusing the two is what makes the last months of a retention table look like a disaster.
- The groups are small, from 1 to 11 customers, so one customer moves the percentage a lot. Add several groups before reading anything from it.
