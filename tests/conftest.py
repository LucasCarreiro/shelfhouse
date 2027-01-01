from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb
import pytest

from handmade import HandmadeDeliveries
from shelfhouse.generator import Generated, Period, Rates, generate
from shelfhouse.warehouse import build

MANY_DEFECTS = Rates(
    cut_file=0.1,
    repeated_file=0.1,
    repeated_line=0.05,
    conflicting_copies=0.01,
    training_receipt=0.05,
    month_first_till=0.3,
    clock_reset=0.1,
    spreadsheet=0.2,
    price_without_decimals=0.05,
    missing_quantity=0.05,
    unreadable_amounts=0.01,
    customer_code_format=0.3,
    repeated_event=0.2,
    late_event=0.3,
    decimal_comma_app=0.5,
    cut_register=0.1,
    late_registration=0.5,
    target_in_thousands=0.8,
    late_target=0.8,
)


@dataclass(frozen=True)
class Chain:
    deliveries: Path
    database: Path
    generated: Generated


@pytest.fixture(scope="session")
def chain(tmp_path_factory: pytest.TempPathFactory) -> Chain:
    folder = tmp_path_factory.mktemp("chain")
    period = Period(date(2025, 2, 20), date(2025, 4, 10))
    generated = generate(folder / "deliveries", 20, period, MANY_DEFECTS)
    build(folder / "warehouse.duckdb", folder / "deliveries")
    return Chain(folder / "deliveries", folder / "warehouse.duckdb", generated)


@pytest.fixture(scope="session")
def warehouse(chain: Chain) -> Iterator[duckdb.DuckDBPyConnection]:
    with duckdb.connect(chain.database, read_only=True) as connection:
        yield connection


@pytest.fixture(scope="session")
def long_chain(tmp_path_factory: pytest.TempPathFactory) -> Chain:
    folder = tmp_path_factory.mktemp("long_chain")
    period = Period(date(2024, 10, 20), date(2025, 11, 14))
    generated = generate(folder / "deliveries", 3, period)
    build(folder / "warehouse.duckdb", folder / "deliveries")
    return Chain(folder / "deliveries", folder / "warehouse.duckdb", generated)


@pytest.fixture
def deliveries(tmp_path: Path) -> HandmadeDeliveries:
    return HandmadeDeliveries(tmp_path)
