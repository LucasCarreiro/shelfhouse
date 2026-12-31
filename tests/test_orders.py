from datetime import date, datetime
from decimal import Decimal

import pytest

from handmade import HandmadeDeliveries, order_event

SALES = "select document, sold_on, sold_at, quantity, total, flags from core.fct_sales"
EVENTS = "select event_id, outcome, event_flag from staging.order_events order by file, row_number"


def test_only_invoiced_orders_are_sales(deliveries: HandmadeDeliveries) -> None:
    deliveries.order_file(
        "2025-03-04",
        order_event("A-1", "2025-03-04T12:00:00Z", "placed"),
        order_event("B-1", "2025-03-04T12:00:00Z", "invoiced"),
        order_event("C-1", "2025-03-04T12:00:00Z", "cancelled"),
        order_event("D-1", "2025-03-04T12:00:00Z", "returned"),
    )
    assert deliveries.built_rows("select document from core.fct_sales") == [("B",)]
    assert [outcome for _, outcome, _ in deliveries.rows(EVENTS)] == [
        "open",
        "sale",
        "cancelled",
        "rejected",
    ]
    assert deliveries.rows("select document, rejected_for from core.rejected_lines") == [
        ("D", "unknown_status")
    ]


def test_the_last_version_sent_wins_even_when_it_arrives_first(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.order_file("2025-03-05", order_event("A-2", "2025-03-05T12:00:00Z", quantity=10))
    deliveries.order_file("2025-03-07", order_event("A-1", "2025-03-04T12:00:00Z", quantity=6))
    assert deliveries.built_rows("select quantity from core.fct_sales") == [(10,)]
    assert deliveries.rows(EVENTS) == [("A-2", "sale", None), ("A-1", "superseded", "late_event")]


def test_an_order_cancelled_after_the_invoice_is_not_a_sale(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z"))
    deliveries.order_file("2025-03-07", order_event("A-2", "2025-03-07T12:00:00Z", "cancelled"))
    assert deliveries.built_rows(SALES) == []


def test_an_event_delivered_twice_counts_once(deliveries: HandmadeDeliveries) -> None:
    event = order_event("A-1", "2025-03-05T12:00:00Z")
    deliveries.order_file("2025-03-05", event, event)
    deliveries.order_file("2025-03-06", event)
    assert deliveries.built_rows("select count(*), sum(quantity) from core.fct_sales") == [(1, 6)]
    assert [flag for _, _, flag in deliveries.rows(EVENTS)] == [
        None,
        "repeated_event",
        "repeated_event",
    ]


def test_the_day_of_the_sale_is_the_day_at_the_company(deliveries: HandmadeDeliveries) -> None:
    deliveries.order_file("2025-03-31", order_event("A-1", "2025-04-01T01:30:00Z"))
    assert deliveries.built_rows(SALES) == [
        ("A", date(2025, 3, 31), datetime(2025, 3, 31, 22, 30), 6, Decimal("479.40"), [])
    ]


@pytest.mark.parametrize(
    ("written", "price", "flags"),
    [
        (79.9, "79.90", []),
        (80, "80.00", []),
        ("79,90", "79.90", ["decimal_comma"]),
        ("1.249,90", "1249.90", ["decimal_comma"]),
    ],
)
def test_prices_come_as_numbers_or_as_text_with_a_comma(
    deliveries: HandmadeDeliveries, written: object, price: str, flags: list[str]
) -> None:
    event = order_event("A-1", "2025-03-05T12:00:00Z", unit_price=written)
    deliveries.order_file("2025-03-05", event)
    assert deliveries.built_rows("select unit_price, flags from core.fct_sales") == [
        (Decimal(price), flags)
    ]


@pytest.mark.parametrize(("quantity", "unit_price"), [(None, 79.9), (6, "about 80"), (6, None)])
def test_order_lines_without_amounts_are_rejected(
    deliveries: HandmadeDeliveries, quantity: int | None, unit_price: object
) -> None:
    event = order_event("A-1", "2025-03-05T12:00:00Z", quantity=quantity, unit_price=unit_price)
    deliveries.order_file("2025-03-05", event)
    assert deliveries.built_rows(
        "select document, line, rejected_for from core.rejected_lines"
    ) == [("A", 1, "unreadable_amounts")]
    assert deliveries.rows(SALES) == []


def test_an_order_without_a_customer_is_a_sale_with_a_flag(deliveries: HandmadeDeliveries) -> None:
    event = order_event("A-1", "2025-03-05T12:00:00Z", customer=None)
    deliveries.order_file("2025-03-05", event)
    assert deliveries.built_rows("select customer_code, flags from core.fct_sales") == [
        (None, ["unknown_customer"])
    ]


def test_orders_without_a_number_are_all_rejected(deliveries: HandmadeDeliveries) -> None:
    events = [order_event(f"{name}-1", "2025-03-05T12:00:00Z", number=None) for name in "AB"]
    deliveries.order_file("2025-03-05", *events)
    assert deliveries.built_rows(
        "select row_number, rejected_for from core.rejected_lines order by row_number"
    ) == [(1, "missing_number"), (2, "missing_number")]


def test_the_same_event_number_in_two_orders_is_not_a_repetition(
    deliveries: HandmadeDeliveries,
) -> None:
    events = [order_event("1", "2025-03-05T12:00:00Z", number=name) for name in "AB"]
    deliveries.order_file("2025-03-05", *events)
    assert len(deliveries.built_rows(SALES)) == 2


def test_events_without_a_number_of_their_own_are_not_repetitions(
    deliveries: HandmadeDeliveries,
) -> None:
    events = [
        order_event("A-1", "2025-03-05T12:00:00Z", quantity=6) | {"event_id": None},
        order_event("A-2", "2025-03-05T13:00:00Z", quantity=10) | {"event_id": None},
    ]
    deliveries.order_file("2025-03-05", *events)
    assert deliveries.built_rows("select quantity from core.fct_sales") == [(10,)]


def test_an_invoice_without_a_date_is_rejected(deliveries: HandmadeDeliveries) -> None:
    event = order_event("A-1", "2025-03-05T12:00:00Z", invoiced_at=None)
    deliveries.order_file("2025-03-05", event)
    assert deliveries.built_rows("select document, rejected_for from core.rejected_lines") == [
        ("A", "missing_date")
    ]
