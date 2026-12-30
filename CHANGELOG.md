# Changelog

## Unreleased

- `shelfhouse generate`: two years of deliveries of an invented retail chain, with till files, order events and ERP registers, 17 kinds of defects and an answer key. The same seed gives the same files on every machine.
- `shelfhouse build`: raw, staging and core tables on DuckDB, one `SELECT` for each table, in one transaction, with 8 checks before the commit.
- `core.fct_sales`, one row for each line sold in a till or in an invoiced order, with the repairs made in it. `core.rejected_lines` and `core.findings` show what was refused and what was found.
- `shelfhouse grade`: compares the warehouse with the answer key, line by line and defect by defect.
