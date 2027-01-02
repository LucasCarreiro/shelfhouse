# Changelog

## Unreleased

- `shelfhouse generate`: two years of deliveries of an invented retail chain, with till files, order events, ERP registers and target sheets, 21 kinds of defects and an answer key. The same seed gives the same files on every machine.
- `shelfhouse build`: raw, staging, core and marts tables on DuckDB, one `SELECT` for each table, in one transaction, checked before the commit. All the checks that fail are shown.
- `shelfhouse build` only loads the files that are new or different, and builds again only the store days, orders and registers they touch. The result is the same as loading everything at once, in any order of arrival. `--until` leaves later days for another load.
- When a rule changes, `shelfhouse build` applies it to everything from the rows already stored, and the files are not needed.
- The ERP registers are delivered every night. Customers change rep, kind, status and name, and prices go up once a year.
- Star schema: `dim_customer` and `dim_product` with one row for each version, `dim_store`, `dim_rep` and `dim_date`. Each sale points to the version that was valid on its day.
- `core.fct_sales`, one row for each line sold in a till or in an invoiced order, with the repairs made in it. `core.rejected_lines` and `core.findings` show what was refused and what was found.
- `shelfhouse grade`: compares the warehouse with the answer key, line by line, version by version and defect by defect.
- `core.fct_targets`: the target of each rep and month, from the last sheet sent before the month ended.
- Marts for each month: target against result, coverage of customers, ABC curve of the last 12 months, RFM with segments and cohorts.
- A contract for each table, with the meaning of the columns and 345 rules: keys, references, allowed values, when a column is empty, and conditions that are always true. They run before each commit, and again over everything when a contract changes.
- `audit.movements` and `audit.totals`: every line and amount from the files to `core`, and each total compared with the one below it. `shelfhouse reconcile` prints them.
- `shelfhouse trace`: where a column comes from, down to the files, which columns choose its rows, and what it changes.
- `shelfhouse dictionary`: a page for each layer with every table and column, from the contracts and the lineage.
