# Changelog

## Unreleased

- `shelfhouse generate`: two years of deliveries of an invented retail chain, with till files, order events and ERP registers, 19 kinds of defects and an answer key. The same seed gives the same files on every machine.
- `shelfhouse build`: raw, staging and core tables on DuckDB, one `SELECT` for each table, in one transaction, with 11 checks before the commit.
- `shelfhouse build` only loads the files that are new or different, and builds again only the store days, orders and registers they touch. The result is the same as loading everything at once, in any order of arrival. `--until` leaves later days for another load.
- The ERP registers are delivered every night. Customers change rep, kind, status and name, and prices go up once a year.
- Star schema: `dim_customer` and `dim_product` with one row for each version, `dim_store`, `dim_rep` and `dim_date`. Each sale points to the version that was valid on its day.
- `core.fct_sales`, one row for each line sold in a till or in an invoiced order, with the repairs made in it. `core.rejected_lines` and `core.findings` show what was refused and what was found.
- `shelfhouse grade`: compares the warehouse with the answer key, line by line, version by version and defect by defect.
