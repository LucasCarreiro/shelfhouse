# shelfhouse

[![tests](https://github.com/LucasCarreiro/shelfhouse/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/LucasCarreiro/shelfhouse/actions/workflows/tests.yml)

shelfhouse is a retail data warehouse in SQL, on DuckDB. It loads the daily files of an invented chain of kitchen and household stores (exports of the tills, orders sent by the sales reps, the registers of the ERP and the sheets with the sales targets) into a star schema, with the history of customers and prices. On top of it, five tables answer the questions of a sales team: target against result, coverage of customers, ABC curve, RFM and cohorts.

The files are as messy as real ones, and the program that writes them also writes an answer key: every line that was really sold, every version of a customer or a price, every target, and every defect that was planted. So the warehouse can be graded, line by line and to the cent. Any number in it can be followed down to the files, and any line of the files can be found in the warehouse or in the list of what was left out.

```console
$ shelfhouse grade
                   expected   loaded  missing  extra  different
till lines          390,205  390,205        0      0          0
order lines          59,212   59,212        0      0          0
customer versions       523      523        0      0          0
product versions        321      321        0      0          0
rep targets             192      192        0      0          0

amount                        total    difference
sold                  89,409,373.87
every delivered line  91,262,859.96  1,853,486.09  +2.07%
warehouse             89,392,584.90    -16,788.97  -0.02%

defects                 planted  recognized  missed  invented
conflicting_copies           68          68       0         0
customer_code_format      4,042       4,042       0         0
cut_file                     37          37       0         0
cut_register                 17          17       0         0
decimal_comma             4,031       4,031       0         0
late_event                  558         558       0         0
late_registration            12          12       0         0
late_target                  16          16       0         0
lost_zeros                3,923       3,923       0         0
missing_quantity            789         789       0         0
month_first_date          2,145       2,145       0         0
price_without_decimals      735         735       0         0
repeated_event              379         379       0         0
repeated_file                37          37       0         0
repeated_line             1,213       1,213       0         0
target_in_thousands           6           6       0         0
training_receipt          1,548       1,548       0         0
unknown_customer            402         402       0         0
unknown_product           2,660       2,660       0         0
unreadable_amounts           75          75       0         0
wrong_clock                 858         858       0         0
```

The 0.02% that is missing is 143 lines the warehouse refused to load, because nothing in the files says what the right values are. They are in `core.rejected_lines` with the reason, the file and the line.

## Try it

It needs Python 3.11 or later.

```console
pip install git+https://github.com/LucasCarreiro/shelfhouse
shelfhouse generate
shelfhouse build
shelfhouse grade
```

`generate` writes two years of deliveries (9,038 files, 102 MB with the key) in the folder `deliveries`, and `build` loads them into `shelfhouse.duckdb`. On a 2.30 GHz machine with two cores the first takes 9 seconds and the second 8. `--seed`, `--start` and `--end` make another chain or another period.

Any DuckDB client can read the result, such as the one from `pip install duckdb-cli`.

## The answers

| Table in `marts` | Question | The part that usually goes wrong |
| --- | --- | --- |
| `rep_results` | Who reached the target? | A target that was changed after the month ended does not count |
| `rep_coverage` | How many customers of each rep placed an order? | The customers are the ones the rep had at the end of that month, not today |
| `product_classes` | Which products make 80% of the sales? | Products that sold nothing are in the list |
| `customer_segments` | Who are the best customers, and who stopped buying? | Equal customers get equal scores |
| `customer_cohorts` | How many new customers come back? | Old customers are not new only because the files start in January |

All of them have a row for each month, so an answer can be read as it was at any time. This is the one that a manager should call:

```console
$ duckdb shelfhouse.duckdb "
    select customer_name, rep_name, last_purchase_on, purchases, bought
    from marts.customer_segments
    join core.dim_rep using (rep_key)
    where month = '2025-12-01' and segment = 'at risk'"
┌───────────────────┬─────────────┬──────────────────┬───────────┬───────────────┐
│   customer_name   │  rep_name   │ last_purchase_on │ purchases │    bought     │
│      varchar      │   varchar   │       date       │   int64   │ decimal(38,2) │
├───────────────────┼─────────────┼──────────────────┼───────────┼───────────────┤
│ Copper Bay Clinic │ Bento Paiva │ 2025-10-23       │        66 │     211133.87 │
└───────────────────┴─────────────┴──────────────────┴───────────┴───────────────┘
```

The answer key says that this customer stopped buying on 20 October. The ERP still has it as active.

The usual way of finding these customers, a low recency score, is wrong in 92% of the warnings here. [docs/marts.md](docs/marts.md) compares three rules with the key, and has the definition of every number with a query and its output. Each table is also [calculated a second time](tests/reference.py), in Python and from the answer key, and the tests compare them row by row.

The history of the customers changes the answers too. This is how much the customers of each rep bought in 2025. The first total counts each sale for the rep the customer had **on that day**, and the second for the rep the customer has now:

```console
$ duckdb shelfhouse.duckdb "
    select reps.rep_name,
           sum(sales.total) filter (past.rep_key = reps.rep_key) as on_that_day,
           sum(sales.total) filter (present.rep_key = reps.rep_key) as today
    from core.fct_sales as sales
    join core.dim_customer as past using (customer_key)
    join core.dim_customer as present
        on sales.customer_code = present.customer_code and present.is_current
    join core.dim_rep as reps on reps.rep_key in (past.rep_key, present.rep_key)
    where year(sales.sold_on) = 2025
    group by all
    order by 1"
┌────────────────┬───────────────┬───────────────┐
│    rep_name    │  on_that_day  │     today     │
│    varchar     │ decimal(38,2) │ decimal(38,2) │
├────────────────┼───────────────┼───────────────┤
│ Aline Falcão   │    2960610.07 │    2727756.59 │
│ Bento Paiva    │    3856311.98 │    3805317.93 │
│ Caio Guedes    │    1794211.69 │    2177902.03 │
│ Débora Queiroz │    2754591.70 │    3097712.53 │
│ Elisa Brandão  │    2756306.68 │    2490672.75 │
│ Fábio Cordeiro │    2470545.35 │    2069796.36 │
│ Heitor Amaral  │    3748146.72 │    4037919.52 │
│ Íris Medeiros  │    2838286.84 │    2771933.32 │
└────────────────┴───────────────┴───────────────┘
```

A report made from the register of today would take 400,748.99 away from Fábio for customers that he had when they bought.

## Loading the next day

`build` only loads the files that are new or different. This is the last day of the two years, on top of all the others:

```console
$ shelfhouse build --until 2025-12-30
...
9,025 files loaded, 19,619 units replaced
38 contracts and 9 checks passed
$ shelfhouse build
...
staging.order_lines            563 rows   0.01 s
staging.till_lines             696 rows   0.03 s
core.rejected_lines              0 rows   0.00 s
core.fct_sales                 856 rows   0.01 s
...
marts.customer_segments      5,465 rows   0.03 s
audit.movements             15,082 rows   0.11 s
audit.totals                 5,418 rows   0.01 s
13 files loaded, 81 units replaced
38 contracts and 9 checks passed
$ shelfhouse build
nothing new
```

The last day takes 1.7 seconds, and loading everything takes 8.

A day is not as simple as adding its rows. Orders arrive up to six days late or are cancelled after the invoice, a cut file is sent again, a customer is registered days after the first purchase. [scripts/day_by_day.py](scripts/day_by_day.py) loads the two years one day at a time:

```console
$ python scripts/day_by_day.py deliveries
730 loads, half of them in less than 1.21 s
278 loads changed older days, up to 10 days back
adding only the rows of each day: -699 lines, -532,962.43
the tables are equal to the ones of a single load
```

So the thing that is replaced is not a day. It is a **unit**: the files of one store and day, one order with all its events, or one register of one night. A new file says which units changed, and each of them is built again from everything that was ever delivered about it.

- **The result does not depend on how the files arrive.** All at once, day by day or in a random order, the tables are the same, and [tests](tests/test_incremental.py) compare them row by row.
- The queries are the same in both cases. None of them knows whether it is reading two years or one file.
- A file is known by its name and its content, so loading twice does nothing, and a corrected file replaces what the old one brought. Loaded files can leave the folder.
- When a rule changes, the next `build` applies it to everything, from the rows already stored. The files can be gone.

## Nothing gets lost

`reconcile` follows the lines and the money from the files to the answers:

```console
$ shelfhouse reconcile
tills       files    lines         amount
delivered   5,370  397,040  52,131,068.90
superseded     74   -3,863    -495,338.50
training      627   -1,548    -201,573.65
repeated    1,065   -1,213    -167,646.52
rejected      141     -211     -24,891.20
loaded      5,296  390,205  51,241,619.03

orders      files    lines          amount
delivered     668  132,372   85,121,681.19
superseded    601  -67,365  -43,334,967.23
cancelled     330   -3,183   -2,033,200.23
repeated      292   -2,084   -1,253,142.06
open            5     -528     -349,405.80
loaded        575   59,212   38,150,965.87

targets    files  lines          amount
delivered     13    312   60,597,747.50
too_late       5    -64  -11,003,000.00
replaced       5    -56  -12,123,500.00
repaired       2      0    1,246,252.50
loaded        13    192   38,717,500.00

totals                            parts        expected           found  difference    explained by
sum of the day in the till files  5,296   51,258,408.00   51,241,619.03  -16,788.97  rejected lines
bought in customer_purchases         24   40,935,730.01   40,935,730.01        0.00
customers in customer_segments       24        5,465.00        5,465.00        0.00
customers in rep_coverage            24        5,465.00        5,465.00        0.00
customers in the last register        1          338.00          338.00        0.00
products in the last register         1          107.00          107.00        0.00
sold in product_classes              24  777,547,122.08  777,547,122.08        0.00
sold in rep_results                  24   38,150,965.87   38,150,965.87        0.00
```

A line that was delivered is in the sales, or in one of the rows with a minus sign. The build compares this for each file and stops if a line is missing.

Each till file ends with the sum of the day, as the till calculated it. The warehouse has 16,788.97 less than those sums, in 141 files with rejected lines. `grade` finds the same number with the answer key, and `reconcile` does not open it, so this part would work with real files.

## Where a number comes from

```console
$ shelfhouse trace marts.rep_results.sold
comes from
  core.fct_sales.total
    staging.order_lines.total, copied
      staging.order_events.lines
        raw.order_events.event, in orders/*.jsonl
    staging.till_lines.total, copied
      raw.till_rows.total, in tills/*/*.csv
its rows are chosen by
  core.dim_rep.rep_key
  core.fct_sales.rep_key
  core.fct_sales.sold_on
  core.fct_targets.month
  core.fct_targets.rep_key
  marts.months.month
goes to
  audit.totals: found
```

With a column of a file, such as `raw.customers.rep`, it shows everything that would change with it.

The lineage is not written by hand. DuckDB plans each query with every star, macro and step resolved, and [lineage.py](src/shelfhouse/lineage.py) reads that plan. To know if it is right, [a script](scripts/check_lineage.py) changes the data of one column at a time and looks at what changes after it:

```console
$ python scripts/check_lineage.py
1,750 queries, each with one column changed below it
0 columns changed without a link
503 of 548 links seen
```

The [data dictionary](docs/dictionary/README.md) describes the 38 tables and 329 columns. It is written by `shelfhouse dictionary`, from the queries and from a contract next to each of them:

```toml
[columns.sold_at]
about = "Day and time of the sale."
empty_when = "list_contains(flags, 'wrong_clock')"
```

`about` goes to the dictionary. The second line goes there too, and it is also a rule: in every load, the time has to be empty when the clock of the till was wrong, and only then. There are 345 rules in all.

## How a line gets into the sales

A till writes `04/03/2025`. Is it March or April? Both dates exist, so no parser can tell. The name of the file can: it says which day the store was closing.

That is the rule for every repair: **something else in the delivery has to prove the right value.**

| Written in the file | Evidence | What happens |
| --- | --- | --- |
| `03/04/2025` in the file of 4 March | the day in the name of the file | the date is read month first |
| price `1680`, quantity 1, discount `2,52`, total `14,28` | only 16.80 gives that total | the price gets its decimals back |
| no quantity, price `79,90`, total `159,80` | the total is exactly two prices | the quantity is 2 |
| the same line twice, all fields equal | the receipt and the line number | one is loaded, the other is a repetition |
| the same line twice, quantities 1 and 3 | none | both are rejected |
| a file that ends in the middle of a line | the last row, with the count and the sum, is missing | the complete file that came later is used |
| a register with 200 customers instead of 338 | the last row, with the count, is missing | nobody left: the register of that night is ignored |
| a customer first seen on 15 March, `since` 1 March | the register itself | the sales between the two dates find their customer |
| a target of `176,50` among targets of 100.000,00 | only 176.500,00 gives the total of the sheet | the target gets its thousands back |

[docs/deliveries.md](docs/deliveries.md) describes the files and all 21 defects.

## The warehouse

```mermaid
flowchart LR
    tills[Till files<br>CSV] --> raw
    orders[Order files<br>JSON lines] --> raw
    erp[ERP registers<br>CSV, every night] --> raw
    targets[Target sheets<br>CSV, every quarter] --> raw
    raw[raw<br>every line, as text] --> staging[staging<br>typed, repaired,<br>one outcome for each line]
    staging --> core[core<br>2 facts<br>and 5 dimensions]
    core --> marts[marts<br>5 answers]
    marts --> audit[audit<br>every line and total,<br>compared]
    audit --> checks{38 contracts<br>and 9 checks}
    checks -->|all pass| commit[(shelfhouse.duckdb)]
    checks -->|one fails| rollback[previous version stays]
    key[Answer key] --> grade
    commit --> grade[grade]
```

| Table in `core` | One row for |
| --- | --- |
| `fct_sales` | each line sold, in a till or in an invoiced order. `flags` says what was repaired in it |
| `fct_targets` | each target that counts, for a rep and a month |
| `dim_customer` | each period in which the rep, the kind and the status of a customer stayed the same |
| `dim_product` | each period in which the list price of a product stayed the same |
| `dim_store`, `dim_rep` | each store and each rep, as they are now |
| `dim_date` | each day of the years with sales or targets |
| `rejected_lines` | each line or target that was refused, with the reason |
| `findings` | each defect that was recognized |

- Every sale has a row in every dimension. A walk-in customer, a product that nobody registered and a sale without a rep have rows of their own, so an inner join never loses money.
- Each table is one `SELECT` in [src/shelfhouse/sql](src/shelfhouse/sql). The build finds the order by asking DuckDB which tables a query reads.
- No line disappears. Each delivered line has one outcome in `staging`: `sale`, `repeated`, `superseded`, `training`, `rejected`, and for the orders also `open` and `cancelled`.
- A load is one transaction. If a contract or a check finds a row out of place, the database stays as it was.
- The build never opens the answer key.

[docs/design.md](docs/design.md) explains the decisions and the alternatives.

## Limits

- The key only has the defects I thought of. A perfect grade says that those are handled, and nothing about others.
- The registers show one state for each night. A customer that changes twice between two registers has only the second change in the history.
- The checks, `core.findings`, the marts and the audit read the whole warehouse in every load, so a load gets slower as the history grows.
- `customer_cohorts` is not in the reconciliation, because it leaves old customers out on purpose. Only the tests compare it.
- The plan that the lineage reads is internal to DuckDB, so this version only accepts DuckDB 2.0. `build` does not use it.
- Stock is not in the deliveries yet.
- The customers of this chain stop buying from one day to the next. Real ones also slow down, and no rule here looks for that.
- An order, a target or a customer with a rep that is in no complete register stops the load until that register arrives.
- A line in the order files that is not JSON, or a file that is not UTF-8, stops the build with the error of DuckDB.

## Development

```console
pip install -e '.[dev]'
pytest
ruff check . && ruff format --check .
mypy
sqlfluff lint src
```

After a change in a query or a contract, `shelfhouse build` and `shelfhouse dictionary` write the pages in `docs/dictionary` again. The tests fail if they are out of date.

With the two years built in this folder and `duckdb-cli` installed, `python scripts/check_documentation.py` runs the commands of these pages and compares the results with what is written. The CI does it in every push.

MIT license.
