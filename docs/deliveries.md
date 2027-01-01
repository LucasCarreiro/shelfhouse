# Deliveries

What `shelfhouse generate` writes, and what the warehouse does with each defect.

The chain has 8 stores, 8 sales reps, 107 registered products and about 340 business customers. All names are invented. Sales follow the calendar: the day of the week, the month, the week after payday, Black Friday, the days before Christmas and a growth of 5% a year. Each category has its own season, a few products sell most of the amount, and customers come and go. A customer that leaves stops buying up to four months before someone closes it in the ERP.

## Till files

`tills/2025-03/S01_2025-03-04.csv`: one file for each store and day, written when the store closes.

```
record;till;cashier;receipt;line;sold_at;product;description;customer;quantity;unit_price;discount;total
L;3;0131;0001;1;04/03/2025 09:14;020039;Water glass pack of 6;;1;34,90;0,00;34,90
T;;;;;;;;;1;;;34,90
```

- Dates are day first, numbers have a decimal comma and a dot for the thousands.
- `L` is a line of a receipt. The last row, `T`, has the number of lines and the sum of the totals.
- Receipt numbers start again every day in every till. A line is identified by store, day, till, receipt and line.
- A return has a negative quantity.
- When a file is sent again, the new one ends in `_2`.

## Order files

`orders/orders_2025-03-04.jsonl`: one event for each line, in the order in which the events arrived that day. A day without orders has an empty file.

```json
{"event_id": "250304012-2", "sent_at": "2025-03-06T12:40:11Z", "status": "invoiced",
 "order": {"number": "250304012", "placed_at": "2025-03-04T13:05:32Z", "invoiced_at": "2025-03-06T12:40:11Z",
           "customer": "C00042", "rep": "R01", "ships_from": "S01",
           "lines": [{"line": 1, "product": "010001", "quantity": 6, "unit_price": 79.9, "discount": 23.97}]}}
```

- Each event has the whole order as it was at that moment. An order is `placed`, sometimes changed, and then `invoiced` or `cancelled`. A few are cancelled after the invoice.
- Times are in UTC. The company works three hours behind it, so an invoice at 22:30 on 31 March is written as 1 April.
- An order is a sale when its last version is `invoiced`, on the day of the invoice at the company.

## ERP registers

`erp/2025-03/customers_2025-03-04.csv`, and the same for `stores`, `products` and `reps`: the whole register as it was that night, in UTF-8 with commas.

```
code,name,kind,rep,status,since,changed_on
C00001,Indigo Point Hotel,Hotel,R05,active,2023-09-06,2023-09-06
C00002,Lantern Court Hotel,Hotel,R02,active,2020-02-11,2020-02-11
TOTAL,2
```

- The last row, `TOTAL`, has the number of rows before it.
- Nothing says what changed. The only way to know is to compare a night with the one before.
- `changed_on` is the last day on which someone saved the record. Almost half of those edits change nothing: the same kind of customer typed as ` HOTEL`, for example.
- Customers change rep, kind, status and name. List prices go up 4% on 1 March.
- Categories, regions and kinds of customer were typed by hand, with stray spaces and capitals.

## Target sheets

`targets/targets_2025-01-01.csv`: a spreadsheet of the sales manager, saved as CSV on the day in the name.

```
rep;name;2025-01;2025-02;2025-03
R01;Aline Falcão;227.000,00;203.500,00;239.500,00
R02;Bento Paiva;267.500,00;240.000,00;282.000,00
TOTAL;;494.500,00;443.500,00;521.500,00
```

- There is a sheet every three months, with a column for each month. The months are only in the header.
- The manager sometimes corrects the targets and sends the whole sheet again, with the day of the correction in the name. Months that are already over are in it too.
- Numbers are written like in the till files. The last row, `TOTAL`, has the sum of each month.

## Answer key

`key/sales.csv` has every line sold, with the right values, including the ones that no delivery lets anyone recover. `key/customers.csv` and `key/products.csv` have the history of the registers, and `key/targets.csv` the targets that count. `key/defects.csv` has each defect with its file, document and line. `shelfhouse grade` is the only command that opens them.

`key/stopped.csv` has the day on which each lost customer stopped buying. No file says that, so it is not in the grade. [scripts/who_stopped.py](../scripts/who_stopped.py) uses it to measure how well the warehouse can guess.

The key has what the files of the period can tell. An event that arrives after the last day is not in it, and neither is a change that no complete register shows.

## Defects

### Till files

| Defect | What it looks like | Evidence | Result |
| --- | --- | --- | --- |
| `cut_file` | The file ends anywhere, even inside a number | The `T` row is missing or its count is different | The complete file is used. If none came, the whole lines are loaded and the finding says `incomplete` |
| `repeated_file` | The same file was sent twice | Both are complete | The last one is used |
| `repeated_line` | A line appears more than once, equal in all fields | Same till, receipt and line | One is a sale, the others are `repeated` |
| `conflicting_copies` | A line appears twice with different values | None | All are rejected |
| `training_receipt` | A cashier in training mode, `TRAIN` | The code of the cashier | Outcome `training`. The till leaves them out of the `T` row too |
| `month_first_date` | A till with another date setting writes `03/04/2025` on 4 March | The day in the name of the file | Read month first |
| `wrong_clock` | After a power cut the till says `01/01/2000` | The day in the name of the file | The day is right, the time is left empty |
| `lost_zeros` | Someone saved the file in a spreadsheet: `20039` | Codes have six digits | The zeros come back |
| `price_without_decimals` | `7990` for 79,90 | Quantity, discount and total | The price is divided by 100 |
| `missing_quantity` | An empty quantity | The total and the discount give a whole number of prices | The quantity is calculated |
| `unreadable_amounts` | Quantity and total are empty | None | Rejected |

### Order files

| Defect | What it looks like | Evidence | Result |
| --- | --- | --- | --- |
| `repeated_event` | The same `event_id` again, on the same day or later | The `event_id` | The first one counts, the others are `repeated` |
| `late_event` | An event arrives up to six days later, sometimes after a newer version of the order | `sent_at` | The version sent last wins, whatever the order of arrival |
| `decimal_comma` | One version of the app writes `"79,90"` where the others write `79.9` | The comma | Read as a number |

### Registers

| Defect | What it looks like | Evidence | Result |
| --- | --- | --- | --- |
| `cut_register` | The file ends anywhere, so customers seem to be gone | The `TOTAL` row is missing or its count is different | The register of that night is ignored. The next one shows what changed, and `changed_on` has the right day |
| `late_registration` | A customer appears in the register up to 15 days after the first purchase | `since` is before the day in `changed_on` | The first version starts on `since`, and the sales already loaded find it |

### Target sheets

| Defect | What it looks like | Evidence | Result |
| --- | --- | --- | --- |
| `target_in_thousands` | The row of one rep is in thousands: `176,50` for 176.500,00 | The total of the month, which is right with exactly one of the targets times 1000 | The target is multiplied by 1000 |
| `late_target` | A correction changes the target of a month that is already over | The day in the name of the file | Ignored. The target of a month is the one in the last sheet sent before it ended |

### Both tills and orders

| Defect | What it looks like | Evidence | Result |
| --- | --- | --- | --- |
| `customer_code_format` | `c00042`, `C-00042`, `42` | The digits | One spelling, `C00042` |
| `unknown_product` | A product that is not in the register | The money was paid | Loaded with the flag, and the key `unregistered` |
| `unknown_customer` | A customer that is not in the register | The money was paid | Loaded with the flag, and the key `unregistered` |

Lines can also be rejected for `wrong_total`, `missing_product`, `unreadable_receipt`, `missing_date`, `missing_number` and `unknown_status`. The generator does not write such lines, but the tests do. When a month of a target sheet does not add up and no single target explains it, all the targets of that month in that sheet are rejected for `wrong_total`, and the ones of the sheet before it count. A sheet written entirely in thousands, total included, looks right and is loaded as it is.
