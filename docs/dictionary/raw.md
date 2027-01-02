# raw

Every row of every file, as text. Nothing is corrected and nothing is missing. A column without a text in *When it is empty* is never empty. [All the tables](README.md).

## raw.customers

Each row of the registers of customers, with the header and the total. [Query](../../src/shelfhouse/sql/raw/customers.sql).

- Key: `file`, `row_number`
- Files: `erp/*/customers_*.csv`
- Read by: [staging.customers](staging.md#stagingcustomers), [staging.register_files](staging.md#stagingregister_files)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  |  |
| `code` | varchar | Code of the customer. `TOTAL` in the last row. | Nothing is checked before `staging`. |  |
| `name` | varchar | Name of the customer. In the last row, the number of customers. | Nothing is checked before `staging`. |  |
| `kind` | varchar | Kind of business, typed by hand. | Nothing is checked before `staging`. |  |
| `rep` | varchar | Code of the rep who visits the customer. | Nothing is checked before `staging`. |  |
| `status` | varchar | `active` or `inactive`. | Nothing is checked before `staging`. |  |
| `since` | varchar | Day on which the customer started to buy. | Nothing is checked before `staging`. |  |
| `changed_on` | varchar | Day on which someone last saved the record, with or without a change. | Nothing is checked before `staging`. |  |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  |  |

## raw.files

Each file that was loaded. [Query](../../src/shelfhouse/sql/raw/files.sql).

- Key: `file`
- Read by: [staging.register_files](staging.md#stagingregister_files), [staging.till_files](staging.md#stagingtill_files)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `feed` | varchar | What the file brings. One of `stores`, `products`, `reps`, `customers`, `till_rows`, `order_events`, `targets`. |  |  |
| `digest` | varchar | SHA-256 of the content. Another one means that the file was written again. |  |  |
| `load_unit` | varchar | What is built again when the file arrives. An order file has none, because each of its events belongs to an order. | `feed = 'order_events'` |  |

## raw.order_events

Each event of the order files. [Query](../../src/shelfhouse/sql/raw/order_events.sql).

- Key: `file`, `row_number`
- Files: `orders/*.jsonl`
- Read by: [audit.movements](audit.md#auditmovements), [staging.order_events](staging.md#stagingorder_events)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `row_number` | bigint | Number of the line in the file. |  |  |
| `event` | json | The event in JSON, with the whole order as it was at that moment. |  |  |
| `load_unit` | varchar | Number of the order, which is built again when one of its events arrives. An event without a number has the name of the file. |  |  |

## raw.products

Each row of the registers of products, with the header and the total. [Query](../../src/shelfhouse/sql/raw/products.sql).

- Key: `file`, `row_number`
- Files: `erp/*/products_*.csv`
- Read by: [staging.products](staging.md#stagingproducts), [staging.register_files](staging.md#stagingregister_files)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  |  |
| `code` | varchar | Code of the product. `TOTAL` in the last row. | Nothing is checked before `staging`. |  |
| `name` | varchar | Name of the product. In the last row, the number of products. | Nothing is checked before `staging`. |  |
| `category` | varchar | Category, typed by hand. | Nothing is checked before `staging`. |  |
| `list_price` | varchar | Price of a unit without discounts. | Nothing is checked before `staging`. |  |
| `changed_on` | varchar | Day on which someone last saved the record, with or without a change. | Nothing is checked before `staging`. |  |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  |  |

## raw.reps

Each row of the registers of sales reps, with the header and the total. [Query](../../src/shelfhouse/sql/raw/reps.sql).

- Key: `file`, `row_number`
- Files: `erp/*/reps_*.csv`
- Read by: [staging.register_files](staging.md#stagingregister_files), [staging.reps](staging.md#stagingreps)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  |  |
| `code` | varchar | Code of the rep. `TOTAL` in the last row. | Nothing is checked before `staging`. |  |
| `name` | varchar | Name of the rep. In the last row, the number of reps. | Nothing is checked before `staging`. |  |
| `store` | varchar | Code of the store where the rep works. | Nothing is checked before `staging`. |  |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  |  |

## raw.stores

Each row of the registers of stores, with the header and the total. [Query](../../src/shelfhouse/sql/raw/stores.sql).

- Key: `file`, `row_number`
- Files: `erp/*/stores_*.csv`
- Read by: [staging.register_files](staging.md#stagingregister_files), [staging.stores](staging.md#stagingstores)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  |  |
| `code` | varchar | Code of the store. `TOTAL` in the last row. | Nothing is checked before `staging`. |  |
| `town` | varchar | Town of the store. In the last row, the number of stores. | Nothing is checked before `staging`. |  |
| `region` | varchar | Region, typed by hand. | Nothing is checked before `staging`. |  |
| `open_on_sundays` | varchar | `True` or `False`. | Nothing is checked before `staging`. |  |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  |  |

## raw.targets

Each row of the target sheets, with the header and the total. [Query](../../src/shelfhouse/sql/raw/targets.sql).

- Key: `file`, `row_number`
- Files: `targets/targets_*.csv`
- Read by: [audit.movements](audit.md#auditmovements), [staging.target_cells](staging.md#stagingtarget_cells)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  |  |
| `rep` | varchar | Code of the rep. `TOTAL` in the last row. | Nothing is checked before `staging`. |  |
| `name` | varchar | Name of the rep. | Nothing is checked before `staging`. |  |
| `first_month` | varchar | Target of the first month of the sheet. The month is in the header. | Nothing is checked before `staging`. |  |
| `second_month` | varchar | Target of the second month. | Nothing is checked before `staging`. |  |
| `third_month` | varchar | Target of the third month. | Nothing is checked before `staging`. |  |
| `load_unit` | varchar | Name of the file, which is replaced as a whole. |  |  |

## raw.till_rows

Each row of the till files, with the header. [Query](../../src/shelfhouse/sql/raw/till_rows.sql).

- Key: `file`, `row_number`
- Files: `tills/*/*.csv`
- Read by: [audit.movements](audit.md#auditmovements), [staging.till_files](staging.md#stagingtill_files), [staging.till_lines](staging.md#stagingtill_lines)

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `file` | varchar | Name of the file. |  |  |
| `row_number` | bigint | Number of the line in the file, as in a text editor. The header is 1. |  |  |
| `record` | varchar | `L` in a line of a receipt and `T` in the last row, which has the totals of the day. | Nothing is checked before `staging`. |  |
| `till` | varchar | Number of the till in the store. | Nothing is checked before `staging`. |  |
| `cashier` | varchar | Code of the cashier. `TRAIN` in training mode. | Nothing is checked before `staging`. |  |
| `receipt` | varchar | Number of the receipt. It starts again every day in every till. | Nothing is checked before `staging`. |  |
| `line` | varchar | Number of the line in the receipt. | Nothing is checked before `staging`. |  |
| `sold_at` | varchar | Day and time in the clock of the till. | Nothing is checked before `staging`. |  |
| `product` | varchar | Code of the product. A spreadsheet can take its first zeros away. | Nothing is checked before `staging`. |  |
| `description` | varchar | Name of the product in the till. | Nothing is checked before `staging`. |  |
| `customer` | varchar | Code of the customer, when the cashier typed it. | Nothing is checked before `staging`. |  |
| `quantity` | varchar | Units, negative in a return. In the last row, the number of lines. | Nothing is checked before `staging`. |  |
| `unit_price` | varchar | Price of a unit, before the discount. | Nothing is checked before `staging`. |  |
| `discount` | varchar | Discount on the whole line. | Nothing is checked before `staging`. |  |
| `total` | varchar | Amount paid for the line. In the last row, the sum of the day. | Nothing is checked before `staging`. |  |
| `load_unit` | varchar | Store and day. Everything about them is built again when one of their files arrives. |  |  |
