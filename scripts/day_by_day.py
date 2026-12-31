import argparse
import sys
from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import NamedTuple

import duckdb

from shelfhouse.deliveries import DAY
from shelfhouse.warehouse import build

SALES_OF_EACH_DAY = """
    select
        sold_on,
        count(*),
        sum(total),
        bit_xor(hash(document, line, quantity, total, customer_key, product_key, flags))
    from core.fct_sales
    group by sold_on
"""


class DayOfSales(NamedTuple):
    lines: int
    total: Decimal
    content: int


NO_SALES = DayOfSales(0, Decimal(0), 0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Load the deliveries one day at a time.")
    parser.add_argument("deliveries", type=Path)
    deliveries: Path = parser.parse_args().deliveries
    first, last = first_and_last_day(deliveries)
    with TemporaryDirectory() as folder:
        by_day, at_once = Path(folder, "by_day.duckdb"), Path(folder, "at_once.duckdb")
        seconds, lags = [], []
        lines, total = 0, Decimal(0)
        before: dict[date, DayOfSales] = {}
        for day in days_between(first, last):
            started = perf_counter()
            build(by_day, deliveries, until=day)
            seconds.append(perf_counter() - started)
            after = sales_of_each_day(by_day)
            changed = [old for old in before | after if before.get(old) != after.get(old)]
            lags.append(max(((day - old).days for old in changed), default=0))
            lines += after.get(day, NO_SALES).lines
            total += after.get(day, NO_SALES).total
            before = after
        build(at_once, deliveries)
        equal = tables(by_day) == tables(at_once)

    print(f"{len(lags)} loads, half of them in less than {median(seconds):.2f} s")
    print(f"{sum(lag > 0 for lag in lags)} loads changed older days, up to {max(lags)} days back")
    print(
        f"adding only the rows of each day: {lines - sum(d.lines for d in before.values()):+,} "
        f"lines, {total - sum(d.total for d in before.values()):+,}"
    )
    print(f"the tables are {'equal to' if equal else 'DIFFERENT from'} the ones of a single load")
    return 0 if equal else 1


def first_and_last_day(deliveries: Path) -> tuple[date, date]:
    names = " ".join(path.name for path in deliveries.glob("tills/*/*.csv"))
    days = DAY.findall(names)
    return date.fromisoformat(min(days)), date.fromisoformat(max(days))


def days_between(first: date, last: date) -> Iterator[date]:
    for offset in range((last - first).days + 1):
        yield first + timedelta(days=offset)


def sales_of_each_day(database: Path) -> dict[date, DayOfSales]:
    with duckdb.connect(database, read_only=True) as connection:
        rows = connection.execute(SALES_OF_EACH_DAY).fetchall()
    return {day: DayOfSales(*rest) for day, *rest in rows}


def tables(database: Path) -> dict[str, tuple[object, ...] | None]:
    with duckdb.connect(database, read_only=True) as connection:
        names = connection.execute(
            """
            select schema_name || '.' || table_name
            from duckdb_tables()
            where schema_name <> 'meta'
            """
        ).fetchall()
        return {
            name: connection.execute(
                f"select count(*), sum(hash(rows)::hugeint) from {name} as rows"
            ).fetchone()
            for (name,) in names
        }


if __name__ == "__main__":
    sys.exit(main())
