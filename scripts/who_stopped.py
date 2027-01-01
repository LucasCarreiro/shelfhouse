import argparse
import sys
from pathlib import Path

import duckdb

RULES = {
    "a recency score of 1 or 2": "recency <= 2",
    "five times the usual interval": "days_without_buying * intervals > 5 * days_of_purchases",
    "more than 45 days": "days_without_buying > 45",
}

CUSTOMERS = """
    create temp table customers as
    with
    rhythm as (
        select
            months.month,
            purchases.customer_code,
            count(distinct purchases.sold_on) - 1 as intervals,
            max(purchases.sold_on) - min(purchases.sold_on) as days_of_purchases
        from marts.months as months
        inner join marts.customer_purchases as purchases
            on purchases.month between months.year_from and months.month
        where purchases.is_purchase
        group by all
    )

    select
        segments.customer_code,
        segments.recency,
        segments.days_without_buying,
        rhythm.intervals,
        rhythm.days_of_purchases,
        coalesce(stopped.stopped_on <= months.last_day, false) as has_stopped
    from marts.customer_segments as segments
    inner join marts.months as months using (month)
    inner join rhythm using (month, customer_code)
    left join read_csv($1, header = true) as stopped using (customer_code)
"""

WARNINGS = """
    select
        count(*) filter (where {rule}),
        count(*) filter (where {rule} and has_stopped),
        count(distinct customer_code) filter (where {rule} and has_stopped),
        count(distinct customer_code) filter (where has_stopped)
    from customers
"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Compare ways of noticing that a customer stopped buying with the answer key."
    )
    parser.add_argument("--deliveries", type=Path, default=Path("deliveries"))
    parser.add_argument("--database", type=Path, default=Path("shelfhouse.duckdb"))
    options = parser.parse_args()
    print(f"{'rule':<32}{'warnings':>8}{'right':>8}{'customers found':>18}")
    with duckdb.connect(options.database, read_only=True) as connection:
        stopped = options.deliveries / "key" / "stopped.csv"
        connection.execute(CUSTOMERS, [stopped.as_posix()])
        for name, rule in RULES.items():
            row = connection.execute(WARNINGS.format(rule=rule)).fetchone()
            warnings, right, found, lost = row or (0, 0, 0, 0)
            share = f"{right / warnings:.0%}" if warnings else "-"
            print(f"{name:<32}{warnings:>8,}{share:>8}{f'{found} of {lost}':>18}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
