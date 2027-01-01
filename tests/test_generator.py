import csv
import hashlib
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import duckdb
import pytest

from conftest import MANY_DEFECTS, Chain
from shelfhouse.generator import NO_DEFECTS, Defect, Period, Rates, generate
from shelfhouse.generator.calendar import black_friday, shopping_factor
from shelfhouse.generator.history import State, known_versions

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


def test_the_same_seed_writes_the_same_bytes_on_every_machine(chain: Chain) -> None:
    digest = hashlib.sha256()
    for name, content in sorted(contents(chain.deliveries).items()):
        digest.update(name.encode() + b"\0" + content)
    assert digest.hexdigest() == "af7c7a2a70f104981747b2638776f411b9d6ff8b141c0b4021bfc6d730b9c9ef"


def test_another_seed_writes_another_chain(tmp_path: Path) -> None:
    for seed in (1, 2):
        generate(tmp_path / str(seed), seed, ONE_WEEK)
    first, second = contents(tmp_path / "1"), contents(tmp_path / "2")
    register = "erp/2025-03/customers_2025-03-05.csv"
    assert first[register] != second[register]
    assert first["orders/orders_2025-03-05.jsonl"] != second["orders/orders_2025-03-05.jsonl"]


def test_a_longer_period_keeps_the_files_already_delivered(tmp_path: Path) -> None:
    generate(tmp_path / "short", 5, Period(date(2025, 1, 20), date(2025, 2, 10)), MANY_DEFECTS)
    generate(tmp_path / "long", 5, Period(date(2025, 1, 20), date(2025, 3, 5)), MANY_DEFECTS)
    short, long = contents(tmp_path / "short"), contents(tmp_path / "long")
    delivered = [name for name in short if not name.startswith("key/")]
    assert len(delivered) > 200
    assert [name for name in delivered if short[name] != long[name]] == []


def test_defects_do_not_change_what_the_tills_sold(tmp_path: Path) -> None:
    sold = []
    for name, rates in (("clean", NO_DEFECTS), ("dirty", MANY_DEFECTS)):
        generate(tmp_path / name, 5, ONE_WEEK, rates)
        sold.append([r for r in key_rows(tmp_path / name, "sales") if r["channel"] == "till"])
    assert sold[0] == sold[1]
    assert sold[0]


def test_what_the_tills_charge_is_the_price_of_the_register(
    chain: Chain, warehouse: duckdb.DuckDBPyConnection
) -> None:
    prices = warehouse.execute(
        """
        select sales.unit_price = products.list_price, count(*), count(distinct products.valid_from)
        from core.fct_sales as sales
        inner join core.dim_product as products using (product_key)
        where sales.channel = 'till' and products.product_code is not null
        group by all
        """
    ).fetchall()
    assert [(equal, versions) for equal, _, versions in prices] == [(True, 2)]


def test_the_usual_rates_plant_every_defect_in_a_quarter(tmp_path: Path) -> None:
    generate(tmp_path / "quarter", 7, Period(date(2024, 1, 1), date(2024, 3, 31)), Rates())
    planted = {row["defect"] for row in key_rows(tmp_path / "quarter", "defects")}
    assert planted == set(Defect)


FACTS = {"A": ("R01",), "B": ("R02",)}


@pytest.mark.parametrize(
    ("states", "nights", "expected"),
    [
        ("1A", "1 2 3", "1A"),
        ("1A 3B", "1 2 3", "1A 3B"),
        ("1A 3A", "1 2 3", "1A"),
        ("1A 3B", "1 2", "1A"),
        ("1A 3B 5A", "2 5", "1A"),
        ("1A 3B 5B", "2 5", "1A 5B"),
        ("1A 3B", "4", "1B"),
        ("1A", "", ""),
    ],
)
def test_the_key_has_the_history_that_some_night_shows(
    states: str, nights: str, expected: str
) -> None:
    versions = known_versions(
        [State(date(2025, 3, int(state[0])), FACTS[state[1]]) for state in states.split()],
        [date(2025, 3, int(night)) for night in nights.split()],
    )
    starts = [(version.valid_from.day, version.facts) for version in versions]
    assert starts == [(int(version[0]), FACTS[version[1]]) for version in expected.split()]
    ends = [version.valid_to.day if version.valid_to else None for version in versions]
    assert ends == [*(day for day, _ in starts[1:]), None][: len(starts)]


def test_without_defects_only_gaps_in_the_registers_remain(tmp_path: Path) -> None:
    generate(tmp_path / "clean", 7, Period(date(2024, 1, 1), date(2024, 2, 29)), NO_DEFECTS)
    planted = {row["defect"] for row in key_rows(tmp_path / "clean", "defects")}
    assert planted == {Defect.UNKNOWN_PRODUCT, Defect.UNKNOWN_CUSTOMER}


def test_customers_stop_buying_before_the_register_closes_them(long_chain: Chain) -> None:
    stopped = {
        row["customer_code"]: date.fromisoformat(row["stopped_on"])
        for row in key_rows(long_chain.deliveries, "stopped")
    }
    silences = [
        (date.fromisoformat(row["valid_from"]) - stopped[row["customer_code"]]).days
        for row in key_rows(long_chain.deliveries, "customers")
        if row["status"] == "inactive"
    ]
    assert len(stopped) > len(silences) > 20
    assert min(silences) == 0
    assert 90 < max(silences) <= 120
    assert [
        row
        for row in key_rows(long_chain.deliveries, "sales")
        if row["channel"] == "till"
        and date.fromisoformat(row["sold_at"][:10]) >= stopped.get(row["customer_code"], date.max)
    ] == []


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
