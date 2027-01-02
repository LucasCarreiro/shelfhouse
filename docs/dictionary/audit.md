# audit

The proof that nothing was lost between the files and the answers. A column without a text in *When it is empty* is never empty. [All the tables](README.md).

## audit.movements

Each step of each file: the lines it brought, the ones that were left out and why, and the ones that arrived in `core`. [Query](../../src/shelfhouse/sql/audit/movements.sql).

- Key: `file`, `step`
- Always true: `step in ('delivered', 'loaded', 'repaired') or lines < 0`
- Reads: [core.fct_sales](core.md#corefct_sales), [core.fct_targets](core.md#corefct_targets), [raw.order_events](raw.md#raworder_events), [raw.targets](raw.md#rawtargets), [raw.till_rows](raw.md#rawtill_rows), [staging.order_lines](staging.md#stagingorder_lines), [staging.target_cells](staging.md#stagingtarget_cells), [staging.till_lines](staging.md#stagingtill_lines)
- Read by: [audit.totals](audit.md#audittotals)
- Rows chosen by: `core.fct_sales.channel`, `core.fct_sales.file`, `core.fct_targets.file`, `core.fct_targets.month`, `core.fct_targets.rep_key`, `raw.order_events.event`, `raw.order_events.file`, `raw.targets.file`, `raw.targets.first_month`, `raw.targets.rep`, `raw.targets.row_number`, `raw.targets.second_month`, `raw.targets.third_month`, `raw.till_rows.file`, `raw.till_rows.record`, `raw.till_rows.row_number`, `staging.order_lines.file`, `staging.order_lines.outcome`, `staging.target_cells.file`, `staging.target_cells.month`, `staging.target_cells.outcome`, `staging.target_cells.rep_code`, `staging.target_cells.was_in_thousands`, `staging.till_lines.file`, `staging.till_lines.outcome`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `flow` | varchar | What the file brings. One of `tills`, `orders`, `targets`. |  |  |
| `file` | varchar | Name of the file. |  | copy of `core.fct_sales.file`, copy of `core.fct_targets.file`, copy of `raw.order_events.file`, copy of `raw.targets.file`, copy of `raw.till_rows.file`, copy of `staging.order_lines.file`, copy of `staging.target_cells.file`, copy of `staging.till_lines.file` |
| `step` | varchar | `delivered` is counted in `raw` and `loaded` in `core`. `repaired` changes the amount and not the lines. The others are the outcomes in `staging`, and `replaced` is a target that a later sheet changed. One of `delivered`, `repaired`, `superseded`, `training`, `repeated`, `rejected`, `open`, `cancelled`, `too_late`, `replaced`, `loaded`. |  | copy of `staging.order_lines.outcome`, copy of `staging.target_cells.outcome`, copy of `staging.till_lines.outcome` |
| `lines` | bigint | Lines of receipts or orders, or targets. Negative when they are left out. |  |  |
| `amount` | decimal(38,2) | Sum of their amounts, as far as they can be read. |  | `core.fct_sales.total`, `core.fct_targets.target`, `raw.order_events.event`, `raw.targets.first_month`, `raw.targets.second_month`, `raw.targets.third_month`, `raw.till_rows.total`, `staging.order_lines.total`, `staging.target_cells.amount`, `staging.target_cells.written`, `staging.till_lines.total` |

## audit.totals

Each total that is known from two places, and has to be the same. [Query](../../src/shelfhouse/sql/audit/totals.sql).

- Key: `total`, `part`
- Reads: [audit.movements](audit.md#auditmovements), [core.dim_customer](core.md#coredim_customer), [core.dim_product](core.md#coredim_product), [core.fct_sales](core.md#corefct_sales), [marts.customer_purchases](marts.md#martscustomer_purchases), [marts.customer_segments](marts.md#martscustomer_segments), [marts.months](marts.md#martsmonths), [marts.portfolio](marts.md#martsportfolio), [marts.product_classes](marts.md#martsproduct_classes), [marts.rep_coverage](marts.md#martsrep_coverage), [marts.rep_results](marts.md#martsrep_results), [staging.register_files](staging.md#stagingregister_files), [staging.till_files](staging.md#stagingtill_files)
- Rows chosen by: `audit.movements.file`, `audit.movements.flow`, `core.dim_customer.customer_code`, `core.dim_customer.is_current`, `core.dim_product.is_current`, `core.dim_product.product_code`, `core.fct_sales.sold_on`, `marts.customer_purchases.month`, `marts.customer_segments.month`, `marts.months.month`, `marts.months.year_from`, `marts.portfolio.month`, `marts.product_classes.month`, `marts.rep_coverage.month`, `marts.rep_results.month`, `staging.register_files.exported_on`, `staging.register_files.is_complete`, `staging.register_files.register`, `staging.till_files.file`, `staging.till_files.is_current`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `total` | varchar | What is compared. One of `sum of the day in the till files`, `customers in the last register`, `products in the last register`, `sold in rep_results`, `bought in customer_purchases`, `sold in product_classes`, `customers in rep_coverage`, `customers in customer_segments`. |  | `staging.register_files.register` |
| `part` | varchar | File or month of the comparison. |  | `core.fct_sales.sold_on`, `marts.customer_purchases.month`, `marts.customer_segments.month`, `marts.months.month`, `marts.portfolio.month`, `marts.product_classes.month`, `marts.rep_coverage.month`, `marts.rep_results.month`, copy of `staging.register_files.file`, copy of `staging.till_files.file` |
| `expected` | decimal(38,2) | The total in the file, or in the table below. | The file ends before its total. | `core.fct_sales.customer_key`, `core.fct_sales.rep_key`, `core.fct_sales.total`, copy of `staging.register_files.rows_announced`, copy of `staging.till_files.total_announced` |
| `found` | decimal(38,2) | The total in the warehouse, in the table that is compared. |  | `audit.movements.amount`, `audit.movements.step`, `marts.customer_purchases.total`, `marts.product_classes.sold`, `marts.rep_coverage.customers`, `marts.rep_results.sold` |
| `explanation` | varchar | Why the two can be different. One of `rejected lines`, `cut file`. | Nothing explains a difference, so there cannot be one. | `audit.movements.step`, `staging.till_files.is_complete` |
