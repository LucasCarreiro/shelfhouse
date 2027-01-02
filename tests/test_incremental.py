import shutil
from dataclasses import replace
from datetime import date
from pathlib import Path
from random import Random

import duckdb
import pytest

from comparing import tables_that_differ
from conftest import Chain
from handmade import EVERY_CHECK, HandmadeDeliveries, customer, order_event, till_line
from shelfhouse.checks import FailedCheckError
from shelfhouse.deliveries import AmbiguousFileError, MissingFeedError
from shelfhouse.warehouse import NOTHING_NEW, Load, LostFilesError, build
from shelfhouse.workshop import Built

SALES = "select document, quantity, sold_on from core.fct_sales order by all"


def deliver(chain: Chain, files: list[Path], folder: Path) -> None:
    for file in files:
        target = folder / file.relative_to(chain.deliveries)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, target)


@pytest.mark.parametrize("arrival", ["by day", "in any order", "in any order, folder emptied"])
def test_several_loads_give_the_same_tables_as_one(
    chain: Chain, tmp_path: Path, arrival: str
) -> None:
    folder, database = tmp_path / "deliveries", tmp_path / "loads.duckdb"
    files = sorted(
        (
            file
            for feed in ("erp", "tills", "orders", "targets")
            for file in (chain.deliveries / feed).rglob("*.*")
        ),
        key=lambda file: file.stem.removesuffix("_2")[-10:],
    )
    opening = [file for file in files if "2025-02-20" in file.name]
    rest = [file for file in files if file not in opening]
    if arrival != "by day":
        Random(arrival).shuffle(rest)
    size = len(rest) // 5 + 1
    batches = [opening, *(rest[start : start + size] for start in range(0, len(rest), size))]
    for batch in batches:
        if arrival.endswith("emptied") and folder.exists():
            shutil.rmtree(folder)
        deliver(chain, batch, folder)
        assert build(database, folder).files == len(batch)
    assert tables_that_differ(database, chain.database) == []


def test_loading_again_without_new_files_does_not_touch_the_warehouse(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    assert deliveries.build() == Load(files=8, units=7, checked=EVERY_CHECK)
    before = deliveries.database.read_bytes()
    assert deliveries.build() == NOTHING_NEW
    assert deliveries.database.read_bytes() == before


def test_a_load_only_builds_what_its_files_change(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), till_line(line="2"), total="319,60")
    deliveries.order_file(
        "2025-03-04",
        order_event("A-1", "2025-03-04T12:00:00Z", "placed"),
        order_event("B-1", "2025-03-04T12:00:00Z"),
    )
    deliveries.build()
    deliveries.order_file("2025-03-05", order_event("A-2", "2025-03-05T12:00:00Z"))
    built: list[Built] = []
    build(deliveries.database, deliveries.folder, on_built=built.append)
    rows = {table.name: table.rows for table in built}
    assert rows["raw.order_events"] == 1
    assert rows["staging.order_events"] == 2
    assert rows["staging.till_lines"] == 0
    assert rows["core.fct_sales"] == 1
    assert deliveries.rows(
        "select document, count(*) from core.fct_sales group by document order by document"
    ) == [("A", 1), ("B", 1), ("S01-2025-03-04-1-0001", 2)]


def test_a_late_event_changes_a_day_already_loaded(deliveries: HandmadeDeliveries) -> None:
    deliveries.order_file("2025-03-04", order_event("A-1", "2025-03-04T12:00:00Z", quantity=6))
    deliveries.build()
    deliveries.order_file(
        "2025-03-08",
        order_event("A-2", "2025-03-05T12:00:00Z", "cancelled"),
        order_event("B-1", "2025-03-04T15:00:00Z", quantity=10),
    )
    assert deliveries.built_rows(SALES) == [("B", 10, date(2025, 3, 4))]


def test_the_complete_file_replaces_the_cut_one(deliveries: HandmadeDeliveries) -> None:
    whole = [till_line(receipt=f"{number:04d}") for number in (1, 2)]
    deliveries.till_file("S01_2025-03-04.csv", whole[0], announced=2, total="319,60")
    assert len(deliveries.built_rows(SALES)) == 1
    deliveries.till_file("S01_2025-03-04_2.csv", *whole, total="319,60")
    assert deliveries.built_rows(
        "select distinct file, count(*) from core.fct_sales group by all"
    ) == [("S01_2025-03-04_2.csv", 2)]
    assert deliveries.rows("select finding, outcome from core.findings") == [
        ("cut_file", "superseded")
    ]


def test_a_file_written_over_replaces_what_it_brought(deliveries: HandmadeDeliveries) -> None:
    deliveries.order_file(
        "2025-03-04",
        order_event("A-1", "2025-03-04T12:00:00Z"),
        order_event("B-1", "2025-03-04T12:00:00Z"),
    )
    deliveries.build()
    deliveries.order_file("2025-03-04", order_event("B-1", "2025-03-04T12:00:00Z", quantity=8))
    assert deliveries.build() == Load(files=1, units=2, checked=EVERY_CHECK)
    assert deliveries.rows(SALES) == [("B", 8, date(2025, 3, 4))]


def test_files_can_leave_the_folder_after_the_load(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.build()
    shutil.rmtree(deliveries.folder)
    deliveries.till_file(
        "S01_2025-03-05.csv", till_line(sold_at="05/03/2025 09:00"), total="159,80"
    )
    assert [row[2] for row in deliveries.built_rows(SALES)] == [
        date(2025, 3, 4),
        date(2025, 3, 5),
    ]


def test_a_refused_load_is_tried_again(deliveries: HandmadeDeliveries) -> None:
    deliveries.build()
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="1,00")
    for _ in range(2):
        with pytest.raises(FailedCheckError, match="totals_agree"):
            deliveries.build()
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    assert deliveries.build() == Load(files=1, units=1, checked=EVERY_CHECK)


def test_an_interrupted_load_leaves_nothing_behind(
    deliveries: HandmadeDeliveries, monkeypatch: pytest.MonkeyPatch
) -> None:
    deliveries.build()
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")

    def interrupt(_: duckdb.DuckDBPyConnection) -> int:
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr("shelfhouse.warehouse.run_checks", interrupt)
        with pytest.raises(KeyboardInterrupt):
            deliveries.build()
    assert deliveries.rows("select count(*) from raw.till_rows where record = 'L'") == [(0,)]
    assert deliveries.rows("select number from meta.loads") == [(1,)]
    deliveries.build()
    assert len(deliveries.rows(SALES)) == 1


def test_until_leaves_later_files_for_another_load(deliveries: HandmadeDeliveries) -> None:
    for day in ("04", "05"):
        line = till_line(sold_at=f"{day}/03/2025 10:22")
        deliveries.till_file(f"S01_2025-03-{day}.csv", line, total="159,80")
    deliveries.build(until=date(2025, 3, 4))
    assert [row[2] for row in deliveries.rows(SALES)] == [date(2025, 3, 4)]
    assert deliveries.build() == Load(files=1, units=1, checked=EVERY_CHECK)
    assert deliveries.build(until=date(2025, 3, 4)) == NOTHING_NEW
    assert len(deliveries.rows(SALES)) == 2


def change_the_queries_of_the_last_load(database: Path, part: str) -> None:
    with duckdb.connect(database) as connection:
        connection.execute(f"update meta.queries set {part} = 'older'")
        connection.execute("update core.fct_sales set total = 0")
        connection.execute("create table core.forgotten as select 1")
        connection.execute("drop table core.rejected_lines")


@pytest.mark.parametrize(("part", "files"), [("raw", 8), ("derived", 0)])
def test_other_queries_build_everything_again(
    deliveries: HandmadeDeliveries, part: str, files: int
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    first = deliveries.build()
    change_the_queries_of_the_last_load(deliveries.database, part)
    assert deliveries.build() == replace(first, files=files)
    assert deliveries.rows("select sum(total)::varchar from core.fct_sales") == [("159.80",)]
    assert deliveries.rows("select number, files from meta.loads order by number") == [
        (1, 8),
        (2, files),
    ]
    assert deliveries.rows("from duckdb_tables() where table_name = 'forgotten'") == []
    assert deliveries.build() == NOTHING_NEW


def test_another_way_to_read_the_files_needs_every_file(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.build()
    change_the_queries_of_the_last_load(deliveries.database, "raw")
    (deliveries.folder / "tills/2025/S01_2025-03-04.csv").unlink()
    with pytest.raises(LostFilesError, match=r"1 of them cannot be found, such as S01_2025-03-04"):
        deliveries.build()
    assert len(deliveries.rows(SALES)) == 1


def test_other_rules_work_on_files_that_left_the_folder(chain: Chain, tmp_path: Path) -> None:
    database, folder = tmp_path / "loads.duckdb", tmp_path / "deliveries"
    shutil.copyfile(chain.database, database)
    change_the_queries_of_the_last_load(database, "derived")
    folder.mkdir()
    assert build(database, folder).files == 0
    assert tables_that_differ(database, chain.database) == []


def test_other_rules_and_new_files_can_arrive_together(chain: Chain, tmp_path: Path) -> None:
    database, folder = tmp_path / "loads.duckdb", tmp_path / "deliveries"
    build(database, chain.deliveries, until=date(2025, 3, 20))
    change_the_queries_of_the_last_load(database, "derived")
    later = [
        file
        for feed in ("erp", "tills", "orders", "targets")
        for file in (chain.deliveries / feed).rglob("*.*")
        if file.stem.removesuffix("_2")[-10:] > "2025-03-20"
    ]
    deliver(chain, later, folder)
    assert build(database, folder).files == len(later)
    assert tables_that_differ(database, chain.database) == []


def test_a_warehouse_of_an_older_program_is_loaded_again(deliveries: HandmadeDeliveries) -> None:
    first = deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute("drop table meta.queries")
        connection.execute("alter table meta.loads add column queries varchar")
    assert deliveries.build() == first
    assert deliveries.rows("select number from meta.loads order by number") == [(1,), (2,)]


def test_two_files_cannot_have_the_same_name(deliveries: HandmadeDeliveries) -> None:
    deliveries.write("tills/2024/S01_2025-01-02.csv", "")
    with pytest.raises(AmbiguousFileError, match=r"tills/2025/S01_2025-01-02\.csv have the same"):
        deliveries.build()


def test_a_folder_that_does_not_exist_is_an_error_even_with_a_warehouse(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.build()
    shutil.rmtree(deliveries.folder)
    with pytest.raises(MissingFeedError, match="there is no folder"):
        deliveries.build()


def test_a_change_in_the_registers_reaches_only_the_sales_it_moves(
    deliveries: HandmadeDeliveries,
) -> None:
    for day in ("04", "05", "06"):
        line = till_line(sold_at=f"{day}/03/2025 10:22", customer="C00042")
        deliveries.till_file(f"S01_2025-03-{day}.csv", line, total="159,80")
    deliveries.build()
    changed = customer(rep="R02", changed_on="2025-03-06")
    deliveries.register("customers", "2025-03-06", changed)
    assert deliveries.build() == Load(files=1, units=2, checked=EVERY_CHECK)
    assert deliveries.rows("select sold_on, customer_key from core.fct_sales order by all") == [
        (date(2025, 3, 4), "C00042@2024-01-01"),
        (date(2025, 3, 5), "C00042@2024-01-01"),
        (date(2025, 3, 6), "C00042@2025-03-06"),
    ]
