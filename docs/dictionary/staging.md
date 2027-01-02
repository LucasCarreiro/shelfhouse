# staging

The same rows with types, repaired when something proves the right value, and with one outcome for each. A column without a text in *When it is empty* is never empty. [All the tables](README.md).

## staging.customers

Each customer in each complete register. [Query](../../src/shelfhouse/sql/staging/customers.sql).

- Key: `exported_on`, `customer_code`
- Reads: [raw.customers](raw.md#rawcustomers), [staging.register_files](staging.md#stagingregister_files)
- Read by: [core.dim_customer](core.md#coredim_customer), [staging.record_versions](staging.md#stagingrecord_versions)
- Rows chosen by: `raw.customers.code`, `raw.customers.file`, `raw.customers.row_number`, `staging.register_files.file`, `staging.register_files.is_complete`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  | copy of `raw.customers.load_unit` |
| `exported_on` | date | Night of the register, from the name of the file. |  | copy of `staging.register_files.exported_on` |
| `customer_code` | varchar | Code of the customer, always written as `C00042`. |  | `raw.customers.code` |
| `customer_name` | varchar | Name of the customer. |  | `raw.customers.name` |
| `kind` | varchar | Kind of business, always with the same spelling. |  | `raw.customers.kind` |
| `rep_code` | varchar | Rep who visits the customer. |  | `raw.customers.rep` |
| `status` | varchar | If the company still sells to the customer. One of `active`, `inactive`. |  | `raw.customers.status` |
| `customer_since` | date | Day on which the customer started to buy. |  | copy of `raw.customers.since` |
| `changed_on` | date | Day on which someone last saved the record, with or without a change. |  | copy of `raw.customers.changed_on` |

## staging.order_events

Each event of an order, and whether it is the last version of the order. [Query](../../src/shelfhouse/sql/staging/order_events.sql).

- Key: `file`, `row_number`
- Reads: [raw.order_events](raw.md#raworder_events)
- Read by: [core.findings](core.md#corefindings), [staging.order_lines](staging.md#stagingorder_lines)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `load_unit` | varchar | Number of the order, which is built again when one of its events arrives. An event without a number has the name of the file. |  | copy of `raw.order_events.load_unit` |
| `file` | varchar | Name of the file. |  | copy of `raw.order_events.file` |
| `row_number` | bigint | Number of the line in the file. |  | copy of `raw.order_events.row_number` |
| `delivered_on` | date | Day of the file in which the event arrived. |  | `raw.order_events.file` |
| `event_id` | varchar | Number that the app gave to the event. | The app did not send it. | `raw.order_events.event` |
| `sent_at` | timestamp | When the app sent the event, in the time of the company. | The app did not send it. | `raw.order_events.event` |
| `status` | varchar | State of the order: `placed`, `invoiced` or `cancelled`. Any other is rejected. | The app did not send it. | `raw.order_events.event` |
| `order_number` | varchar | Number of the order. | The app did not send it. | `raw.order_events.event` |
| `placed_at` | timestamp | When the customer ordered, in the time of the company. | The app did not send it. | `raw.order_events.event` |
| `invoiced_at` | timestamp | When the order was invoiced, in the time of the company. | The order is not invoiced. | `raw.order_events.event` |
| `written_customer` | varchar | Code of the customer as it was typed. | The app did not send it. | `raw.order_events.event` |
| `rep_code` | varchar | Rep who took the order. | The app did not send it. | `raw.order_events.event` |
| `store_code` | varchar | Store that sends the goods. | The app did not send it. | `raw.order_events.event` |
| `lines` | json | The products of the order, in JSON. | The app did not send them. | `raw.order_events.event` |
| `outcome` | varchar | What became of the event. Only the last version of an order can be a `sale`. One of `sale`, `open`, `cancelled`, `superseded`, `repeated`, `rejected`. |  | `raw.order_events.event`, `raw.order_events.file`, `raw.order_events.load_unit`, `raw.order_events.row_number` |
| `event_flag` | varchar | What was wrong with the delivery of the event. One of `repeated_event`, `late_event`. | Nothing was wrong. | `raw.order_events.event`, `raw.order_events.file`, `raw.order_events.load_unit`, `raw.order_events.row_number` |

## staging.order_lines

Each product of each event of an order, and what became of it. [Query](../../src/shelfhouse/sql/staging/order_lines.sql).

- Key: `file`, `row_number`, `line`
- Reads: [staging.order_events](staging.md#stagingorder_events)
- Read by: [audit.movements](audit.md#auditmovements), [core.fct_sales](core.md#corefct_sales), [core.rejected_lines](core.md#corerejected_lines)
- Rows chosen by: `staging.order_events.lines`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  | copy of `staging.order_events.file` |
| `row_number` | bigint | Number of the line in the file. |  | copy of `staging.order_events.row_number` |
| `document` | varchar | Number of the order. | The app did not send the number of the order. | copy of `staging.order_events.order_number` |
| `line` | integer | Number of the line in the order. | The app did not send it. | `staging.order_events.lines` |
| `store_code` | varchar | Store that sends the goods. | The app did not send it. | copy of `staging.order_events.store_code` |
| `rep_code` | varchar | Rep who took the order. | The app did not send it. | copy of `staging.order_events.rep_code` |
| `sold_on` | date | Day of the invoice, in the time of the company. | The order is not invoiced. | copy of `staging.order_events.invoiced_at` |
| `sold_at` | timestamp | When the order was invoiced, in the time of the company. | The order is not invoiced. | copy of `staging.order_events.invoiced_at` |
| `product_code` | varchar | Product, with six digits. | The app did not send it. | `staging.order_events.lines` |
| `customer_code` | varchar | Customer who bought, always written as `C00042`. | The app did not send it. | `staging.order_events.written_customer` |
| `quantity` | integer | Units, negative in a return. | The app did not send it. | `staging.order_events.lines` |
| `unit_price` | decimal(12,2) | Price of a unit, before the discount. | It could not be read. | `staging.order_events.lines` |
| `discount` | decimal(12,2) | Discount on the whole line. | It could not be read. | `staging.order_events.lines` |
| `total` | decimal(12,2) | Amount of the line: quantity times price, without the discount. | One of the values could not be read. | `staging.order_events.lines` |
| `outcome` | varchar | What became of the line. Only `sale` goes to the sales. One of `sale`, `open`, `cancelled`, `superseded`, `repeated`, `rejected`. |  | `staging.order_events.invoiced_at`, `staging.order_events.lines`, `staging.order_events.order_number`, `staging.order_events.outcome` |
| `rejected_for` | varchar | Why the line was refused. One of `missing_number`, `unknown_status`, `unreadable_amounts`, `missing_product`, `missing_date`. | `outcome <> 'rejected'` | `staging.order_events.invoiced_at`, `staging.order_events.lines`, `staging.order_events.order_number`, `staging.order_events.outcome` |
| `flags` | varchar[] | What was wrong in the line and could be repaired. Any of `decimal_comma`, `customer_code_format`. |  | `staging.order_events.lines`, `staging.order_events.written_customer` |
| `load_unit` | varchar | Number of the order, which is built again when one of its events arrives. An event without a number has the name of the file. |  | copy of `staging.order_events.load_unit` |

## staging.products

Each product in each complete register. [Query](../../src/shelfhouse/sql/staging/products.sql).

- Key: `exported_on`, `product_code`
- Reads: [raw.products](raw.md#rawproducts), [staging.register_files](staging.md#stagingregister_files)
- Read by: [core.dim_product](core.md#coredim_product), [staging.record_versions](staging.md#stagingrecord_versions)
- Rows chosen by: `raw.products.code`, `raw.products.file`, `raw.products.row_number`, `staging.register_files.file`, `staging.register_files.is_complete`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  | copy of `raw.products.load_unit` |
| `exported_on` | date | Night of the register, from the name of the file. |  | copy of `staging.register_files.exported_on` |
| `product_code` | varchar | Code of the product, with six digits. |  | `raw.products.code` |
| `product_name` | varchar | Name of the product. |  | `raw.products.name` |
| `category` | varchar | Category of the product, always with the same spelling. |  | `raw.products.category` |
| `list_price` | decimal(12,2) | Price of a unit without discounts. |  | copy of `raw.products.list_price` |
| `changed_on` | date | Day on which someone last saved the record, with or without a change. |  | copy of `raw.products.changed_on` |

## staging.record_versions

Each period in which nothing that matters changed in the record of a customer or a product. [Query](../../src/shelfhouse/sql/staging/record_versions.sql).

- Key: `register`, `code`, `valid_from`
- Always true: `valid_from < valid_to`
- Reads: [staging.customers](staging.md#stagingcustomers), [staging.products](staging.md#stagingproducts), [staging.register_files](staging.md#stagingregister_files)
- Read by: [core.dim_customer](core.md#coredim_customer), [core.dim_product](core.md#coredim_product), [core.findings](core.md#corefindings)
- Rows chosen by: `staging.customers.customer_code`, `staging.customers.exported_on`, `staging.customers.kind`, `staging.customers.rep_code`, `staging.customers.status`, `staging.products.exported_on`, `staging.products.list_price`, `staging.products.product_code`, `staging.register_files.exported_on`, `staging.register_files.is_complete`, `staging.register_files.register`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `register` | varchar | Register of the record. One of `customers`, `products`. |  |  |
| `code` | varchar | Customer or product. |  | copy of `staging.customers.customer_code`, copy of `staging.products.product_code` |
| `first_seen_on` | date | Night of the first register with this version. |  | copy of `staging.customers.exported_on`, copy of `staging.products.exported_on` |
| `valid_from` | date | First day of the version. |  | `staging.customers.changed_on`, `staging.customers.customer_code`, `staging.customers.customer_since`, `staging.customers.exported_on`, `staging.products.changed_on`, `staging.products.exported_on`, `staging.products.product_code`, `staging.register_files.exported_on`, `staging.register_files.register` |
| `valid_to` | date | First day after the version. The last version ends on 9999-12-31. |  | `staging.customers.changed_on`, `staging.customers.customer_code`, `staging.customers.customer_since`, `staging.customers.exported_on`, `staging.products.changed_on`, `staging.products.exported_on`, `staging.products.product_code`, `staging.register_files.exported_on`, `staging.register_files.register` |
| `is_late` | boolean | The record came after the day from which it says it is valid. |  | `staging.customers.changed_on`, `staging.customers.customer_code`, `staging.customers.customer_since`, `staging.customers.exported_on`, `staging.products.changed_on`, `staging.products.exported_on`, `staging.products.product_code`, `staging.register_files.exported_on`, `staging.register_files.register` |

## staging.register_files

Each register that the ERP sent, and whether it is complete. [Query](../../src/shelfhouse/sql/staging/register_files.sql).

- Key: `file`
- Reads: [raw.customers](raw.md#rawcustomers), [raw.files](raw.md#rawfiles), [raw.products](raw.md#rawproducts), [raw.reps](raw.md#rawreps), [raw.stores](raw.md#rawstores)
- Read by: [audit.totals](audit.md#audittotals), [core.dim_date](core.md#coredim_date), [core.findings](core.md#corefindings), [staging.customers](staging.md#stagingcustomers), [staging.products](staging.md#stagingproducts), [staging.record_versions](staging.md#stagingrecord_versions), [staging.reps](staging.md#stagingreps), [staging.stores](staging.md#stagingstores)
- Rows chosen by: `raw.customers.file`, `raw.files.feed`, `raw.files.file`, `raw.products.file`, `raw.reps.file`, `raw.stores.file`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  | copy of `raw.files.load_unit` |
| `file` | varchar | Name of the file. |  | copy of `raw.files.file` |
| `register` | varchar | Which of the registers of the ERP it is. One of `stores`, `products`, `reps`, `customers`. |  | copy of `raw.files.feed` |
| `exported_on` | date | Night of the register, from the name of the file. |  | `raw.files.file` |
| `rows_received` | bigint | Records in the file. |  | `raw.customers.code`, `raw.customers.row_number`, `raw.products.code`, `raw.products.row_number`, `raw.reps.code`, `raw.reps.row_number`, `raw.stores.code`, `raw.stores.row_number` |
| `rows_announced` | integer | Number of records in the last row. | The file ends before the last row. | `raw.customers.code`, `raw.customers.name`, `raw.products.code`, `raw.products.name`, `raw.reps.code`, `raw.reps.name`, `raw.stores.code`, `raw.stores.town` |
| `is_complete` | boolean | The last row is there, and the file has the number of records it says. The others are ignored. |  | `raw.customers.code`, `raw.customers.name`, `raw.customers.row_number`, `raw.products.code`, `raw.products.name`, `raw.products.row_number`, `raw.reps.code`, `raw.reps.name`, `raw.reps.row_number`, `raw.stores.code`, `raw.stores.row_number`, `raw.stores.town` |

## staging.reps

Each sales rep in each complete register. [Query](../../src/shelfhouse/sql/staging/reps.sql).

- Key: `exported_on`, `rep_code`
- Reads: [raw.reps](raw.md#rawreps), [staging.register_files](staging.md#stagingregister_files)
- Read by: [core.dim_rep](core.md#coredim_rep)
- Rows chosen by: `raw.reps.code`, `raw.reps.file`, `raw.reps.row_number`, `staging.register_files.file`, `staging.register_files.is_complete`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  | copy of `raw.reps.load_unit` |
| `exported_on` | date | Night of the register, from the name of the file. |  | copy of `staging.register_files.exported_on` |
| `rep_code` | varchar | Code of the rep. |  | `raw.reps.code` |
| `rep_name` | varchar | Name of the rep. |  | `raw.reps.name` |
| `store_code` | varchar | Store where the rep works. |  | `raw.reps.store` |

## staging.stores

Each store in each complete register. [Query](../../src/shelfhouse/sql/staging/stores.sql).

- Key: `exported_on`, `store_code`
- Reads: [raw.stores](raw.md#rawstores), [staging.register_files](staging.md#stagingregister_files)
- Read by: [core.dim_store](core.md#coredim_store)
- Rows chosen by: `raw.stores.code`, `raw.stores.file`, `raw.stores.row_number`, `staging.register_files.file`, `staging.register_files.is_complete`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  | copy of `raw.stores.load_unit` |
| `exported_on` | date | Night of the register, from the name of the file. |  | copy of `staging.register_files.exported_on` |
| `store_code` | varchar | Code of the store. |  | `raw.stores.code` |
| `town` | varchar | Town of the store. |  | `raw.stores.town` |
| `region` | varchar | Region of the store, always with the same spelling. |  | `raw.stores.region` |
| `open_on_sundays` | boolean | If the store opens on Sundays. |  | copy of `raw.stores.open_on_sundays` |

## staging.target_cells

Each target in each sheet, one for a rep and a month, and whether it can be used. [Query](../../src/shelfhouse/sql/staging/target_cells.sql).

- Key: `file`, `rep_code`, `month`
- Reads: [raw.targets](raw.md#rawtargets)
- Read by: [audit.movements](audit.md#auditmovements), [core.fct_targets](core.md#corefct_targets), [core.findings](core.md#corefindings), [core.rejected_lines](core.md#corerejected_lines)
- Rows chosen by: `raw.targets.file`, `raw.targets.first_month`, `raw.targets.rep`, `raw.targets.row_number`, `raw.targets.second_month`, `raw.targets.third_month`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  | copy of `raw.targets.file` |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  | copy of `raw.targets.row_number` |
| `rep_code` | varchar | Code of the rep. Always in `core.dim_rep.rep_key`. |  | `raw.targets.rep` |
| `month` | date | Month of the target, by its first day. |  | `raw.targets.first_month`, `raw.targets.second_month`, `raw.targets.third_month` |
| `sent_on` | date | Day on which the sheet was sent, from the name of the file. |  | `raw.targets.file` |
| `written` | varchar | The target as it was in the sheet. |  | `raw.targets.first_month`, `raw.targets.second_month`, `raw.targets.third_month` |
| `amount` | decimal(14,2) | The target, repaired if it was in thousands. | It could not be read. | `raw.targets.file`, `raw.targets.first_month`, `raw.targets.rep`, `raw.targets.second_month`, `raw.targets.third_month` |
| `outcome` | varchar | If the target can be used. One that was sent after the end of its month is `too_late`. One of `target`, `too_late`, `rejected`. |  | `raw.targets.file`, `raw.targets.first_month`, `raw.targets.rep`, `raw.targets.second_month`, `raw.targets.third_month` |
| `rejected_for` | varchar | Why the target was refused. One of `unreadable_amounts`, `wrong_total`. | `outcome <> 'rejected'` | `raw.targets.file`, `raw.targets.first_month`, `raw.targets.rep`, `raw.targets.second_month`, `raw.targets.third_month` |
| `was_in_thousands` | boolean | The target was written in thousands, and the total of the month proves it. |  | `raw.targets.file`, `raw.targets.first_month`, `raw.targets.rep`, `raw.targets.second_month`, `raw.targets.third_month` |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  | copy of `raw.targets.load_unit` |

## staging.till_files

Each till file, and whether it is the one that counts for its store and day. [Query](../../src/shelfhouse/sql/staging/till_files.sql).

- Key: `file`
- Reads: [raw.files](raw.md#rawfiles), [raw.till_rows](raw.md#rawtill_rows)
- Read by: [audit.totals](audit.md#audittotals), [core.findings](core.md#corefindings), [staging.till_lines](staging.md#stagingtill_lines)
- Rows chosen by: `raw.files.feed`, `raw.files.file`, `raw.till_rows.file`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `load_unit` | varchar | Store and day of the file. |  | copy of `raw.files.load_unit` |
| `file` | varchar | Name of the file. |  | copy of `raw.files.file` |
| `store_code` | varchar | Store, from the name of the file. |  | `raw.files.file` |
| `business_date` | date | Day of the sales, from the name of the file. |  | `raw.files.file` |
| `delivery` | integer | 1 in the first file of a store and day, 2 when it was sent again, and so on. |  | `raw.files.file` |
| `lines_received` | bigint | Lines in the file, without the training receipts. Copies of a line count once. |  | `raw.till_rows.cashier`, `raw.till_rows.line`, `raw.till_rows.receipt`, `raw.till_rows.record`, `raw.till_rows.till` |
| `lines_announced` | integer | Number of lines in the last row. | The file ends before the last row. | `raw.till_rows.quantity`, `raw.till_rows.record` |
| `total_announced` | decimal(12,2) | Sum of the day in the last row. | The file ends before the last row, or inside it. | `raw.till_rows.record`, `raw.till_rows.total` |
| `is_complete` | boolean | The last row is there, and the file has the number of lines it says. |  | `raw.till_rows.cashier`, `raw.till_rows.line`, `raw.till_rows.quantity`, `raw.till_rows.receipt`, `raw.till_rows.record`, `raw.till_rows.till`, `raw.till_rows.total` |
| `is_current` | boolean | This is the file that counts: the last complete one of the store and day, or the last one if none is complete. |  | `raw.files.file`, `raw.till_rows.cashier`, `raw.till_rows.line`, `raw.till_rows.quantity`, `raw.till_rows.receipt`, `raw.till_rows.record`, `raw.till_rows.till`, `raw.till_rows.total` |

## staging.till_lines

Each line of a receipt that was delivered, with its values repaired and what became of it. [Query](../../src/shelfhouse/sql/staging/till_lines.sql).

- Key: `file`, `row_number`
- Reads: [raw.till_rows](raw.md#rawtill_rows), [staging.till_files](staging.md#stagingtill_files)
- Read by: [audit.movements](audit.md#auditmovements), [core.fct_sales](core.md#corefct_sales), [core.findings](core.md#corefindings), [core.rejected_lines](core.md#corerejected_lines)
- Rows chosen by: `raw.till_rows.file`, `raw.till_rows.record`, `raw.till_rows.row_number`, `staging.till_files.file`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  | copy of `raw.till_rows.file` |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  | copy of `raw.till_rows.row_number` |
| `document` | varchar | Receipt: store, day, till and number. |  | `raw.till_rows.receipt`, `raw.till_rows.till`, `staging.till_files.business_date`, `staging.till_files.store_code` |
| `line` | integer | Number of the line in the receipt. | It could not be read. | copy of `raw.till_rows.line` |
| `store_code` | varchar | Store, from the name of the file. |  | copy of `staging.till_files.store_code` |
| `sold_on` | date | Day of the sale, which is the day of the file. |  | copy of `staging.till_files.business_date` |
| `sold_at` | timestamp | Day and time of the sale. | `list_contains(flags, 'wrong_clock')` | `raw.till_rows.sold_at`, `staging.till_files.business_date` |
| `product_code` | varchar | Product, with six digits. | It was not written. | `raw.till_rows.product` |
| `customer_code` | varchar | Customer who bought, always written as `C00042`. | Nobody typed a code. | `raw.till_rows.customer` |
| `quantity` | integer | Units, negative in a return. | It could not be read, and the other values do not prove it. | `raw.till_rows.discount`, `raw.till_rows.quantity`, `raw.till_rows.total`, `raw.till_rows.unit_price` |
| `unit_price` | decimal(12,2) | Price of a unit, before the discount. | It could not be read. | `raw.till_rows.discount`, `raw.till_rows.quantity`, `raw.till_rows.total`, `raw.till_rows.unit_price` |
| `discount` | decimal(12,2) | Discount on the whole line. | It could not be read. | `raw.till_rows.discount` |
| `total` | decimal(12,2) | Amount paid for the line. | It could not be read. | `raw.till_rows.total` |
| `outcome` | varchar | What became of the line. Only `sale` goes to the sales. One of `sale`, `superseded`, `training`, `repeated`, `rejected`. |  | `raw.till_rows.cashier`, `raw.till_rows.customer`, `raw.till_rows.discount`, `raw.till_rows.file`, `raw.till_rows.line`, `raw.till_rows.product`, `raw.till_rows.quantity`, `raw.till_rows.receipt`, `raw.till_rows.row_number`, `raw.till_rows.sold_at`, `raw.till_rows.till`, `raw.till_rows.total`, `raw.till_rows.unit_price`, `staging.till_files.is_current` |
| `rejected_for` | varchar | Why the line was refused. One of `conflicting_copies`, `unreadable_amounts`, `unreadable_receipt`, `wrong_total`, `missing_product`. | `outcome <> 'rejected'` | `raw.till_rows.cashier`, `raw.till_rows.customer`, `raw.till_rows.discount`, `raw.till_rows.file`, `raw.till_rows.line`, `raw.till_rows.product`, `raw.till_rows.quantity`, `raw.till_rows.receipt`, `raw.till_rows.row_number`, `raw.till_rows.sold_at`, `raw.till_rows.till`, `raw.till_rows.total`, `raw.till_rows.unit_price`, `staging.till_files.is_current` |
| `flags` | varchar[] | What was wrong in the line and could be repaired. Any of `month_first_date`, `wrong_clock`, `lost_zeros`, `missing_quantity`, `price_without_decimals`, `customer_code_format`. |  | `raw.till_rows.customer`, `raw.till_rows.discount`, `raw.till_rows.product`, `raw.till_rows.quantity`, `raw.till_rows.sold_at`, `raw.till_rows.total`, `raw.till_rows.unit_price`, `staging.till_files.business_date` |
| `written` | varchar | The fields of the line as they were in the file. |  | `raw.till_rows.customer`, `raw.till_rows.discount`, `raw.till_rows.product`, `raw.till_rows.quantity`, `raw.till_rows.sold_at`, `raw.till_rows.total`, `raw.till_rows.unit_price` |
| `load_unit` | varchar | Store and day. Everything about them is built again when one of their files arrives. |  | copy of `raw.till_rows.load_unit` |
