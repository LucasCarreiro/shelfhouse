# core

The star schema: what was sold, the targets, and the history of customers and prices. A column without a text in *When it is empty* is never empty. [All the tables](README.md).

## core.dim_customer

Each period in which the rep, the kind and the status of a customer stayed the same. [Query](../../src/shelfhouse/sql/core/dim_customer.sql).

- Key: `customer_key`
- Always true: `valid_from < valid_to`
- Always true: `is_current = (valid_to = '9999-12-31')`
- Reads: [staging.customers](staging.md#stagingcustomers), [staging.record_versions](staging.md#stagingrecord_versions)
- Read by: [audit.totals](audit.md#audittotals), [core.fct_sales](core.md#corefct_sales), [marts.customer_cohorts](marts.md#martscustomer_cohorts), [marts.portfolio](marts.md#martsportfolio)
- Rows chosen by: `staging.customers.customer_code`, `staging.customers.exported_on`, `staging.record_versions.code`, `staging.record_versions.first_seen_on`, `staging.record_versions.register`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `customer_key` | varchar | Customer and first day of the version, such as `C00042@2025-03-04`. `walk-in` is a sale without a customer, and `unregistered` a code that is not in the register. |  | `staging.record_versions.code`, `staging.record_versions.valid_from` |
| `customer_code` | varchar | Code of the customer, always written as `C00042`. | `customer_key in ('walk-in', 'unregistered')` | copy of `staging.record_versions.code` |
| `customer_name` | varchar | Name of the customer. A correction changes it in all the versions. |  | copy of `staging.customers.customer_name` |
| `kind` | varchar | Kind of business, always with the same spelling. |  | copy of `staging.customers.kind` |
| `rep_key` | varchar | Rep who visits the customer. Always in `core.dim_rep.rep_key`. |  | copy of `staging.customers.rep_code` |
| `status` | varchar | If the company still sells to the customer. One of `active`, `inactive`, `unknown`. |  | copy of `staging.customers.status` |
| `customer_since` | date | Day on which the customer started to buy. | `customer_key in ('walk-in', 'unregistered')` | copy of `staging.customers.customer_since` |
| `valid_from` | date | First day of the version. |  | copy of `staging.record_versions.valid_from` |
| `valid_to` | date | First day after the version. The last version ends on 9999-12-31. |  | copy of `staging.record_versions.valid_to` |
| `is_current` | boolean | This is the version of today. |  | `staging.record_versions.valid_to` |

## core.dim_date

Each day of the years with sales or targets. [Query](../../src/shelfhouse/sql/core/dim_date.sql).

- Key: `day`
- Reads: [core.fct_sales](core.md#corefct_sales), [core.fct_targets](core.md#corefct_targets), [staging.register_files](staging.md#stagingregister_files)
- Read by: [marts.months](marts.md#martsmonths)
- Rows chosen by: `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `day` | date | The day. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `year` | bigint | Year. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `quarter` | bigint | Quarter, from 1 to 4. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `month` | date | Month, by its first day. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `month_name` | varchar | Name of the month. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `weekday` | bigint | Day of the week, from 1 on Monday to 7 on Sunday. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `weekday_name` | varchar | Name of the day of the week. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `is_weekend` | boolean | Saturday or Sunday. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `is_holiday` | boolean | 1 January or 25 December, when nothing is sold. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `is_working_day` | boolean | Not a weekend and not a holiday. Orders are only invoiced on these days. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |
| `is_loaded` | boolean | The day is between the first and the last one in the files. |  | `core.fct_sales.sold_on`, `core.fct_targets.month`, `staging.register_files.exported_on` |

## core.dim_product

Each period in which the list price of a product stayed the same. [Query](../../src/shelfhouse/sql/core/dim_product.sql).

- Key: `product_key`
- Always true: `valid_from < valid_to`
- Always true: `is_current = (valid_to = '9999-12-31')`
- Reads: [staging.products](staging.md#stagingproducts), [staging.record_versions](staging.md#stagingrecord_versions)
- Read by: [audit.totals](audit.md#audittotals), [core.fct_sales](core.md#corefct_sales), [marts.product_classes](marts.md#martsproduct_classes)
- Rows chosen by: `staging.products.exported_on`, `staging.products.product_code`, `staging.record_versions.code`, `staging.record_versions.first_seen_on`, `staging.record_versions.register`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `product_key` | varchar | Product and first day of the version, such as `010001@2025-03-01`. `unregistered` is a code that is not in the register. |  | `staging.record_versions.code`, `staging.record_versions.valid_from` |
| `product_code` | varchar | Code of the product, with six digits. | `product_key = 'unregistered'` | copy of `staging.record_versions.code` |
| `product_name` | varchar | Name of the product. A correction changes it in all the versions. |  | copy of `staging.products.product_name` |
| `category` | varchar | Category of the product, always with the same spelling. |  | copy of `staging.products.category` |
| `list_price` | decimal(12,2) | Price of a unit without discounts. | `product_key = 'unregistered'` | copy of `staging.products.list_price` |
| `valid_from` | date | First day of the version. |  | copy of `staging.record_versions.valid_from` |
| `valid_to` | date | First day after the version. The last version ends on 9999-12-31. |  | copy of `staging.record_versions.valid_to` |
| `is_current` | boolean | This is the version of today. |  | `staging.record_versions.valid_to` |

## core.dim_rep

Each sales rep as they are now, and a row for what the stores sell without one. [Query](../../src/shelfhouse/sql/core/dim_rep.sql).

- Key: `rep_key`
- Reads: [staging.reps](staging.md#stagingreps)
- Read by: [marts.rep_coverage](marts.md#martsrep_coverage), [marts.rep_results](marts.md#martsrep_results)
- Rows chosen by: `staging.reps.exported_on`, `staging.reps.rep_code`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `rep_key` | varchar | Code of the rep. |  | copy of `staging.reps.rep_code` |
| `rep_name` | varchar | Name of the rep. |  | copy of `staging.reps.rep_name` |
| `store_key` | varchar | Store where the rep works. Always in `core.dim_store.store_key`. | `rep_key = 'no-rep'` | copy of `staging.reps.store_code` |

## core.dim_store

Each store, as it is now. [Query](../../src/shelfhouse/sql/core/dim_store.sql).

- Key: `store_key`
- Reads: [staging.stores](staging.md#stagingstores)
- Rows chosen by: `staging.stores.exported_on`, `staging.stores.store_code`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `store_key` | varchar | Code of the store. |  | copy of `staging.stores.store_code` |
| `town` | varchar | Town of the store. |  | copy of `staging.stores.town` |
| `region` | varchar | Region of the store, always with the same spelling. |  | copy of `staging.stores.region` |
| `open_on_sundays` | boolean | If the store opens on Sundays. |  | copy of `staging.stores.open_on_sundays` |

## core.fct_sales

Each line sold, in a till or in an invoiced order. [Query](../../src/shelfhouse/sql/core/fct_sales.sql).

- Key: `channel`, `document`, `line`
- Always true: `quantity * unit_price - discount = total`
- Always true: `(rep_key = 'no-rep') = (channel = 'till')`
- Always true: `(customer_key = 'walk-in') = (customer_code is null and channel = 'till')`
- Reads: [core.dim_customer](core.md#coredim_customer), [core.dim_product](core.md#coredim_product), [staging.order_lines](staging.md#stagingorder_lines), [staging.till_lines](staging.md#stagingtill_lines)
- Read by: [audit.movements](audit.md#auditmovements), [audit.totals](audit.md#audittotals), [core.dim_date](core.md#coredim_date), [core.findings](core.md#corefindings), [marts.customer_purchases](marts.md#martscustomer_purchases), [marts.product_classes](marts.md#martsproduct_classes), [marts.rep_results](marts.md#martsrep_results)
- Rows chosen by: `core.dim_customer.customer_code`, `core.dim_customer.valid_from`, `core.dim_customer.valid_to`, `core.dim_product.product_code`, `core.dim_product.valid_from`, `core.dim_product.valid_to`, `staging.order_lines.customer_code`, `staging.order_lines.outcome`, `staging.order_lines.product_code`, `staging.order_lines.sold_on`, `staging.till_lines.customer_code`, `staging.till_lines.outcome`, `staging.till_lines.product_code`, `staging.till_lines.sold_on`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `channel` | varchar | Where it was sold. One of `till`, `order`. |  |  |
| `document` | varchar | Receipt (store, day, till and number) or number of the order. |  | copy of `staging.order_lines.document`, copy of `staging.till_lines.document` |
| `line` | integer | Number of the line in the document. |  | copy of `staging.order_lines.line`, copy of `staging.till_lines.line` |
| `sold_on` | date | Day of the sale, in the time of the company. Always in `core.dim_date.day`. |  | copy of `staging.order_lines.sold_on`, copy of `staging.till_lines.sold_on` |
| `sold_at` | timestamp | Day and time of the sale. | `list_contains(flags, 'wrong_clock')` | copy of `staging.order_lines.sold_at`, copy of `staging.till_lines.sold_at` |
| `store_key` | varchar | Store that sold it or that sends the goods. Always in `core.dim_store.store_key`. |  | copy of `staging.order_lines.store_code`, copy of `staging.till_lines.store_code` |
| `rep_key` | varchar | Rep who took the order, or `no-rep` in a till. Always in `core.dim_rep.rep_key`. |  | `staging.order_lines.rep_code` |
| `customer_key` | varchar | Version of the customer on the day of the sale, or `walk-in` or `unregistered`. Always in `core.dim_customer.customer_key`. |  | `core.dim_customer.customer_key`, `staging.order_lines.customer_code`, `staging.till_lines.customer_code` |
| `product_key` | varchar | Version of the product on the day of the sale, or `unregistered`. Always in `core.dim_product.product_key`. |  | `core.dim_product.product_key` |
| `customer_code` | varchar | Customer who bought, always written as `C00042`. | Nobody said who the customer is. | copy of `staging.order_lines.customer_code`, copy of `staging.till_lines.customer_code` |
| `product_code` | varchar | Product, with six digits. |  | copy of `staging.order_lines.product_code`, copy of `staging.till_lines.product_code` |
| `quantity` | integer | Units, negative in a return. |  | copy of `staging.order_lines.quantity`, copy of `staging.till_lines.quantity` |
| `unit_price` | decimal(12,2) | Price of a unit, before the discount. |  | copy of `staging.order_lines.unit_price`, copy of `staging.till_lines.unit_price` |
| `discount` | decimal(12,2) | Discount on the whole line. |  | copy of `staging.order_lines.discount`, copy of `staging.till_lines.discount` |
| `total` | decimal(12,2) | Amount paid for the line. |  | copy of `staging.order_lines.total`, copy of `staging.till_lines.total` |
| `flags` | varchar[] | What was wrong in the line and was repaired, or is not in the registers. Any of `month_first_date`, `wrong_clock`, `lost_zeros`, `missing_quantity`, `price_without_decimals`, `customer_code_format`, `decimal_comma`, `unknown_product`, `unknown_customer`. |  | `core.dim_customer.customer_key`, `core.dim_product.product_key`, `staging.order_lines.customer_code`, `staging.order_lines.flags`, `staging.till_lines.customer_code`, `staging.till_lines.flags` |
| `file` | varchar | Name of the file. |  | copy of `staging.order_lines.file`, copy of `staging.till_lines.file` |
| `load_unit` | varchar | Store and day, or number of the order. All their lines are replaced together. |  | copy of `staging.order_lines.load_unit`, copy of `staging.till_lines.load_unit` |

## core.fct_targets

Each target that counts: the one in the last sheet sent before the month ended. [Query](../../src/shelfhouse/sql/core/fct_targets.sql).

- Key: `rep_key`, `month`
- Always true: `sent_on <= last_day(month)`
- Reads: [staging.target_cells](staging.md#stagingtarget_cells)
- Read by: [audit.movements](audit.md#auditmovements), [core.dim_date](core.md#coredim_date), [core.findings](core.md#corefindings), [marts.rep_results](marts.md#martsrep_results)
- Rows chosen by: `staging.target_cells.month`, `staging.target_cells.outcome`, `staging.target_cells.rep_code`, `staging.target_cells.sent_on`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `rep_key` | varchar | Code of the rep. Always in `core.dim_rep.rep_key`. |  | copy of `staging.target_cells.rep_code` |
| `month` | date | Month of the target, by its first day. Always in `core.dim_date.day`. |  | copy of `staging.target_cells.month` |
| `target` | decimal(14,2) | Amount to sell in the month. |  | copy of `staging.target_cells.amount` |
| `sent_on` | date | Day on which the sheet was sent, from the name of the file. |  | copy of `staging.target_cells.sent_on` |
| `file` | varchar | Name of the file. |  | copy of `staging.target_cells.file` |

## core.findings

Each defect that was recognized, repaired or not. [Query](../../src/shelfhouse/sql/core/findings.sql).

- Key: `finding`, `outcome`, `file`, `document`, `line`
- Reads: [core.fct_sales](core.md#corefct_sales), [core.fct_targets](core.md#corefct_targets), [core.rejected_lines](core.md#corerejected_lines), [staging.order_events](staging.md#stagingorder_events), [staging.record_versions](staging.md#stagingrecord_versions), [staging.register_files](staging.md#stagingregister_files), [staging.target_cells](staging.md#stagingtarget_cells), [staging.till_files](staging.md#stagingtill_files), [staging.till_lines](staging.md#stagingtill_lines)
- Rows chosen by: `core.fct_sales.document`, `core.fct_sales.file`, `core.fct_sales.flags`, `core.fct_sales.line`, `core.fct_targets.month`, `core.fct_targets.rep_key`, `core.fct_targets.target`, `core.rejected_lines.document`, `core.rejected_lines.file`, `core.rejected_lines.line`, `core.rejected_lines.rejected_for`, `staging.order_events.event_flag`, `staging.order_events.event_id`, `staging.order_events.file`, `staging.order_events.outcome`, `staging.record_versions.code`, `staging.record_versions.first_seen_on`, `staging.record_versions.is_late`, `staging.record_versions.register`, `staging.register_files.exported_on`, `staging.register_files.file`, `staging.register_files.is_complete`, `staging.register_files.register`, `staging.target_cells.amount`, `staging.target_cells.file`, `staging.target_cells.month`, `staging.target_cells.outcome`, `staging.target_cells.rep_code`, `staging.target_cells.was_in_thousands`, `staging.till_files.file`, `staging.till_files.is_complete`, `staging.till_files.is_current`, `staging.till_lines.document`, `staging.till_lines.file`, `staging.till_lines.line`, `staging.till_lines.outcome`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `finding` | varchar | Kind of defect. They are described in [deliveries.md](../deliveries.md#defects). One of `conflicting_copies`, `customer_code_format`, `cut_file`, `cut_register`, `decimal_comma`, `late_event`, `late_registration`, `late_target`, `lost_zeros`, `missing_date`, `missing_number`, `missing_product`, `missing_quantity`, `month_first_date`, `price_without_decimals`, `repeated_event`, `repeated_file`, `repeated_line`, `target_in_thousands`, `training_receipt`, `unknown_customer`, `unknown_product`, `unknown_status`, `unreadable_amounts`, `unreadable_receipt`, `wrong_clock`, `wrong_total`. |  | `core.fct_sales.flags`, copy of `core.rejected_lines.rejected_for`, copy of `staging.order_events.event_flag`, `staging.till_files.is_complete`, `staging.till_lines.outcome` |
| `outcome` | varchar | What became of the line, event, target or file with the defect. One of `backdated`, `cancelled`, `ignored`, `incomplete`, `open`, `rejected`, `repeated`, `sale`, `superseded`, `target`, `too_late`, `training`. |  | copy of `staging.order_events.outcome`, copy of `staging.target_cells.outcome`, `staging.till_files.is_current`, copy of `staging.till_lines.outcome` |
| `file` | varchar | Name of the file. |  | copy of `core.fct_sales.file`, copy of `core.rejected_lines.file`, copy of `staging.order_events.file`, copy of `staging.register_files.file`, copy of `staging.target_cells.file`, copy of `staging.till_files.file`, copy of `staging.till_lines.file` |
| `document` | varchar | Receipt, order, event, customer, or rep and month. | The defect is in the whole file, or the document could not be read. | copy of `core.fct_sales.document`, copy of `core.rejected_lines.document`, copy of `staging.order_events.event_id`, copy of `staging.record_versions.code`, `staging.target_cells.month`, `staging.target_cells.rep_code`, copy of `staging.till_lines.document` |
| `line` | integer | Number of the line in the document. | The defect is not in a line. | copy of `core.fct_sales.line`, copy of `core.rejected_lines.line`, copy of `staging.till_lines.line` |

## core.rejected_lines

Each line or target that was refused, because nothing in the files proves its values. [Query](../../src/shelfhouse/sql/core/rejected_lines.sql).

- Key: `channel`, `file`, `row_number`, `document`, `line`
- Reads: [staging.order_lines](staging.md#stagingorder_lines), [staging.target_cells](staging.md#stagingtarget_cells), [staging.till_lines](staging.md#stagingtill_lines)
- Read by: [core.findings](core.md#corefindings)
- Rows chosen by: `staging.order_lines.outcome`, `staging.target_cells.outcome`, `staging.till_lines.outcome`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `channel` | varchar | Where it came from. One of `till`, `order`, `target`. |  |  |
| `file` | varchar | Name of the file. |  | copy of `staging.order_lines.file`, copy of `staging.target_cells.file`, copy of `staging.till_lines.file` |
| `row_number` | bigint | Number of the line in the file. |  | copy of `staging.order_lines.row_number`, copy of `staging.target_cells.row_number`, copy of `staging.till_lines.row_number` |
| `document` | varchar | Receipt, number of the order, or rep and month of the target. | The app did not send the number of the order. | copy of `staging.order_lines.document`, `staging.target_cells.month`, `staging.target_cells.rep_code`, copy of `staging.till_lines.document` |
| `line` | integer | Number of the line in the document. | It could not be read, or it is a target. | copy of `staging.order_lines.line`, copy of `staging.till_lines.line` |
| `rejected_for` | varchar | Why it was refused. One of `conflicting_copies`, `unreadable_amounts`, `unreadable_receipt`, `wrong_total`, `missing_product`, `missing_number`, `unknown_status`, `missing_date`. |  | copy of `staging.order_lines.rejected_for`, copy of `staging.target_cells.rejected_for`, copy of `staging.till_lines.rejected_for` |
| `written` | varchar | What was in the file. | It is an order, and the event is in `raw.order_events`, or a target without an amount. | copy of `staging.target_cells.written`, copy of `staging.till_lines.written` |
| `load_unit` | varchar | Store and day, number of the order or target sheet. |  | copy of `staging.order_lines.load_unit`, copy of `staging.target_cells.load_unit`, copy of `staging.till_lines.load_unit` |
