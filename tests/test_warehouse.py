import shutil
from pathlib import Path

import duckdb
import pytest

from conftest import Chain
from handmade import HandmadeDeliveries, order_event, till_line
from shelfhouse.warehouse import (
    LAYERS,
    SQL,
    BrokenModelError,
    FailedCheckError,
    MissingFeedError,
    build,
    load_models,
    read_queries,
    run_checks,
    tables_read_by,
)


def test_each_table_is_built_after_the_tables_it_reads() -> None:
    built: set[str] = set()
    for model in load_models():
        assert model.reads <= built
        built.add(model.name)
    assert len(built) == sum(len(list(read_queries(SQL / layer))) for layer in LAYERS)


def test_layers_only_read_themselves_and_the_layer_below() -> None:
    allowed = {"raw": set(), "staging": {"raw", "staging"}, "core": {"staging", "core"}}
    for model in load_models():
        assert {name.partition(".")[0] for name in model.reads} <= allowed[model.layer], model.name


def test_reading_ignores_names_defined_inside_the_query() -> None:
    query = """
        with recent as (select * from staging.a where day in (select day from core.b))
        select * from recent left join raw.c using (id)
    """
    assert tables_read_by(query) == {"staging.a", "core.b", "raw.c"}


def test_a_query_that_cannot_be_read_is_reported() -> None:
    with pytest.raises(BrokenModelError, match="syntax error"):
        tables_read_by("select from where")


def test_raw_rows_keep_the_number_of_their_line_in_the_file(
    chain: Chain, warehouse: duckdb.DuckDBPyConnection
) -> None:
    numbered = warehouse.execute(
        "select file, row_number, concat_ws(';', till, receipt, line, total) from raw.till_rows"
    ).fetchall()
    written = {}
    for path in (chain.deliveries / "tills").rglob("*.csv"):
        for number, line in enumerate(path.read_text("utf-8").splitlines(), start=1):
            fields = line.split(";")
            if len(fields) == 13:
                written[path.name, number] = ";".join(
                    fields[position] for position in (1, 3, 4, 12)
                )
    loaded = {(file, number): text for file, number, text in numbered}
    assert len(written) > 10_000
    assert {
        place for place, text in written.items() if loaded[place].strip(";") != text.strip(";")
    } == set()


def test_the_answer_key_is_not_needed_to_build(chain: Chain, tmp_path: Path) -> None:
    for feed in ("erp", "tills", "orders"):
        shutil.copytree(chain.deliveries / feed, tmp_path / "deliveries" / feed)
    build(tmp_path / "other.duckdb", tmp_path / "deliveries")
    with duckdb.connect(tmp_path / "other.duckdb") as connection:
        connection.execute(f"attach '{chain.database}' as first (read_only)")
        for table in ("fct_sales", "rejected_lines", "findings"):
            assert connection.execute(
                f"""
                select count(*) from (
                    (from core.{table} except all from first.core.{table})
                    union all
                    (from first.core.{table} except all from core.{table})
                )
                """
            ).fetchall() == [(0,)]


def test_building_twice_gives_the_same_tables(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file(
        "S01_2025-03-04.csv", till_line(), till_line(), announced=1, total="159,80"
    )
    query = "select * from core.fct_sales"
    assert deliveries.built_rows(query) == deliveries.built_rows(query)


def test_registers_lose_the_marks_of_the_keyboard(deliveries: HandmadeDeliveries) -> None:
    assert deliveries.built_rows(
        "select product_code, category from staging.products order by product_code"
    ) == [("010001", "Cookware"), ("020002", "Tableware")]


def test_a_failed_check_leaves_the_previous_warehouse(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.build()
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z", rep="R99"))
    with pytest.raises(FailedCheckError, match="sales_name_known_stores_and_reps"):
        deliveries.build()
    assert deliveries.rows("select channel from core.fct_sales") == [("till",)]
    assert deliveries.rows("select count(*) from raw.order_events") == [(0,)]


def test_a_code_registered_twice_stops_the_build(deliveries: HandmadeDeliveries) -> None:
    deliveries.write(
        "erp/products.csv",
        "code,name,category,list_price\n010001,Pan,Cookware,1.00\n10001,Pot,Cookware,2.00\n",
    )
    with pytest.raises(FailedCheckError, match="register=products, code=010001, copies=2"):
        deliveries.build()


@pytest.mark.parametrize("feed", ["erp/reps.csv", "tills", "orders"])
def test_a_missing_feed_is_named(deliveries: HandmadeDeliveries, feed: str) -> None:
    (deliveries.folder / feed).rename(deliveries.folder / "elsewhere")
    with pytest.raises(MissingFeedError, match=feed):
        deliveries.build()


def test_a_till_file_with_an_unknown_name_stops_the_build(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("export.csv", till_line(), total="159,80")
    with pytest.raises(duckdb.Error, match=r"no store and day in the name of export\.csv"):
        deliveries.build()


BREAKS = {
    "every_order_line_has_one_outcome": "delete from staging.order_lines",
    "every_till_row_has_one_outcome": "insert into staging.till_lines from staging.till_lines",
    "registers_have_unique_codes": "insert into staging.reps from staging.reps",
    "sales_add_up": "update core.fct_sales set total = total + 1",
    "sales_are_unique": "insert into core.fct_sales from core.fct_sales",
    "sales_name_known_stores_and_reps": "delete from staging.stores",
    "till_files_have_the_known_columns": (
        "update raw.till_rows set total = 'amount' where row_number = 1"
    ),
    "till_files_match_their_totals": "update staging.till_lines set total = total + 1",
}


def test_there_is_a_break_for_every_check() -> None:
    assert BREAKS.keys() == {name for name, _ in read_queries(SQL / "checks")}


@pytest.mark.parametrize("check", BREAKS)
def test_each_check_catches_what_it_is_for(deliveries: HandmadeDeliveries, check: str) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z"))
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        assert run_checks(connection) == len(BREAKS)
        connection.execute(BREAKS[check])
        with pytest.raises(FailedCheckError, match=f"^{check}: "):
            run_checks(connection)


def test_every_till_row_ends_in_one_place(warehouse: duckdb.DuckDBPyConnection) -> None:
    outcomes = dict(
        warehouse.execute(
            "select outcome, count(*) from staging.till_lines group by all"
        ).fetchall()
    )
    assert outcomes.keys() == {"sale", "repeated", "superseded", "training", "rejected"}
    delivered = warehouse.execute(
        "select count(*) from raw.till_rows where row_number > 1 and record is distinct from 'T'"
    ).fetchone()
    assert delivered == (sum(outcomes.values()),)
