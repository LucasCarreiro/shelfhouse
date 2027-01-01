import shutil
from dataclasses import replace
from pathlib import Path

import duckdb
import pytest

from comparing import tables_that_differ
from conftest import Chain
from handmade import HandmadeDeliveries, order_event, till_line
from shelfhouse.deliveries import MissingFeedError
from shelfhouse.models import (
    LAYERS,
    SQL,
    BrokenModelError,
    fingerprints,
    load_models,
    names_that_need_sales,
    read_macros,
    read_queries,
    tables_read_by,
)
from shelfhouse.warehouse import FailedCheckError, build, run_checks


def test_each_table_is_built_after_the_tables_it_reads() -> None:
    built: set[str] = set()
    for model in load_models():
        assert model.reads <= built
        built.add(model.name)
    assert len(built) == sum(len(list(read_queries(SQL / layer))) for layer in LAYERS)


def test_layers_only_read_themselves_and_the_layer_below() -> None:
    allowed = {
        "raw": set(),
        "staging": {"raw", "staging"},
        "core": {"staging", "core"},
        "marts": {"core", "marts"},
    }
    for model in load_models():
        assert {name.partition(".")[0] for name in model.reads} <= allowed[model.layer], model.name


def test_the_dimensions_with_a_history_are_ready_before_any_sale() -> None:
    need_sales = names_that_need_sales(load_models())
    assert {"core.fct_sales", "core.dim_date", "staging.till_files"} <= need_sales
    assert not need_sales & {"core.dim_customer", "core.dim_product", "staging.record_versions"}


def test_each_query_and_macro_changes_one_of_the_fingerprints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    models = load_models()
    usual = fingerprints(models)
    seen = {usual}
    for position, model in enumerate(models):
        changed = replace(model, query=f"{model.query} limit 1")
        found = fingerprints([*models[:position], changed, *models[position + 1 :]])
        assert (found.raw == usual.raw) == (model.layer != "raw")
        assert (found.derived == usual.derived) == (model.layer == "raw")
        seen.add(found)
    for layer in ("raw", "staging"):
        others = {name: text for name, text in read_macros().items() if name != layer}
        monkeypatch.setattr("shelfhouse.models.read_macros", lambda macros=others: macros)
        found = fingerprints(models)
        assert (found.raw == usual.raw) == (layer != "raw")
        assert (found.derived == usual.derived) == (layer == "raw")
        monkeypatch.undo()
    assert len(seen) == len(models) + 1


def test_reading_ignores_names_defined_inside_the_query() -> None:
    query = """
        with recent as (select * from staging.a where day in (select day from core.b))
        select * from recent left join raw.c using (id)
    """
    with duckdb.connect() as parser:
        assert tables_read_by(query, parser) == {"staging.a", "core.b", "raw.c"}


def test_a_query_that_cannot_be_read_is_reported() -> None:
    with duckdb.connect() as parser, pytest.raises(BrokenModelError, match="syntax error"):
        tables_read_by("select from where", parser)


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
    for feed in ("erp", "tills", "orders", "targets"):
        shutil.copytree(chain.deliveries / feed, tmp_path / "deliveries" / feed)
    build(tmp_path / "other.duckdb", tmp_path / "deliveries")
    assert tables_that_differ(tmp_path / "other.duckdb", chain.database) == []


def test_registers_lose_the_marks_of_the_keyboard(deliveries: HandmadeDeliveries) -> None:
    assert deliveries.built_rows(
        """
        select product_code, category
        from core.dim_product
        where product_code is not null
        order by product_code
        """
    ) == [("010001", "Cookware"), ("020002", "Tableware")]


def test_a_failed_check_leaves_the_previous_warehouse(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.build()
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z", rep="R99"))
    with pytest.raises(FailedCheckError, match="sales_point_to_the_dimensions"):
        deliveries.build()
    assert deliveries.rows("select channel from core.fct_sales") == [("till",)]
    assert deliveries.rows("select count(*) from raw.order_events") == [(0,)]


def test_a_code_registered_twice_stops_the_build(deliveries: HandmadeDeliveries) -> None:
    deliveries.register(
        "products",
        "2025-03-04",
        "010001,Pan,Cookware,1.00,2025-01-01",
        "10001,Pot,Cookware,2.00,2025-01-01",
    )
    with pytest.raises(
        FailedCheckError, match="register=products, code=010001, exported_on=2025-03-04, copies=2"
    ):
        deliveries.build()


def test_a_register_with_other_columns_stops_the_build(deliveries: HandmadeDeliveries) -> None:
    deliveries.write("erp/2025/reps_2025-03-04.csv", "code,store,name\nR01,S01,Bento\nTOTAL,1\n")
    with pytest.raises(FailedCheckError, match="expected=code,name,store, found=code,store,name"):
        deliveries.build()


@pytest.mark.parametrize("content", ["", "code,na", "code,name,store\nR01,Bento Paiva,S0"])
def test_a_cut_register_does_not_stop_the_build(
    deliveries: HandmadeDeliveries, content: str
) -> None:
    deliveries.write("erp/2025/reps_2025-03-04.csv", content)
    assert deliveries.built_rows("select rep_key from core.dim_rep order by rep_key") == [
        ("R01",),
        ("R02",),
        ("no-rep",),
    ]


@pytest.mark.parametrize(
    ("file", "feed"),
    [
        ("erp/2025/reps_2025-01-02.csv", r"erp/\*/reps_\*\.csv"),
        ("tills/2025/S01_2025-01-02.csv", r"tills/\*/\*\.csv"),
        ("orders/orders_2025-01-02.jsonl", r"orders/\*\.jsonl"),
        ("targets/targets_2025-01-02.csv", r"targets/targets_\*\.csv"),
    ],
)
def test_a_missing_feed_is_named(deliveries: HandmadeDeliveries, file: str, feed: str) -> None:
    (deliveries.folder / file).unlink()
    with pytest.raises(MissingFeedError, match=feed):
        deliveries.build()


def test_a_till_file_with_an_unknown_name_stops_the_build(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("export.csv", till_line(), total="159,80")
    with pytest.raises(duckdb.Error, match=r"no store and day in the name of export\.csv"):
        deliveries.build()


BREAKS = {
    "every_order_line_has_one_outcome": "delete from staging.order_lines",
    "every_till_row_has_one_outcome": "insert into staging.till_lines from staging.till_lines",
    "marts_add_up_to_the_sales": "delete from marts.product_classes where position = 1",
    "register_files_have_the_known_columns": (
        "update raw.stores set code = 'store' where row_number = 1"
    ),
    "registers_have_unique_codes": "insert into staging.reps from staging.reps",
    "sales_add_up": "update core.fct_sales set total = total + 1",
    "sales_are_unique": "insert into core.fct_sales from core.fct_sales",
    "sales_point_to_the_dimensions": "delete from core.dim_date",
    "sales_use_the_version_of_their_day": "update core.dim_customer set valid_from = '2025-12-01'",
    "target_sheets_have_the_known_columns": (
        "update raw.targets set first_month = '01/2025' where row_number = 1"
    ),
    "targets_belong_to_one_rep": "insert into staging.target_cells from staging.target_cells",
    "till_files_have_the_known_columns": (
        "update raw.till_rows set total = 'amount' where row_number = 1"
    ),
    "till_files_match_their_totals": "update staging.till_lines set total = total + 1",
    "versions_follow_each_other": "insert into core.dim_product from core.dim_product",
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
        with pytest.raises(FailedCheckError, match=f"(?m)^{check}: "):
            run_checks(connection)


@pytest.mark.parametrize(
    ("change", "check", "rows"),
    [
        ("core.fct_sales set customer_key = null", "sales_use_the_version_of_their_day", 2),
        (
            "core.fct_sales set customer_key = 'unregistered'",
            "sales_use_the_version_of_their_day",
            1,
        ),
        ("core.fct_sales set product_key = null", "sales_use_the_version_of_their_day", 2),
        ("core.fct_sales set store_key = 'S99'", "sales_point_to_the_dimensions", 2),
        ("core.fct_sales set rep_key = null", "sales_point_to_the_dimensions", 2),
        ("core.dim_customer set valid_to = valid_from", "versions_follow_each_other", 1),
        ("marts.rep_results set sold = 0", "marts_add_up_to_the_sales", 1),
        ("marts.rep_results set month = '2024-01-01'", "marts_add_up_to_the_sales", 2),
        ("marts.customer_purchases set total = 0", "marts_add_up_to_the_sales", 1),
        ("staging.target_cells set rep_code = 'R99'", "targets_belong_to_one_rep", 3),
    ],
)
def test_keys_and_versions_are_checked_from_every_side(
    deliveries: HandmadeDeliveries, change: str, check: str, rows: int
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(product="000099"), total="159,80")
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z"))
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute(f"update {change}")
        broken = connection.execute((SQL / "checks" / f"{check}.sql").read_text("utf-8")).fetchall()
    assert len(broken) == rows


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
