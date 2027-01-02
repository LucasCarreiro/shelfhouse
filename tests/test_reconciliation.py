import re
from decimal import Decimal

import duckdb
import pytest

from conftest import Chain
from handmade import HEADER, HandmadeDeliveries, order_event, till_line
from shelfhouse import warehouse
from shelfhouse.checks import FailedCheckError
from shelfhouse.grade import grade
from shelfhouse.models import AUDIT, load_models
from shelfhouse.reconciliation import Step, Total, reconcile
from shelfhouse.reports import describe_reconciliation
from shelfhouse.workshop import Workshop

TILLS = "sum of the day in the till files"


@pytest.fixture
def delivered(deliveries: HandmadeDeliveries) -> HandmadeDeliveries:
    lines = [
        till_line(),
        till_line(),
        till_line(receipt="0002", quantity="", total=""),
        till_line(receipt="0003", cashier="TRAIN"),
        till_line(receipt="0004"),
    ]
    deliveries.till_file("S01_2025-03-04.csv", lines[0], announced=3, total="479,40")
    deliveries.till_file("S01_2025-03-04_2.csv", *lines, announced=3, total="479,40")
    deliveries.order_file(
        "2025-03-05",
        order_event("A-1", "2025-03-03T12:00:00Z", "placed"),
        order_event("A-2", "2025-03-05T12:00:00Z", quantity=5),
        order_event("A-2", "2025-03-05T12:00:00Z", quantity=5),
        order_event("B-1", "2025-03-05T12:00:00Z", "cancelled", quantity=1),
        order_event("C-1", "2025-03-05T12:00:00Z", "placed", quantity=2),
        order_event("D-1", "2025-03-05T12:00:00Z", unit_price="about 80"),
    )
    for day, first, total in (
        ("2025-02-10", "9,00", "9.000,00"),
        ("2025-03-10", "8.000,00", "8.000,00"),
    ):
        deliveries.target_sheet(
            day, f"R01;;{first};2.000,00;3.000,00", totals=(total, "2.000,00", "3.000,00")
        )
    return deliveries


def test_every_line_is_followed_from_the_file_to_the_warehouse(
    delivered: HandmadeDeliveries,
) -> None:
    rows = delivered.built_rows(
        "select flow, file, step, lines, amount::varchar from audit.movements order by all"
    )
    assert rows == [
        ("orders", "orders_2025-03-05.jsonl", "cancelled", -1, "-79.90"),
        ("orders", "orders_2025-03-05.jsonl", "delivered", 6, "1518.10"),
        ("orders", "orders_2025-03-05.jsonl", "loaded", 1, "399.50"),
        ("orders", "orders_2025-03-05.jsonl", "open", -1, "-159.80"),
        ("orders", "orders_2025-03-05.jsonl", "rejected", -1, "0.00"),
        ("orders", "orders_2025-03-05.jsonl", "repeated", -1, "-399.50"),
        ("orders", "orders_2025-03-05.jsonl", "superseded", -1, "-479.40"),
        ("targets", "targets_2025-01-02.csv", "delivered", 3, "3000.00"),
        ("targets", "targets_2025-01-02.csv", "loaded", 1, "1000.00"),
        ("targets", "targets_2025-01-02.csv", "replaced", -2, "-2000.00"),
        ("targets", "targets_2025-02-10.csv", "delivered", 3, "5009.00"),
        ("targets", "targets_2025-02-10.csv", "loaded", 1, "2000.00"),
        ("targets", "targets_2025-02-10.csv", "repaired", 0, "8991.00"),
        ("targets", "targets_2025-02-10.csv", "replaced", -1, "-3000.00"),
        ("targets", "targets_2025-02-10.csv", "too_late", -1, "-9000.00"),
        ("targets", "targets_2025-03-10.csv", "delivered", 3, "13000.00"),
        ("targets", "targets_2025-03-10.csv", "loaded", 1, "3000.00"),
        ("targets", "targets_2025-03-10.csv", "too_late", -2, "-10000.00"),
        ("tills", "S01_2025-03-04.csv", "delivered", 1, "159.80"),
        ("tills", "S01_2025-03-04.csv", "superseded", -1, "-159.80"),
        ("tills", "S01_2025-03-04_2.csv", "delivered", 5, "639.20"),
        ("tills", "S01_2025-03-04_2.csv", "loaded", 2, "319.60"),
        ("tills", "S01_2025-03-04_2.csv", "rejected", -1, "0.00"),
        ("tills", "S01_2025-03-04_2.csv", "repeated", -1, "-159.80"),
        ("tills", "S01_2025-03-04_2.csv", "training", -1, "-159.80"),
    ]


def test_the_report_adds_up_the_files(delivered: HandmadeDeliveries) -> None:
    delivered.build()
    result = reconcile(delivered.database)
    assert result.problems == ()
    assert result.steps[0] == Step("tills", "delivered", 2, 6, Decimal("799.00"))
    assert result.steps[5] == Step("tills", "loaded", 1, 2, Decimal("319.60"))
    assert [step.flow for step in result.steps] == ["tills"] * 6 + ["orders"] * 7 + ["targets"] * 5
    assert result.totals[0] == Total(
        TILLS, 2, Decimal("479.40"), Decimal("319.60"), Decimal("-159.80"), "rejected lines"
    )
    printed = list(describe_reconciliation(result))
    assert re.split(r"\s{2,}", printed[1]) == ["delivered", "2", "6", "799.00"]
    assert printed[-8].endswith("rejected lines")


def test_the_difference_is_what_the_answer_key_says_is_missing(chain: Chain) -> None:
    totals = reconcile(chain.database).totals
    assert totals[0].difference == grade(chain.database, chain.deliveries).amounts.loaded_difference
    assert totals[0].difference < 0
    assert {(total.difference, total.explanation) for total in totals[1:]} == {(Decimal(0), "")}


def test_a_cut_file_has_nothing_to_be_compared_with(deliveries: HandmadeDeliveries) -> None:
    cut = "\n".join((HEADER, till_line(), "L;1;0111"))
    deliveries.write("tills/2025/S01_2025-03-04.csv", cut)
    assert deliveries.built_rows(
        f"select part, expected, found, explanation from audit.totals where total = '{TILLS}'"
        "order by part"
    ) == [
        ("S01_2025-01-02.csv", 0, 0, None),
        ("S01_2025-03-04.csv", None, Decimal("159.80"), "cut file"),
    ]
    assert reconcile(deliveries.database).totals[0].difference == 0


def test_a_total_that_disappears_is_not_an_agreement(deliveries: HandmadeDeliveries) -> None:
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute("update audit.totals set expected = null where part = '2025-01'")
    (problem,) = reconcile(deliveries.database).problems
    assert problem.startswith("totals_agree: 4 rows\n")


@pytest.mark.parametrize(
    ("change", "total", "parts"),
    [
        ("update marts.rep_results set sold = 0", "sold in rep_results", 1),
        ("update marts.rep_results set month = '2024-01-01'", "sold in rep_results", 2),
        ("delete from marts.customer_purchases", "bought in customer_purchases", 1),
        ("delete from marts.product_classes where position = 1", "sold in product_classes", 1),
        ("update marts.rep_coverage set customers = 2", "customers in rep_coverage", 3),
        ("delete from marts.customer_segments", "customers in customer_segments", 3),
        ("delete from core.dim_customer", "customers in the last register", 1),
        (
            "insert into core.dim_product by name select '3' as product_code, true as is_current",
            "products in the last register",
            1,
        ),
        ("update core.fct_sales set total = 1 where channel = 'till'", TILLS, 1),
    ],
)
def test_each_total_is_compared_with_the_one_below(
    deliveries: HandmadeDeliveries, change: str, total: str, parts: int
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z"))
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute(change)
        for model in load_models():
            if model.layer == AUDIT:
                connection.execute(f"create or replace table {model.name} as {model.query}")
        different = connection.execute(
            "select count(*) from audit.totals where total = $1 and expected <> found", [total]
        ).fetchone()
    assert different == (parts,)
    assert any("totals_agree" in problem for problem in reconcile(deliveries.database).problems)


@pytest.mark.parametrize(
    ("accident", "problem"),
    [
        ("delete from core.fct_sales where line = 2", "files_add_up_to_the_sales: 1 row"),
        ("insert into core.fct_sales from core.fct_sales", "files_add_up_to_the_sales: 1 row"),
        ("update core.fct_sales set total = 1", "files_add_up_to_the_sales: 1 row"),
        (
            "delete from core.fct_sales where line = 2;update core.fct_sales set total = 2 * total",
            "files_add_up_to_the_sales: 1 row",
        ),
    ],
)
def test_the_audit_reads_what_was_written_and_not_what_was_prepared(
    deliveries: HandmadeDeliveries, monkeypatch: pytest.MonkeyPatch, accident: str, problem: str
) -> None:
    replace_tables = warehouse.replace_tables

    def replace_with_an_accident(connection: duckdb.DuckDBPyConnection, workshop: Workshop) -> None:
        replace_tables(connection, workshop)
        connection.execute(accident)

    monkeypatch.setattr(warehouse, "replace_tables", replace_with_an_accident)
    deliveries.till_file("S01_2025-03-04.csv", till_line(), till_line(line="2"), total="319,60")
    with pytest.raises(FailedCheckError, match=problem):
        deliveries.build()
