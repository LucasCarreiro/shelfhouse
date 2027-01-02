# Data dictionary

Every table and column of the warehouse. `shelfhouse dictionary` writes these pages from the contracts and the queries in [src/shelfhouse/sql](../../src/shelfhouse/sql), and the tests fail when a page is out of date.

## raw

Every row of every file, as text. Nothing is corrected and nothing is missing.

| Table | One row is | Columns |
| --- | --- | ---: |
| [raw.customers](raw.md#rawcustomers) | Each row of the registers of customers, with the header and the total. | 10 |
| [raw.files](raw.md#rawfiles) | Each file that was loaded. | 4 |
| [raw.order_events](raw.md#raworder_events) | Each event of the order files. | 4 |
| [raw.products](raw.md#rawproducts) | Each row of the registers of products, with the header and the total. | 8 |
| [raw.reps](raw.md#rawreps) | Each row of the registers of sales reps, with the header and the total. | 6 |
| [raw.stores](raw.md#rawstores) | Each row of the registers of stores, with the header and the total. | 7 |
| [raw.targets](raw.md#rawtargets) | Each row of the target sheets, with the header and the total. | 8 |
| [raw.till_rows](raw.md#rawtill_rows) | Each row of the till files, with the header. | 16 |

## staging

The same rows with types, repaired when something proves the right value, and with one outcome for each.

| Table | One row is | Columns |
| --- | --- | ---: |
| [staging.customers](staging.md#stagingcustomers) | Each customer in each complete register. | 9 |
| [staging.order_events](staging.md#stagingorder_events) | Each event of an order, and whether it is the last version of the order. | 16 |
| [staging.order_lines](staging.md#stagingorder_lines) | Each product of each event of an order, and what became of it. | 18 |
| [staging.products](staging.md#stagingproducts) | Each product in each complete register. | 7 |
| [staging.record_versions](staging.md#stagingrecord_versions) | Each period in which nothing that matters changed in the record of a customer or a product. | 6 |
| [staging.register_files](staging.md#stagingregister_files) | Each register that the ERP sent, and whether it is complete. | 7 |
| [staging.reps](staging.md#stagingreps) | Each sales rep in each complete register. | 5 |
| [staging.stores](staging.md#stagingstores) | Each store in each complete register. | 6 |
| [staging.target_cells](staging.md#stagingtarget_cells) | Each target in each sheet, one for a rep and a month, and whether it can be used. | 11 |
| [staging.till_files](staging.md#stagingtill_files) | Each till file, and whether it is the one that counts for its store and day. | 10 |
| [staging.till_lines](staging.md#stagingtill_lines) | Each line of a receipt that was delivered, with its values repaired and what became of it. | 18 |

## core

The star schema: what was sold, the targets, and the history of customers and prices.

| Table | One row is | Columns |
| --- | --- | ---: |
| [core.dim_customer](core.md#coredim_customer) | Each period in which the rep, the kind and the status of a customer stayed the same. | 10 |
| [core.dim_date](core.md#coredim_date) | Each day of the years with sales or targets. | 11 |
| [core.dim_product](core.md#coredim_product) | Each period in which the list price of a product stayed the same. | 8 |
| [core.dim_rep](core.md#coredim_rep) | Each sales rep as they are now, and a row for what the stores sell without one. | 3 |
| [core.dim_store](core.md#coredim_store) | Each store, as it is now. | 4 |
| [core.fct_sales](core.md#corefct_sales) | Each line sold, in a till or in an invoiced order. | 18 |
| [core.fct_targets](core.md#corefct_targets) | Each target that counts: the one in the last sheet sent before the month ended. | 5 |
| [core.findings](core.md#corefindings) | Each defect that was recognized, repaired or not. | 5 |
| [core.rejected_lines](core.md#corerejected_lines) | Each line or target that was refused, because nothing in the files proves its values. | 8 |

## marts

The answers, in each month.

| Table | One row is | Columns |
| --- | --- | ---: |
| [marts.customer_cohorts](marts.md#martscustomer_cohorts) | Each group of customers with the same month of first purchase, in each month since then, and how many bought. | 8 |
| [marts.customer_purchases](marts.md#martscustomer_purchases) | Each receipt or order of a registered customer. | 7 |
| [marts.customer_segments](marts.md#martscustomer_segments) | Each active customer in each month, with the recency, frequency and amount of the last 12 months. | 15 |
| [marts.months](marts.md#martsmonths) | Each month with something loaded, which is a row in all the answers. | 8 |
| [marts.portfolio](marts.md#martsportfolio) | Each active customer of each rep on the last day of each month. | 6 |
| [marts.product_classes](marts.md#martsproduct_classes) | Each product in each month, and its place in the ABC curve of the last 12 months. | 9 |
| [marts.rep_coverage](marts.md#martsrep_coverage) | Each rep in each month, and how many of their customers placed an order. | 9 |
| [marts.rep_results](marts.md#martsrep_results) | Each rep in each month, with what they sold and how much of the target that is. | 9 |

## audit

The proof that nothing was lost between the files and the answers.

| Table | One row is | Columns |
| --- | --- | ---: |
| [audit.movements](audit.md#auditmovements) | Each step of each file: the lines it brought, the ones that were left out and why, and the ones that arrived in `core`. | 5 |
| [audit.totals](audit.md#audittotals) | Each total that is known from two places, and has to be the same. | 5 |
