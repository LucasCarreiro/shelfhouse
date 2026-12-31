from datetime import date, datetime
from decimal import Decimal

import pytest

from handmade import HEADER, HandmadeDeliveries, till_line
from shelfhouse.warehouse import FailedCheckError

SALES = """
    select sold_on, sold_at, product_code, customer_code, quantity, unit_price, total, flags
    from core.fct_sales
"""
OUTCOMES = (
    "select row_number, outcome, rejected_for from staging.till_lines order by file, row_number"
)


def test_a_good_line_is_loaded_as_it_is(deliveries: HandmadeDeliveries) -> None:
    line = till_line(product="020002", quantity="1", unit_price="1.249,90", total="1.249,90")
    deliveries.till_file("S01_2025-03-04.csv", line, total="1.249,90")
    assert deliveries.built_rows(SALES) == [
        (
            date(2025, 3, 4),
            datetime(2025, 3, 4, 10, 22),
            "020002",
            None,
            1,
            Decimal("1249.90"),
            Decimal("1249.90"),
            [],
        )
    ]


@pytest.mark.parametrize(
    ("written", "sold_at", "flags"),
    [
        ("04/03/2025 10:22", datetime(2025, 3, 4, 10, 22), []),
        ("03/04/2025 10:22", datetime(2025, 3, 4, 10, 22), ["month_first_date"]),
        ("01/01/2000 00:07", None, ["wrong_clock"]),
        ("31/02/2025 10:22", None, ["wrong_clock"]),
        ("", None, ["wrong_clock"]),
    ],
)
def test_the_name_of_the_file_decides_the_day(
    deliveries: HandmadeDeliveries, written: str, sold_at: datetime | None, flags: list[str]
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(sold_at=written), total="159,80")
    assert deliveries.built_rows("select sold_on, sold_at, flags from core.fct_sales") == [
        (date(2025, 3, 4), sold_at, flags)
    ]


@pytest.mark.parametrize(
    ("changes", "quantity", "unit_price", "flags"),
    [
        ({"unit_price": "7990"}, 2, "79.90", ["price_without_decimals"]),
        (
            {"quantity": "1", "unit_price": "1680", "discount": "2,52", "total": "14,28"},
            1,
            "16.80",
            ["price_without_decimals"],
        ),
        ({"quantity": ""}, 2, "79.90", ["missing_quantity"]),
        ({"quantity": "", "total": "-79,90"}, -1, "79.90", ["missing_quantity"]),
        ({"quantity": "", "discount": "9,80", "total": "150,00"}, 2, "79.90", ["missing_quantity"]),
    ],
)
def test_amounts_are_repaired_when_the_total_proves_them(
    deliveries: HandmadeDeliveries,
    changes: dict[str, str],
    quantity: int,
    unit_price: str,
    flags: list[str],
) -> None:
    line = till_line(**changes)
    deliveries.till_file("S01_2025-03-04.csv", line, total=line.rpartition(";")[2])
    assert deliveries.built_rows("select quantity, unit_price, flags from core.fct_sales") == [
        (quantity, Decimal(unit_price), flags)
    ]


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"quantity": "", "total": ""}, "unreadable_amounts"),
        ({"quantity": "", "total": "100,00"}, "unreadable_amounts"),
        ({"unit_price": "79.90"}, "unreadable_amounts"),
        ({"discount": ""}, "unreadable_amounts"),
        ({"total": "159,81"}, "wrong_total"),
        ({"product": ""}, "missing_product"),
        ({"receipt": "00A1"}, "unreadable_receipt"),
    ],
)
def test_lines_without_proof_are_rejected_with_the_reason(
    deliveries: HandmadeDeliveries, changes: dict[str, str], reason: str
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(**changes), total="159,80")
    assert deliveries.built_rows("select row_number, rejected_for from core.rejected_lines") == [
        (2, reason)
    ]
    assert deliveries.rows(SALES) == []


def test_equal_copies_count_once_and_different_copies_never(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.till_file(
        "S01_2025-03-04.csv",
        till_line(),
        till_line(),
        till_line(),
        till_line(line="2"),
        till_line(line="3"),
        till_line(line="3", quantity="1", total="79,90"),
        announced=3,
        total="479,40",
    )
    assert deliveries.built_rows(OUTCOMES) == [
        (2, "sale", None),
        (3, "repeated", None),
        (4, "repeated", None),
        (5, "sale", None),
        (6, "rejected", "conflicting_copies"),
        (7, "rejected", "conflicting_copies"),
    ]
    assert deliveries.rows("select finding, line from core.findings order by line") == [
        ("repeated_line", 1),
        ("conflicting_copies", 3),
    ]


def test_receipt_numbers_start_again_every_day_and_in_every_till(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), till_line(till="2"), total="319,60")
    deliveries.till_file(
        "S01_2025-03-05.csv", till_line(sold_at="05/03/2025 10:22"), total="159,80"
    )
    assert deliveries.built_rows("select document from core.fct_sales order by document") == [
        ("S01-2025-03-04-1-0001",),
        ("S01-2025-03-04-2-0001",),
        ("S01-2025-03-05-1-0001",),
    ]


@pytest.mark.parametrize("written", ["C00042", "c00042", "C-00042", " C00042 ", "00042", "42"])
def test_customer_codes_have_one_spelling(deliveries: HandmadeDeliveries, written: str) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(customer=written), total="159,80")
    flags = [] if written == "C00042" else ["customer_code_format"]
    assert deliveries.built_rows("select customer_code, flags from core.fct_sales") == [
        ("C00042", flags)
    ]


def test_a_sale_of_something_nobody_registered_is_still_a_sale(
    deliveries: HandmadeDeliveries,
) -> None:
    line = till_line(product="99", customer="C00777")
    deliveries.till_file("S01_2025-03-04.csv", line, total="159,80")
    assert deliveries.built_rows("select product_code, total, flags from core.fct_sales") == [
        ("000099", Decimal("159.80"), ["lost_zeros", "unknown_product", "unknown_customer"])
    ]


def test_a_customer_code_that_makes_no_sense_is_kept(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(customer="Amber"), total="159,80")
    assert deliveries.built_rows("select customer_code, flags from core.fct_sales") == [
        ("Amber", ["unknown_customer"])
    ]


def test_receipts_of_the_training_mode_are_not_sales(deliveries: HandmadeDeliveries) -> None:
    training = till_line(cashier="TRAIN", receipt="0002")
    deliveries.till_file("S01_2025-03-04.csv", till_line(), training, announced=1, total="159,80")
    assert deliveries.built_rows(OUTCOMES) == [(2, "sale", None), (3, "training", None)]


@pytest.mark.parametrize("length", [0, 40, len(HEADER) + 1, len(HEADER) + 40, 330, -4])
def test_a_cut_file_gives_way_to_the_complete_one(
    deliveries: HandmadeDeliveries, length: int
) -> None:
    lines = [till_line(receipt=f"{number:04d}") for number in range(1, 5)]
    deliveries.till_file("S01_2025-03-04.csv", *lines, total="639,20")
    whole = (deliveries.folder / "tills/2025/S01_2025-03-04.csv").read_text("utf-8")
    deliveries.write("tills/2025/S01_2025-03-04.csv", whole[:length])
    deliveries.write("tills/2025/S01_2025-03-04_2.csv", whole)
    assert deliveries.built_rows(
        "select file, count(*), sum(total) from core.fct_sales group by file"
    ) == [("S01_2025-03-04_2.csv", 4, Decimal("639.20"))]
    assert deliveries.rows("select finding, outcome, file from core.findings") == [
        ("cut_file", "superseded", "S01_2025-03-04.csv")
    ]


def test_a_complete_file_wins_over_a_later_cut_one(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.write("tills/2025/S01_2025-03-04_2.csv", f"{HEADER}\n{till_line()[:50]}")
    assert deliveries.built_rows("select file from core.fct_sales") == [("S01_2025-03-04.csv",)]


def test_a_cut_file_that_never_came_again_keeps_its_whole_lines(
    deliveries: HandmadeDeliveries,
) -> None:
    second = till_line(receipt="0002")
    deliveries.write("tills/2025/S01_2025-03-04.csv", f"{HEADER}\n{till_line()}\n{second[:-9]}")
    assert deliveries.built_rows(OUTCOMES) == [
        (2, "sale", None),
        (3, "rejected", "unreadable_amounts"),
    ]
    assert ("cut_file", "incomplete") in deliveries.rows(
        "select finding, outcome from core.findings"
    )


def test_a_file_cut_in_the_header_does_not_stop_the_build(deliveries: HandmadeDeliveries) -> None:
    deliveries.write("tills/2025/S01_2025-03-04.csv", HEADER[:40])
    assert deliveries.built_rows("select finding, outcome from core.findings") == [
        ("cut_file", "incomplete")
    ]


def test_a_file_that_disagrees_with_its_own_total_stops_the_build(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="200,00")
    with pytest.raises(
        FailedCheckError, match=r"till_files_match_their_totals: 1 row\b"
    ) as failure:
        deliveries.build()
    assert "S01_2025-03-04.csv" in str(failure.value)


def test_columns_in_another_order_stop_the_build(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    name = "tills/2025/S01_2025-03-04.csv"
    content = (deliveries.folder / name).read_text("utf-8")
    deliveries.write(name, content.replace("quantity;unit_price", "unit_price;quantity"))
    with pytest.raises(FailedCheckError, match="expected=quantity, found=unit_price"):
        deliveries.build()
