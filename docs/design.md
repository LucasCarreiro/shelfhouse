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
| [OpenRetailScience](https://pypi.org/project/openretailscience/) | A Python library with RFM, cohorts and other analyses for retail, over a table of transactions | It starts where the transactions are right. Most of the work here is getting to that table, and keeping what each customer was on each day |
| [dbt](https://docs.getdbt.com/docs/explore/column-level-lineage) and [DuckLineage](https://www.duckdb.org/community_extensions/extensions/duck_lineage) | Lineage of each column, from the project or from the queries that DuckDB runs | The lineage of dbt follows what is selected and leaves out joins and filters. DuckLineage sends events to another system. Here it is a command, and it is tested by changing the data |

## Decisions

### Grading

**1. The key has the sales, the history and the defects.** With only a list of defects, a warehouse could recognize all of them and still load a wrong price. With only the sales, a right total could hide two mistakes that cancel each other. `grade` compares every column of every line, with the version of the customer and of the price that was valid on that day, then every version, and then every finding in both directions: planted and missed, or reported and never planted.

**2. The generator and the warehouse share nothing.** The build does not open the key (a test builds without it), and the names of the defects are written separately on the two sides. If they shared code, a mistake in it would cancel itself.

**3. Some lines cannot be recovered, on purpose.** Two copies with different quantities have no right answer. The key says so, and a warehouse that picks one of them loses points: the right copy is the first in half of the cases and the second in the other half, so no simple rule works.

### Repairs

**4. A repair needs evidence.** A price of 1680 for a glass looks wrong, and dividing it by 100 would be a guess. When the quantity, the discount and the total agree with 16.80 and disagree with 1680.00, it is arithmetic. Without evidence, the line is rejected. The alternative, comparing with the list price, would hide real price mistakes.

**5. The name of the file is data.** It is the only place that has the right day when the clock of a till is wrong. It also decides between `03/04` and `04/03`, which are both valid dates and which no check of the format can catch.

**6. Each line has exactly one outcome.** `staging.till_lines` and `staging.order_lines` keep all delivered lines, including repetitions, training receipts and files that were replaced. The filter comes later, in `core`, by the column `outcome`. The usual `where` in the first query is shorter, but then nobody can answer "where did this receipt go?".

**7. An unknown product is still a sale.** An inner join with the register would drop 2,660 lines of the default data, worth 457,027.90, and the total would be wrong without an error. They stay, with a flag.

**8. The last version of an order is the last one sent.** An event can arrive after a newer one. Taking the last that arrived would bring cancelled orders back.

### Building

**9. The raw layer is text, line by line.** Dates and numbers are not converted while the file is read, because a conversion that fails there loses the original. The header is loaded as a row too, so `row_number` is the number of the line in a text editor, and a check compares the header of each file with the expected columns.

**10. One query for each file, and a small runner.** [dbt](https://docs.getdbt.com/) does this and much more, and it is what I would use with a team. Here the runner is a few small modules, its only dependency is DuckDB, and the models are plain `SELECT`s that could move to dbt by changing the names of the tables to `ref()`. The order of the models comes from DuckDB's own parser (`json_serialize_sql`), so there is no list to maintain and no regular expression over SQL.

**11. One transaction.** The new rows are prepared in memory. Then the old ones are deleted, the new ones inserted, the list of loaded files updated and the checks run, and only then the load is committed. A load that dies in the middle leaves no half-loaded tables, and a failed check leaves the version of yesterday. The cost is that the tables of a failed load cannot be examined. The message shows the first five rows that broke the check.

**12. The tills check their own files.** The last row of each till file has the sum of the day. After all repairs, the lines loaded from a file have to give that sum to the cent, unless one was rejected. This needs no answer key, so it would work with real files.

### History

**13. A version starts when something that matters changed.** The ERP sends the whole register every night and never says what is different. The column `changed_on` looks like the answer, but it is the date of the last time someone saved the record. In the two years there are 344 edits of customers, and only 185 changed the rep, the kind or the status. The others typed `HOTEL` for `Hotel`, or corrected the name. So each night is compared with the one before, after the cleaning, and only in the columns that a report would group by.

**14. `changed_on` gives the day, not the change.** When a register is cut, the change is only seen on the next night, one day late. If `changed_on` falls between the two registers, it is the right day. If it does not, it proves nothing, and the version starts on the night that shows it.

**15. Absent is not the same as gone.** A register with 200 of its 338 customers would close 138 of them. The last row says how many there should be, and a register that disagrees with it is ignored. A customer that is missing from a complete register did leave: the version ends that night, and coming back starts another.

**16. The name is corrected everywhere, the rep is not.** The usual name for this is a dimension of type 2 with some columns of type 1. If a name was wrong, it was wrong in the past too, and two names for the same customer would split the reports. A sale made by Bento stays with Bento.

**17. Keys can be read and calculated.** `C00042@2025-03-04` is the customer and the day on which the version starts. A sequence number would be smaller, but it depends on the order of the loads, and then two warehouses with the same files would have different sales. A hash would not have this problem, but nobody can read it.

**18. Unknown is a row, not a null.** A sale without a customer points to `walk-in`, and a code that is not in the register points to `unregistered`. With nulls, the first inner join would drop most of what the tills sold. The code that was written stays in the sale, so it can find its customer later.

### Loading

**19. The thing that is replaced is a unit.** The common way to load a day is to add the rows with a date after the last load. With these files it goes wrong in both directions: orders that arrive late are never added, and orders cancelled after the invoice are never removed. In the two years, 278 of the 730 daily loads had to change older days, up to 10 days back, and adding only the rows of each day would end with 699 lines and 532,962.43 less than the right result.

A window that loads the last few days again needs someone to choose how many days. Here the file says what changed: a till file belongs to a store and a day, an event to an order, a register to a night. Everything ever delivered about those units is built again, and nothing else. It works because every rule for tills and orders looks at one unit at a time. A repeated event is searched inside its order and a repeated line inside its file, never in the whole table.

**20. The queries do not know that the load is incremental.** In dbt, an incremental model has a [filter that only applies in incremental runs](https://docs.getdbt.com/docs/build/incremental-models), so there are two versions of the logic to keep equal. Here the queries always read `raw.till_rows` or `staging.till_lines`. What changes is where those names lead. The load opens two databases in memory: in `fresh` the tables only have the units that changed, and in `whole` they have everything, as it will be after the load. A query whose result has the column `load_unit` is run in `fresh`, and its rows replace the ones of the same units. The others, such as the dimensions, are run in `whole` and replaced entirely. The first load is the same thing with every unit new.

**21. The history is calculated again in each load.** [dbt snapshots](https://docs.getdbt.com/docs/build/snapshots) and `MERGE` keep the history by adding to the last version, so a night that was missed is lost and the table cannot be built again from its sources. Here the registers of all nights are in `staging`, and calculating every version again takes a fraction of a second. A register that arrives a week late falls into its place.

**22. The check finds the work.** A new version of a customer can change sales that were loaded long ago. `sales_use_the_version_of_their_day` is a check: it lists the sales whose key is not the one of the version valid on that day. Before the load it runs with the old sales and the new dimensions, and the sales it lists are the ones to build again. After the load it runs with the other checks and has to list none. There is one definition of what is right.

**23. A file is its name and its content.** The date of a file changes when it is copied, and the name alone would miss a file that was corrected and sent again. The hash of 9,038 files takes 0.17 seconds. The list of loaded files is in the same transaction as the rows, so a load cannot be recorded without its data, or the other way around.

**24. The queries are an input too.** If a rule changes, the units already loaded were built with the old rule, and a new load would mix the two. So the hash of the queries is stored with the load. There are two of them. When the queries that read the files change, everything has to be read again, and the load is refused if a file has left the folder. When any other query changes, the lines are already in `raw` as they were written, and every unit is built again from there, in 4 seconds for the two years. The first version had one hash for everything, and it asked for two years of files to change the limit of a class in the ABC curve.

### Targets

**25. The month that ended keeps its target.** A new sheet replaces the one before it, and the simple rule is to use the last one sent. But the last sheet sometimes changes a month whose result is already known. In the two years that happened 16 times, and in three of them a rep who had missed the target would have reached it. The day in the name of the file decides, the change is shown in `core.findings`, and nobody has to remember the conversation.

**26. A month of a sheet is right or wrong as a whole.** When the total does not agree, one of the targets is wrong and nothing says which. The only repair is the one that arithmetic proves: a single target that, in thousands, explains the whole difference. If there are two candidates or none, the month is rejected and the sheet before it still counts.

### Marts

**27. A definition has one place.** Three of the five answers need to know who is a customer of whom, and what a purchase is. With a copy of the rule in each query, the reports of the same company would disagree. `marts.portfolio` and `marts.customer_purchases` have the rules, and the others read them.

**28. Every month, not only the last.** A table with the classes and segments of today is smaller, but it cannot say what changed. Since the sales and the history are there, each month is calculated again in every load, all 24 in about 0.15 seconds. The dbt blog [does the same for RFM](https://docs.getdbt.com/blog/historical-user-segmentation), for the same reason.

**29. Scores are counted, not cut.** `ntile(5)` is the usual function for RFM. It makes groups of the same size, so it separates customers that are equal, in an order that the database chooses, and two loads of the same files could disagree. Here the score counts how many customers are worse. Equal customers get equal scores, and the groups can have different sizes.

**30. The risk is in days, not in the score.** The recency score of a customer depends on the others, so in a good month someone still has the lowest. Measured with the answer key, 8% of its warnings were right. A limit of 45 days had 53%. I expected the usual interval of each customer to do better than a fixed number. It had 60% in the default data, but on the four chains used to choose the rule neither was clearly better, so the simpler one stayed. [marts.md](marts.md#who-stopped-buying) has the comparison.

**31. The marts are calculated twice.** The grade proves that the tables below them are right, and says nothing about the marts. Running the same SQL over the answer key would repeat the same mistake on both sides. So [tests/reference.py](../tests/reference.py) has the definitions again in plain Python, with loops, from the files of the key, and the tests compare every row of 14 months, the first and the last of them incomplete. It is slow and nobody would use it for a report, and that is fine for a reference.

**32. Nothing is missing from the answers.** A rep without orders, a product without sales and a month without buyers are rows with zero. An inner join would leave them out, and they are often the reason for the question.

### Contracts

**33. The contract is next to the query.** Each `.sql` has a `.toml` with what a row is, the key, and what each column means and can have. dbt does this in YAML. Here a column is never empty unless the contract says when, so a forgotten column is checked instead of ignored. A word that the program does not know is an error, because a rule with a typing mistake would never be checked.

**34. Empty has a condition.** `sold_at` can be empty. With only that, the time of every sale could disappear and nothing would fail. The contract says `empty_when = "list_contains(flags, 'wrong_clock')"`, and the check goes in both directions: empty without the flag is wrong, and so is a time with the flag. Where no condition is exact, as in `staging`, the contract has the reason in words.

**35. A query, and not a constraint.** DuckDB has `primary key` and `not null`. Writing the sales with a primary key takes 0.94 seconds instead of 0.41, in every full load, and the query that looks for repeated keys takes 0.06. A constraint also stops at the first wrong row, and one row is rarely enough to understand what happened. All the rules of a table are counted in one scan, and the rows are only read again when a rule is broken.

**36. A contract is an input.** If a contract or a check changes, the next `build` runs it over everything that is loaded. Otherwise an old mistake would appear on the day of the next file, and the file would get the blame.

### Audit

**37. The audit reads what was written.** In the first version, the audit was calculated with the other tables, in memory, before the old rows were replaced. All the totals agreed, and a mistake in the replacement would have passed. Now it runs inside the transaction, over the tables of the warehouse, and a test loses a sale at that point to see the load stop.

**38. By file, and not in total.** Two mistakes in different files can cancel each other in a sum. The check compares lines and amounts in each of the 6,051 files with sales or targets, and the report only adds them up.

**39. A difference needs an explanation.** 141 files do not give the sum that the till wrote. In all of them a line was rejected, and the audit says so in the column `explanation`. A difference without one stops the load. The difference stays in the report, because 16,788.97 is the price of refusing to guess.

### Lineage

**40. DuckDB reads the SQL.** The usual way is to parse the query and resolve the names again, as [SQLGlot](https://github.com/tobymao/sqlglot) does for many databases. These queries have `* exclude`, `union all by name`, `unpivot`, macros and lambdas, and a second reader would have to agree with DuckDB about all of them. `json_serialize_plan` gives the plan after DuckDB has resolved everything, and each column is a position in the columns of the step below. So the reader runs the plan with sets of names in the place of values. There are 15 kinds of steps, and an unknown one is an error, not a gap.

The [documentation](https://duckdb.org/docs/2.0/data/json/sql_to_and_from_json) does not promise that this format stays the same. So the version of DuckDB is fixed to 2.0, and only `trace` and `dictionary` need the plan. A load does not.

**41. Values and rows are two kinds of link.** `sold` comes from `total`. It also depends on `rep_key`, which decides which sales are added. Putting both in one list would say that almost everything depends on almost everything, and leaving the second out, as dbt does, would hide a filter that changes the result. `trace` shows them apart.

**42. The data tests the lineage.** A lineage with a missing link looks as good as a complete one. [scripts/check_lineage.py](../scripts/check_lineage.py) shuffles one column of one table, runs the queries that read it, and compares the results. Then it does the same with the column empty. If a column changes and the lineage has no link for it, the lineage is wrong. In 1,750 queries that did not happen. 503 of the 548 links were also seen in the data. The other 45 are about cases that this small chain does not have, such as rejected orders, or do not show when they are shuffled.

**43. A copy has the meaning of the original.** 91 of the 329 columns are copies of something that already has a description, so they do not have another. dbt does the same. A test fails if a description is written where it would be inherited. Reading the pages was useful too: `customer_code` had inherited "Customer or product" from the table with the history of both, and was corrected.

### Generating

**44. A random stream for each thing.** The sales of store S01 on 4 March come from a generator seeded with exactly that: the seed, the store and the day. Adding a month to the period does not change the files already delivered, and planting more defects does not change what was sold. One stream for the whole program would be simpler, and any change would shuffle everything after it.

**45. The same bytes everywhere.** Amounts are integers in cents, and the random choices only use `random()`, sums and products, because functions such as `log` can differ in the last digit between systems. A test compares the hash of fifty days of files.

## What the key found

The first version of the repair of prices was `quantity * price / 100 - discount = total`. All checks passed and every rejected line had a reason. The grade said that 20 of 742 prices had been missed.

In DuckDB, `/` gives a floating-point number, even between decimals. For a price of 1680 with a discount of 2.52, `16.8 - 2.52` is not 14.28. The condition is now `quantity * price - discount * 100 = total * 100`, which only uses decimals. That line is in the tests.

Without the key those lines would have stayed among the rejected ones, with the reason `wrong_total`, and that would have looked right.

## What the contracts found

`core.dim_customer` did not check that the rep of a customer exists. `rep_coverage` joins the customers with the reps, so a customer of an unknown rep would have disappeared from the report. Each row would still have been right. Writing `references` for that column was enough to see it, and now such a register stops the load.

## Next

- A report for the browser, with the charts of the five answers.
- The time of each query, and which ones can be faster.
