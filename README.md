# shelfhouse

[![tests](https://github.com/LucasCarreiro/shelfhouse/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/LucasCarreiro/shelfhouse/actions/workflows/tests.yml)

shelfhouse is a retail data warehouse in SQL, on DuckDB. It loads the daily files of an invented chain of kitchen and household stores (exports of the tills, orders sent by the sales reps and the registers of the ERP) into a star schema, with the history of customers and prices.

The files are as messy as real ones, and the program that writes them also writes an answer key: every line that was really sold, every version of a customer or a price, and every defect that was planted. So the warehouse can be graded, line by line and to the cent.

```console
$ shelfhouse grade
                   expected   loaded  missing  extra  different
till lines          390,205  390,205        0      0          0
order lines          60,838   60,838        0      0          0
customer versions       523      523        0      0          0
product versions        321      321        0      0          0

amount                        total    difference
sold                  90,446,193.60
every delivered line  92,329,629.39  1,883,435.79  +2.08%
warehouse             90,429,404.63    -16,788.97  -0.02%

defects                 planted  recognized  missed  invented
conflicting_copies           68          68       0         0
customer_code_format      4,145       4,145       0         0
cut_file                     37          37       0         0
cut_register                 17          17       0         0
decimal_comma             4,138       4,138       0         0
late_event                  572         572       0         0
late_registration            12          12       0         0
lost_zeros                3,923       3,923       0         0
missing_quantity            789         789       0         0
month_first_date          2,145       2,145       0         0
price_without_decimals      735         735       0         0
repeated_event              390         390       0         0
repeated_file                37          37       0         0
repeated_line             1,213       1,213       0         0
training_receipt          1,548       1,548       0         0
unknown_customer            421         421       0         0
unknown_product           2,711       2,711       0         0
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

`generate` writes two years of deliveries (9,025 files, 102 MB with the key) in the folder `deliveries`, and `build` loads them into `shelfhouse.duckdb`. On a 2.30 GHz machine with two cores the first takes 9 seconds and the second 7. `--seed`, `--start` and `--end` make another chain or another period.

Any DuckDB client can read the result. With the one from `pip install duckdb-cli`, this is how much the customers of each rep bought in 2025. The first total counts each sale for the rep the customer had **on that day**, and the second for the rep the customer has now:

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
│ Aline Falcão   │    3154924.52 │    2925686.08 │
│ Bento Paiva    │    4024438.65 │    3972214.39 │
│ Caio Guedes    │    1840553.62 │    2216882.57 │
│ Débora Queiroz │    2816462.65 │    3162645.08 │
│ Elisa Brandão  │    2842213.24 │    2577464.99 │
│ Fábio Cordeiro │    2499237.13 │    2102870.18 │
│ Heitor Amaral  │    3769543.34 │    4057663.72 │
│ Íris Medeiros  │    2864251.29 │    2796197.43 │
└────────────────┴───────────────┴───────────────┘
```

A report made from the register of today would take 396,366.95 away from Fábio for customers that he had when they bought.

## Loading the next day

`build` only loads the files that are new or different. This is the last day of the two years, on top of all the others:

```console
$ shelfhouse build --until 2025-12-30
...
9,012 files loaded, 19,935 units replaced
11 checks passed
$ shelfhouse build
...
staging.order_lines            581 rows   0.01 s
staging.till_lines             696 rows   0.04 s
core.rejected_lines              0 rows   0.00 s
core.fct_sales                 856 rows   0.01 s
core.dim_date                  731 rows   0.01 s
core.findings               23,834 rows   0.05 s
13 files loaded, 84 units replaced
11 checks passed
$ shelfhouse build
nothing new
```

The last day takes 1.3 seconds, and loading everything takes 7.

A day is not as simple as adding its rows. Orders arrive up to six days late or are cancelled after the invoice, a cut file is sent again, a customer is registered days after the first purchase. [scripts/day_by_day.py](scripts/day_by_day.py) loads the two years one day at a time:

```console
$ python scripts/day_by_day.py deliveries
730 loads, half of them in less than 0.67 s
294 loads changed older days, up to 10 days back
adding only the rows of each day: -749 lines, -529,466.26
the tables are equal to the ones of a single load
```

So the thing that is replaced is not a day. It is a **unit**: the files of one store and day, one order with all its events, or one register of one night. A new file says which units changed, and each of them is built again from everything that was ever delivered about it.

- **The result does not depend on how the files arrive.** All at once, day by day or in a random order, the tables are the same, and [tests](tests/test_incremental.py) compare them row by row.
- The queries are the same in both cases. None of them knows whether it is reading two years or one file.
- A file is known by its name and its content, so loading twice does nothing, and a corrected file replaces what the old one brought. Loaded files can leave the folder.
- When a rule changes, the next `build` applies it to everything, from the rows already stored. The files can be gone.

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

[docs/deliveries.md](docs/deliveries.md) describes the files and all 19 defects.

## The warehouse

```mermaid
flowchart LR
    tills[Till files<br>CSV] --> raw
    orders[Order files<br>JSON lines] --> raw
    erp[ERP registers<br>CSV, every night] --> raw
    raw[raw<br>every line, as text] --> staging[staging<br>typed, repaired,<br>one outcome for each line]
    staging --> core[core<br>fct_sales<br>and 5 dimensions]
    core --> checks{11 checks}
    checks -->|all pass| commit[(shelfhouse.duckdb)]
    checks -->|one fails| rollback[previous version stays]
    key[Answer key] --> grade
    commit --> grade[grade]
```

| Table in `core` | One row for |
| --- | --- |
| `fct_sales` | each line sold, in a till or in an invoiced order. `flags` says what was repaired in it |
| `dim_customer` | each period in which the rep, the kind and the status of a customer stayed the same |
| `dim_product` | each period in which the list price of a product stayed the same |
| `dim_store`, `dim_rep` | each store and each rep, as they are now |
| `dim_date` | each day of the years with sales |
| `rejected_lines` | each line that was refused, with the reason |
| `findings` | each defect that was recognized |

- Every sale has a row in every dimension. A walk-in customer, a product that nobody registered and a sale without a rep have rows of their own, so an inner join never loses money.
- Each table is one `SELECT` in [src/shelfhouse/sql](src/shelfhouse/sql). The build finds the order by asking DuckDB which tables a query reads.
- No line disappears. Each delivered line has one outcome in `staging`: `sale`, `repeated`, `superseded`, `training`, `rejected`, and for the orders also `open` and `cancelled`.
- A load is one transaction. If a check finds a row out of place, the database stays as it was.
- The build never opens the answer key.

[docs/design.md](docs/design.md) explains the decisions and the alternatives.

## Limits

- The key only has the defects I thought of. A perfect grade says that those are handled, and nothing about others.
- The registers show one state for each night. A customer that changes twice between two registers has only the second change in the history.
- The checks and `core.findings` read the whole warehouse in every load, so a load gets slower as the history grows.
- There is one fact table. Targets and stock are not in the deliveries yet.
- A line in the order files that is not JSON, or a file that is not UTF-8, stops the build with the error of DuckDB.

## Development

```console
pip install -e '.[dev]'
pytest
ruff check . && ruff format --check .
mypy
sqlfluff lint src
```

MIT license.
