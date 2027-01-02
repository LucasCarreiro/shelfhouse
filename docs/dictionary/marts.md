# marts

The answers, in each month. A column without a text in *When it is empty* is never empty. [All the tables](README.md).

## marts.customer_cohorts

Each group of customers with the same month of first purchase, in each month since then, and how many bought. [Query](../../src/shelfhouse/sql/marts/customer_cohorts.sql).

- Key: `cohort`, `month`
- Always true: `buyers <= customers`
- Always true: `months_later > 0 or buyers = customers`
- Reads: [core.dim_customer](core.md#coredim_customer), [marts.customer_purchases](marts.md#martscustomer_purchases), [marts.months](marts.md#martsmonths)
- Rows chosen by: `core.dim_customer.customer_code`, `core.dim_customer.customer_since`, `marts.customer_purchases.customer_code`, `marts.customer_purchases.is_purchase`, `marts.customer_purchases.month`, `marts.months.first_day`, `marts.months.month`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `cohort` | date | Month of the first purchase, by its first day. |  | `marts.customer_purchases.month` |
| `month` | date | Month, by its first day. |  | copy of `marts.months.month` |
| `months_later` | bigint | Months from the first purchase to this one. |  | `marts.customer_purchases.month`, `marts.months.month` |
| `is_complete` | boolean | All the days of the month are loaded. |  | copy of `marts.months.is_complete` |
| `customers` | bigint | Customers of the cohort. |  |  |
| `buyers` | bigint | Customers of the cohort that bought in this month. |  | `marts.customer_purchases.customer_code`, `marts.customer_purchases.is_purchase` |
| `bought` | decimal(38,2) | What the customers of the cohort bought in this month. |  | `marts.customer_purchases.total` |
| `retention` | double | Buyers divided by the customers of the cohort. |  | `marts.customer_purchases.customer_code`, `marts.customer_purchases.is_purchase` |

## marts.customer_purchases

Each receipt or order of a registered customer. [Query](../../src/shelfhouse/sql/marts/customer_purchases.sql).

- Key: `channel`, `document`, `customer_code`
- Always true: `is_purchase = (total > 0)`
- Reads: [core.fct_sales](core.md#corefct_sales)
- Read by: [audit.totals](audit.md#audittotals), [marts.customer_cohorts](marts.md#martscustomer_cohorts), [marts.customer_segments](marts.md#martscustomer_segments), [marts.rep_coverage](marts.md#martsrep_coverage)
- Rows chosen by: `core.fct_sales.channel`, `core.fct_sales.customer_code`, `core.fct_sales.customer_key`, `core.fct_sales.document`, `core.fct_sales.sold_on`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `channel` | varchar | Where it was sold. |  | copy of `core.fct_sales.channel` |
| `document` | varchar | Receipt (store, day, till and number) or number of the order. |  | copy of `core.fct_sales.document` |
| `sold_on` | date | Day of the sale, in the time of the company. |  | copy of `core.fct_sales.sold_on` |
| `month` | date | Month of the sale, by its first day. |  | `core.fct_sales.sold_on` |
| `customer_code` | varchar | Customer who bought, always written as `C00042`. |  | copy of `core.fct_sales.customer_code` |
| `total` | decimal(38,2) | Amount paid for the document. |  | `core.fct_sales.total` |
| `is_purchase` | boolean | The total is above zero. A receipt with only a return is not a purchase. |  | `core.fct_sales.total` |

## marts.customer_segments

Each active customer in each month, with the recency, frequency and amount of the last 12 months. [Query](../../src/shelfhouse/sql/marts/customer_segments.sql).

- Key: `month`, `customer_code`
- Reads: [marts.customer_purchases](marts.md#martscustomer_purchases), [marts.months](marts.md#martsmonths), [marts.portfolio](marts.md#martsportfolio)
- Read by: [audit.totals](audit.md#audittotals)
- Rows chosen by: `marts.customer_purchases.customer_code`, `marts.customer_purchases.is_purchase`, `marts.customer_purchases.month`, `marts.months.month`, `marts.months.year_from`, `marts.portfolio.customer_code`, `marts.portfolio.month`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `month` | date | Month, by its first day. |  | copy of `marts.portfolio.month` |
| `customer_code` | varchar | Code of the customer, always written as `C00042`. |  | copy of `marts.portfolio.customer_code` |
| `customer_name` | varchar | Name of the customer. A correction changes it in all the versions. |  | copy of `marts.portfolio.customer_name` |
| `kind` | varchar | Kind of business, always with the same spelling. |  | copy of `marts.portfolio.kind` |
| `customer_since` | date | Day on which the customer started to buy. |  | copy of `marts.portfolio.customer_since` |
| `rep_key` | varchar | Rep who visits the customer. Always in `core.dim_rep.rep_key`. |  | copy of `marts.portfolio.rep_key` |
| `has_full_year` | boolean | The 12 months that end in this one are all loaded. |  | copy of `marts.months.has_full_year` |
| `last_purchase_on` | date | Day of the last purchase in the 12 months. | `purchases = 0` | `marts.customer_purchases.is_purchase`, `marts.customer_purchases.sold_on` |
| `days_without_buying` | bigint | Days from the last purchase to the last day of the month. | `purchases = 0` | `marts.customer_purchases.is_purchase`, `marts.customer_purchases.sold_on`, `marts.months.last_day` |
| `purchases` | bigint | Number of purchases in the 12 months. |  | `marts.customer_purchases.is_purchase` |
| `bought` | decimal(38,2) | What the customer bought in the 12 months. |  | `marts.customer_purchases.total` |
| `recency` | bigint | Score of the last purchase, from 1 to 5: 1 + 5 × the share of customers that are worse. | `purchases = 0` | `marts.customer_purchases.is_purchase`, `marts.customer_purchases.sold_on`, `marts.portfolio.month` |
| `frequency` | bigint | Score of the number of purchases, from 1 to 5. | `purchases = 0` | `marts.customer_purchases.is_purchase`, `marts.portfolio.month` |
| `amount` | bigint | Score of the amount, from 1 to 5. | `purchases = 0` | `marts.customer_purchases.total`, `marts.portfolio.month` |
| `segment` | varchar | Group of the customer. The rules are in [marts.md](../marts.md#rfm-martscustomer_segments). One of `new`, `at risk`, `quiet`, `best`, `steady`. |  | `marts.customer_purchases.is_purchase`, `marts.customer_purchases.sold_on`, `marts.customer_purchases.total`, `marts.months.last_day`, `marts.portfolio.customer_since`, `marts.portfolio.month` |

## marts.months

Each month with something loaded, which is a row in all the answers. [Query](../../src/shelfhouse/sql/marts/months.sql).

- Key: `month`
- Always true: `first_day <= last_day`
- Always true: `working_days_loaded <= working_days`
- Reads: [core.dim_date](core.md#coredim_date)
- Read by: [audit.totals](audit.md#audittotals), [marts.customer_cohorts](marts.md#martscustomer_cohorts), [marts.customer_segments](marts.md#martscustomer_segments), [marts.portfolio](marts.md#martsportfolio), [marts.product_classes](marts.md#martsproduct_classes), [marts.rep_coverage](marts.md#martsrep_coverage), [marts.rep_results](marts.md#martsrep_results)
- Rows chosen by: `core.dim_date.is_loaded`, `core.dim_date.month`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `month` | date | Month, by its first day. |  | copy of `core.dim_date.month` |
| `first_day` | date | First day loaded. |  | `core.dim_date.day`, `core.dim_date.is_loaded` |
| `last_day` | date | Last day loaded. The answers of the month are the ones of the end of this day. |  | `core.dim_date.day`, `core.dim_date.is_loaded` |
| `is_complete` | boolean | All the days of the month are loaded. |  | `core.dim_date.is_loaded` |
| `working_days` | bigint | Working days of the month. |  | `core.dim_date.is_working_day` |
| `working_days_loaded` | bigint | Working days of the month that are loaded. |  | `core.dim_date.is_loaded`, `core.dim_date.is_working_day` |
| `year_from` | date | First of the 12 months that end in this one. |  | `core.dim_date.month` |
| `has_full_year` | boolean | The 12 months that end in this one are all loaded. |  | `core.dim_date.day`, `core.dim_date.is_loaded`, `core.dim_date.month` |

## marts.portfolio

Each active customer of each rep on the last day of each month. [Query](../../src/shelfhouse/sql/marts/portfolio.sql).

- Key: `month`, `customer_code`
- Reads: [core.dim_customer](core.md#coredim_customer), [marts.months](marts.md#martsmonths)
- Read by: [audit.totals](audit.md#audittotals), [marts.customer_segments](marts.md#martscustomer_segments), [marts.rep_coverage](marts.md#martsrep_coverage)
- Rows chosen by: `core.dim_customer.status`, `core.dim_customer.valid_from`, `core.dim_customer.valid_to`, `marts.months.last_day`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `month` | date | Month, by its first day. |  | copy of `marts.months.month` |
| `customer_code` | varchar | Code of the customer, always written as `C00042`. |  | copy of `core.dim_customer.customer_code` |
| `customer_name` | varchar | Name of the customer. A correction changes it in all the versions. |  | copy of `core.dim_customer.customer_name` |
| `kind` | varchar | Kind of business, always with the same spelling. |  | copy of `core.dim_customer.kind` |
| `customer_since` | date | Day on which the customer started to buy. |  | copy of `core.dim_customer.customer_since` |
| `rep_key` | varchar | Rep who visits the customer. Always in `core.dim_rep.rep_key`. |  | copy of `core.dim_customer.rep_key` |

## marts.product_classes

Each product in each month, and its place in the ABC curve of the last 12 months. [Query](../../src/shelfhouse/sql/marts/product_classes.sql).

- Key: `month`, `product_code`
- Always true: `position > 0`
- Always true: `share_so_far is null or share_so_far between 0 and 1`
- Reads: [core.dim_product](core.md#coredim_product), [core.fct_sales](core.md#corefct_sales), [marts.months](marts.md#martsmonths)
- Read by: [audit.totals](audit.md#audittotals)
- Rows chosen by: `core.dim_product.category`, `core.dim_product.product_code`, `core.dim_product.product_name`, `core.dim_product.valid_from`, `core.dim_product.valid_to`, `core.fct_sales.product_code`, `core.fct_sales.sold_on`, `marts.months.last_day`, `marts.months.month`, `marts.months.year_from`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `month` | date | Month, by its first day. |  | copy of `marts.months.month` |
| `has_full_year` | boolean | The 12 months that end in this one are all loaded. |  | copy of `marts.months.has_full_year` |
| `position` | bigint | Place of the product, from the one that sold most. |  | `core.dim_product.product_code`, `core.fct_sales.product_code`, `core.fct_sales.total`, `marts.months.month` |
| `product_code` | varchar | Product that was in the register on the last day of the month or was sold in the 12 months. |  | copy of `core.dim_product.product_code`, copy of `core.fct_sales.product_code` |
| `product_name` | varchar | Name of the product. |  | `core.dim_product.product_name` |
| `category` | varchar | Category of the product. |  | `core.dim_product.category` |
| `sold` | decimal(38,2) | What was sold of the product in the 12 months. |  | `core.fct_sales.total` |
| `share_so_far` | double | Share of everything sold that this product and the ones before it make. | Nothing was sold in the 12 months. | `core.dim_product.product_code`, `core.fct_sales.product_code`, `core.fct_sales.total`, `marts.months.month` |
| `class` | varchar | A while the products before have less than 80% of the amount, B while they have less than 95%, and C. One of `A`, `B`, `C`. |  | `core.dim_product.product_code`, `core.fct_sales.product_code`, `core.fct_sales.total`, `marts.months.month` |

## marts.rep_coverage

Each rep in each month, and how many of their customers placed an order. [Query](../../src/shelfhouse/sql/marts/rep_coverage.sql).

- Key: `month`, `rep_key`
- Always true: `with_orders + only_in_stores + without_purchases = customers`
- Reads: [core.dim_rep](core.md#coredim_rep), [marts.customer_purchases](marts.md#martscustomer_purchases), [marts.months](marts.md#martsmonths), [marts.portfolio](marts.md#martsportfolio)
- Read by: [audit.totals](audit.md#audittotals)
- Rows chosen by: `core.dim_rep.rep_key`, `marts.customer_purchases.customer_code`, `marts.customer_purchases.is_purchase`, `marts.customer_purchases.month`, `marts.months.month`, `marts.portfolio.customer_code`, `marts.portfolio.month`, `marts.portfolio.rep_key`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `month` | date | Month, by its first day. |  | copy of `marts.portfolio.month` |
| `is_complete` | boolean | All the days of the month are loaded. |  | copy of `marts.months.is_complete` |
| `rep_key` | varchar | Rep who visits the customer. Always in `core.dim_rep.rep_key`. |  | copy of `marts.portfolio.rep_key` |
| `rep_name` | varchar | Name of the rep. |  | copy of `core.dim_rep.rep_name` |
| `customers` | bigint | Customers of the rep on the last day of the month. |  |  |
| `with_orders` | bigint | The ones with an invoiced order in the month. |  | `marts.customer_purchases.channel` |
| `only_in_stores` | bigint | The ones that only bought in a store. |  | `marts.customer_purchases.channel` |
| `without_purchases` | bigint | The ones that bought nothing. |  | `marts.customer_purchases.customer_code` |
| `coverage` | double | Customers with orders divided by all the customers of the rep. |  | `marts.customer_purchases.channel` |

## marts.rep_results

Each rep in each month, with what they sold and how much of the target that is. [Query](../../src/shelfhouse/sql/marts/rep_results.sql).

- Key: `month`, `rep_key`
- Reads: [core.dim_rep](core.md#coredim_rep), [core.fct_sales](core.md#corefct_sales), [core.fct_targets](core.md#corefct_targets), [marts.months](marts.md#martsmonths)
- Read by: [audit.totals](audit.md#audittotals)
- Rows chosen by: `core.dim_rep.rep_key`, `core.fct_sales.rep_key`, `core.fct_sales.sold_on`, `core.fct_targets.month`, `core.fct_targets.rep_key`, `marts.months.month`

| Column | Type | What it is | When it is empty | Comes from |
| --- | --- | --- | --- | --- |
| `month` | date | Month of the orders, by its first day. |  | `core.fct_sales.sold_on`, `core.fct_targets.month` |
| `is_complete` | boolean | All the days of the month are loaded. |  | copy of `marts.months.is_complete` |
| `rep_key` | varchar | Rep who took the orders. Always in `core.dim_rep.rep_key`. |  | `core.fct_sales.rep_key`, `core.fct_targets.rep_key` |
| `rep_name` | varchar | Name of the rep. |  | copy of `core.dim_rep.rep_name` |
| `target` | decimal(14,2) | Amount to sell in the month. | The rep has no target in the month. | copy of `core.fct_targets.target` |
| `target_to_date` | decimal(14,2) | Part of the target for the working days already loaded. | `target is null` | `core.fct_targets.target`, `marts.months.working_days`, `marts.months.working_days_loaded` |
| `sold` | decimal(38,2) | What the rep sold in the month. Zero if nothing. |  | `core.fct_sales.total` |
| `achieved` | double | Amount sold divided by the target. | `target is null or target = 0` | `core.fct_sales.total`, `core.fct_targets.target` |
| `achieved_to_date` | double | Amount sold divided by the target to date. | `target is null or target_to_date = 0` | `core.fct_sales.total`, `core.fct_targets.target`, `marts.months.working_days`, `marts.months.working_days_loaded` |
