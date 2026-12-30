# Design

## The problem

Most example warehouses start from clean tables. The part that takes the time in a real one happens before that: a file came cut, a till has the wrong date, an order arrived after its own cancellation. Someone writes a rule for each case, the total looks reasonable, and nobody can say whether the rules are right.

shelfhouse makes that question answerable. The deliveries are synthetic, so the truth is known. The warehouse has to find it using only the files.

## Existing projects

| Project | What it is | Difference |
| --- | --- | --- |
| [Jaffle Shop](https://github.com/dbt-labs/jaffle-shop) and [jafgen](https://pypi.org/project/jafgen/) | The example project of dbt and its data generator | The data is clean on purpose, and different on each run |
| [Contoso Data Generator](https://docs.sqlbi.com/contoso-data-generator/) | Orders of any size for the Contoso model, used in Power BI demonstrations | Made to have a finished model with a lot of rows |
| [TPC-DI](https://www.tpc.org/tpcdi/) | A benchmark for data integration, with source files, a warehouse and an automated audit | The closest idea. It measures speed, on a specification of its own, and its audit runs queries over the result. Here each line has a known answer |

## Decisions

### Grading

**1. The key has the sales, and the defects too.** With only a list of defects, a warehouse could recognize all of them and still load a wrong price. With only the sales, a right total could hide two mistakes that cancel each other. `grade` compares every column of every line, and then every finding in both directions: planted and missed, or reported and never planted.

**2. The generator and the warehouse share nothing.** The build does not open the key (a test builds without it), and the names of the defects are written separately on the two sides. If they shared code, a mistake in it would cancel itself.

**3. Some lines cannot be recovered, on purpose.** Two copies with different quantities have no right answer. The key says so, and a warehouse that picks one of them loses points: the right copy is the first in half of the cases and the second in the other half, so no simple rule works.

### Repairs

**4. A repair needs evidence.** A price of 1680 for a glass looks wrong, and dividing it by 100 would be a guess. When the quantity, the discount and the total agree with 16.80 and disagree with 1680.00, it is arithmetic. Without evidence, the line is rejected. The alternative, comparing with the list price, would hide real price mistakes.

**5. The name of the file is data.** It is the only place that has the right day when the clock of a till is wrong. It also decides between `03/04` and `04/03`, which are both valid dates and which no check of the format can catch.

**6. Each line has exactly one outcome.** `staging.till_lines` and `staging.order_lines` keep all delivered lines, including repetitions, training receipts and files that were replaced. The filter comes later, in `core`, by the column `outcome`. The usual `where` in the first query is shorter, but then nobody can answer "where did this receipt go?".

**7. An unknown product is still a sale.** An inner join with the register would drop 2,698 lines of the default data, worth 473,868.17, and the total would be wrong without an error. They stay, with a flag.

**8. The last version of an order is the last one sent.** An event can arrive after a newer one. Taking the last that arrived would bring cancelled orders back.

### Building

**9. The raw layer is text, line by line.** Dates and numbers are not converted while the file is read, because a conversion that fails there loses the original. The header is loaded as a row too, so `row_number` is the number of the line in a text editor, and a check compares the header of each file with the expected columns.

**10. One query for each file, and a small runner.** [dbt](https://docs.getdbt.com/) does this and much more, and it is what I would use with a team. Here the runner has about 150 lines, its only dependency is DuckDB, and the models are plain `SELECT`s that could move to dbt by changing the names of the tables to `ref()`. The order of the models comes from DuckDB's own parser (`json_serialize_sql`), so there is no list to maintain and no regular expression over SQL.

**11. One transaction.** The tables are created, the checks run, and only then the build is committed. A build that dies in the middle leaves no half-loaded tables, and a failed check leaves the version of yesterday. The cost is that the tables of a failed build cannot be examined. The message shows the first five rows that broke the check.

**12. The tills check their own files.** The last row of each till file has the sum of the day. After all repairs, the lines loaded from a file have to give that sum to the cent, unless one was rejected. This needs no answer key, so it would work with real files.

### Generating

**13. A random stream for each thing.** The sales of store S01 on 4 March come from a generator seeded with exactly that: the seed, the store and the day. Adding a month to the period does not change the files already delivered, and planting more defects does not change what was sold. One stream for the whole program would be simpler, and any change would shuffle everything after it.

**14. The same bytes everywhere.** Amounts are integers in cents, and the random choices only use `random()`, sums and products, because functions such as `log` can differ in the last digit between systems. A test compares the hash of one week of files.

## What the key found

The first version of the repair of prices was `quantity * price / 100 - discount = total`. All checks passed and every rejected line had a reason. The grade said that 20 of 742 prices had been missed.

In DuckDB, `/` gives a floating-point number, even between decimals. For a price of 1680 with a discount of 2.52, `16.8 - 2.52` is not 14.28. The condition is now `quantity * price - discount * 100 = total * 100`, which only uses decimals. That line is in the tests.

Without the key those lines would have stayed among the rejected ones, with the reason `wrong_total`, and that would have looked right.

## Next

- Dimensions with their history: a customer that changed rep has to count for the old one in the old sales.
- Loading only what is new. Late events make this harder than looking at the date of the last load.
- Stock and targets, and the tables that answer questions about them.
