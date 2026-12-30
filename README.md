# shelfhouse

[![tests](https://github.com/LucasCarreiro/shelfhouse/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/LucasCarreiro/shelfhouse/actions/workflows/tests.yml)

shelfhouse is a retail data warehouse in SQL, on DuckDB. It loads the daily files of an invented chain of kitchen and household stores: exports of the tills, orders sent by the sales reps and the registers of the ERP.

The files are as messy as real ones, and the program that writes them also writes an answer key: every line that was really sold and every defect that was planted. So the warehouse can be graded, line by line and to the cent.

```console
$ shelfhouse grade
lines  expected   loaded  missing  extra  different
till    390,205  390,205        0      0          0
order    62,065   62,065        0      0          0

amount                        total    difference
sold                  90,560,042.14
every delivered line  92,428,392.42  1,868,350.28  +2.06%
warehouse             90,543,253.17    -16,788.97  -0.02%

defects                 planted  recognized  missed  invented
conflicting_copies           68          68       0         0
customer_code_format      4,129       4,129       0         0
cut_file                     37          37       0         0
decimal_comma             3,842       3,842       0         0
late_event                  593         593       0         0
lost_zeros                3,923       3,923       0         0
missing_quantity            789         789       0         0
month_first_date          2,145       2,145       0         0
price_without_decimals      735         735       0         0
repeated_event              422         422       0         0
repeated_file                37          37       0         0
repeated_line             1,213       1,213       0         0
training_receipt          1,548       1,548       0         0
unknown_customer            392         392       0         0
unknown_product           2,698       2,698       0         0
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

`generate` writes two years of deliveries (6,101 till and order files, 90 MB with the key) in the folder `deliveries`, and `build` loads them into `shelfhouse.duckdb`. On a 2.30 GHz machine with two cores the first takes 8 seconds and the second 4. `--seed`, `--start` and `--end` make another chain or another period.

Any DuckDB client can read the result. With the one from `pip install duckdb-cli`:

```console
$ duckdb shelfhouse.duckdb "
    select strftime(sold_on, '%Y-%m') as month,
           sum(total) filter (channel = 'till') as tills,
           sum(total) filter (channel = 'order') as orders
    from core.fct_sales
    where sold_on >= '2025-07-01'
    group by month
    order by month"
┌─────────┬───────────────┬───────────────┐
│  month  │     tills     │    orders     │
│ varchar │ decimal(38,2) │ decimal(38,2) │
├─────────┼───────────────┼───────────────┤
│ 2025-07 │    2150273.97 │    1721343.28 │
│ 2025-08 │    2098649.96 │    1725104.38 │
│ 2025-09 │    1867410.46 │    1956834.83 │
│ 2025-10 │    2208643.84 │    2004151.36 │
│ 2025-11 │    2970793.38 │    2081868.21 │
│ 2025-12 │    3476320.21 │    2765496.05 │
└─────────┴───────────────┴───────────────┘
```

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

[docs/deliveries.md](docs/deliveries.md) describes the files and all 17 defects.

## The warehouse

```mermaid
flowchart LR
    tills[Till files<br>CSV] --> raw
    orders[Order files<br>JSON lines] --> raw
    erp[ERP registers<br>CSV] --> raw
    raw[raw<br>every line, as text] --> staging[staging<br>typed, repaired,<br>one outcome for each line]
    staging --> core[core<br>fct_sales<br>rejected_lines<br>findings]
    core --> checks{8 checks}
    checks -->|all pass| commit[(shelfhouse.duckdb)]
    checks -->|one fails| rollback[previous version stays]
    key[Answer key] --> grade
    commit --> grade[grade]
```

- Each table is one `SELECT` in [src/shelfhouse/sql](src/shelfhouse/sql). The build finds the order by asking DuckDB which tables a query reads.
- No line disappears. Each delivered line has one outcome in `staging`: `sale`, `repeated`, `superseded`, `training`, `rejected`, and for the orders also `open` and `cancelled`.
- `core.fct_sales` has one row for each line sold, in a till or in an invoiced order. The column `flags` says what was repaired in it.
- The build is one transaction. If a check finds a row out of place, the database stays as it was.
- The build never opens the answer key.

[docs/design.md](docs/design.md) explains the decisions and the alternatives.

## Limits

- The key only has the defects I thought of. A perfect grade says that those are handled, and nothing about others.
- The build loads everything from the start each time.
- The fact table has the codes of stores, products, customers and reps. The dimensions are not modeled yet, only cleaned in `staging`.
- A line in the order files that is not JSON, or a till file that is not UTF-8, stops the build with the error of DuckDB.

## Development

```console
pip install -e '.[dev]'
pytest
ruff check . && ruff format --check .
mypy
sqlfluff lint src
```

MIT license.
