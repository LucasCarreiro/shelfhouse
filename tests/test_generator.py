import csv
import hashlib
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest

from conftest import MANY_DEFECTS, Chain
from shelfhouse.generator import NO_DEFECTS, Defect, Period, Rates, generate
from shelfhouse.generator.calendar import black_friday, shopping_factor

ONE_WEEK = Period(date(2025, 3, 3), date(2025, 3, 9))


def contents(folder: Path) -> dict[str, bytes]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def key_rows(deliveries: Path, table: str) -> Iterator[dict[str, str]]:
    with (deliveries / "key" / f"{table}.csv").open(encoding="utf-8", newline="") as file:
        yield from csv.DictReader(file)


def test_the_same_seed_writes_the_same_bytes_on_every_machine(tmp_path: Path) -> None:
    generate(tmp_path / "week", 7, ONE_WEEK, MANY_DEFECTS)
    digest = hashlib.sha256()
    for name, content in sorted(contents(tmp_path / "week").items()):
        digest.update(name.encode() + b"\0" + content)
    assert digest.hexdigest() == "e831da632c361aa76c472a71e4189908413528d3855b24bc817305debc10fc77"


def test_another_seed_writes_another_chain(tmp_path: Path) -> None:
    for seed in (1, 2):
        generate(tmp_path / str(seed), seed, ONE_WEEK)
    first, second = contents(tmp_path / "1"), contents(tmp_path / "2")
    assert first["erp/customers.csv"] != second["erp/customers.csv"]
    assert first["orders/orders_2025-03-05.jsonl"] != second["orders/orders_2025-03-05.jsonl"]


def test_a_longer_period_keeps_the_files_already_delivered(tmp_path: Path) -> None:
    generate(tmp_path / "short", 5, Period(date(2025, 1, 20), date(2025, 2, 10)), MANY_DEFECTS)
    generate(tmp_path / "long", 5, Period(date(2025, 1, 20), date(2025, 3, 5)), MANY_DEFECTS)
    short, long = contents(tmp_path / "short"), contents(tmp_path / "long")
    delivered = [name for name in short if name.startswith(("tills/", "orders/"))]
    assert len(delivered) > 100
    assert [name for name in delivered if short[name] != long[name]] == []


def test_defects_do_not_change_what_the_tills_sold(tmp_path: Path) -> None:
    sold = []
    for name, rates in (("clean", NO_DEFECTS), ("dirty", MANY_DEFECTS)):
        generate(tmp_path / name, 5, ONE_WEEK, rates)
        sold.append([r for r in key_rows(tmp_path / name, "sales") if r["channel"] == "till"])
    assert sold[0] == sold[1]
    assert sold[0]


def test_the_usual_rates_plant_every_defect_in_a_quarter(tmp_path: Path) -> None:
    generate(tmp_path / "quarter", 7, Period(date(2024, 1, 1), date(2024, 3, 31)), Rates())
    planted = {row["defect"] for row in key_rows(tmp_path / "quarter", "defects")}
    assert planted == set(Defect)


def test_without_defects_only_gaps_in_the_registers_remain(tmp_path: Path) -> None:
    generate(tmp_path / "clean", 7, Period(date(2024, 1, 1), date(2024, 2, 29)), NO_DEFECTS)
    planted = {row["defect"] for row in key_rows(tmp_path / "clean", "defects")}
    assert planted == {Defect.UNKNOWN_PRODUCT, Defect.UNKNOWN_CUSTOMER}


def test_sales_follow_the_calendar(tmp_path: Path) -> None:
    generate(tmp_path / "autumn", 3, Period(date(2024, 10, 1), date(2024, 12, 31)), NO_DEFECTS)
    receipts: defaultdict[date, set[str]] = defaultdict(set)
    for row in key_rows(tmp_path / "autumn", "sales"):
        if row["channel"] == "till":
            receipts[date.fromisoformat(row["sold_at"][:10])].add(row["document"])
    visits = Counter({day: len(documents) for day, documents in receipts.items()})
    assert visits.most_common(1)[0][0] == date(2024, 11, 29)
    assert date(2024, 12, 25) not in visits
    october, december = (
        sum(count for day, count in visits.items() if day.month == month) for month in (10, 12)
    )
    assert december > 1.4 * october


def test_black_friday_is_the_day_after_the_fourth_thursday() -> None:
    assert [black_friday(year) for year in (2023, 2024, 2025, 2026)] == [
        date(2023, 11, 24),
        date(2024, 11, 29),
        date(2025, 11, 28),
        date(2026, 11, 27),
    ]


def test_saturday_sells_more_than_the_monday_before() -> None:
    assert shopping_factor(date(2025, 6, 21)) > 1.5 * shopping_factor(date(2025, 6, 16))


@pytest.mark.parametrize(
    ("first", "last", "reason"),
    [
        (date(2019, 12, 31), date(2020, 1, 5), "2020-01-01 or later"),
        (date(2025, 1, 2), date(2025, 1, 1), "before the first day"),
    ],
)
def test_impossible_periods_are_refused(first: date, last: date, reason: str) -> None:
    with pytest.raises(ValueError, match=reason):
        Period(first, last)


def test_a_folder_with_files_is_never_written_over(chain: Chain) -> None:
    with pytest.raises(FileExistsError, match="is not empty"):
        generate(chain.deliveries, 7, ONE_WEEK)
