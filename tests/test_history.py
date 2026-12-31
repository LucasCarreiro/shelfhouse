from datetime import date
from decimal import Decimal

import pytest

from handmade import HandmadeDeliveries, customer, order_event, till_line

OPEN = date(9999, 12, 31)
VERSIONS = """
    select rep_key, status, valid_from, valid_to
    from core.dim_customer
    where customer_code = 'C00042'
    order by valid_from
"""
SALES = "select sold_on, customer_key, flags from core.fct_sales order by sold_on"


def test_a_customer_has_a_version_for_each_rep(deliveries: HandmadeDeliveries) -> None:
    deliveries.register("customers", "2025-03-03", customer())
    deliveries.register("customers", "2025-03-04", customer(rep="R02", changed_on="2025-03-04"))
    deliveries.register("customers", "2025-03-05", customer(rep="R02", changed_on="2025-03-04"))
    assert deliveries.built_rows(VERSIONS) == [
        ("R01", "active", date(2024, 1, 1), date(2025, 3, 4)),
        ("R02", "active", date(2025, 3, 4), OPEN),
    ]


def test_sales_keep_the_version_of_their_day(deliveries: HandmadeDeliveries) -> None:
    deliveries.register("customers", "2025-03-04", customer(rep="R02", changed_on="2025-03-04"))
    for day in ("03", "04"):
        line = till_line(sold_at=f"{day}/03/2025 10:22", customer="C00042")
        deliveries.till_file(f"S01_2025-03-{day}.csv", line, total="159,80")
    assert deliveries.built_rows(
        """
        select sales.sold_on, past.rep_key, present.rep_key
        from core.fct_sales as sales
        inner join core.dim_customer as past on sales.customer_key = past.customer_key
        inner join core.dim_customer as present
            on sales.customer_code = present.customer_code and present.is_current
        order by sales.sold_on
        """
    ) == [(date(2025, 3, 3), "R01", "R02"), (date(2025, 3, 4), "R02", "R02")]


@pytest.mark.parametrize(
    "changes",
    [
        {"kind": " HOTEL"},
        {"kind": "hotel "},
        {"status": "Active"},
        {"name": "Cedar Hill Hotel"},
    ],
)
def test_an_edit_that_changes_nothing_tracked_starts_no_version(
    deliveries: HandmadeDeliveries, changes: dict[str, str]
) -> None:
    deliveries.register("customers", "2025-03-04", customer(changed_on="2025-03-04", **changes))
    assert deliveries.built_rows(VERSIONS) == [("R01", "active", date(2024, 1, 1), OPEN)]


@pytest.mark.parametrize("changes", [{"kind": "Clinic"}, {"status": "inactive"}])
def test_the_kind_and_the_status_have_versions_too(
    deliveries: HandmadeDeliveries, changes: dict[str, str]
) -> None:
    deliveries.register("customers", "2025-03-04", customer(changed_on="2025-03-04", **changes))
    assert [row[2] for row in deliveries.built_rows(VERSIONS)] == [
        date(2024, 1, 1),
        date(2025, 3, 4),
    ]


def test_everything_else_is_as_it_is_now(deliveries: HandmadeDeliveries) -> None:
    deliveries.register("stores", "2025-03-04", "S01,Porto Novo,Coast,True")
    deliveries.register("reps", "2025-03-04", "R01,Bento Queiroz,S01")
    deliveries.register(
        "products", "2025-03-04", "010001,Steel saucepan,Tableware,79.90,2025-03-04"
    )
    assert deliveries.built_rows("select town from core.dim_store") == [("Porto Novo",)]
    assert deliveries.rows("select rep_name from core.dim_rep order by rep_key") == [
        ("Bento Queiroz",),
        ("Aline Guedes",),
        ("Sold in the store",),
    ]
    assert deliveries.rows(
        """
        select product_name, category, valid_from
        from core.dim_product
        where product_code = '010001'
        """
    ) == [("Steel saucepan", "Tableware", date(2024, 3, 1))]


def test_a_corrected_name_is_corrected_in_every_version(deliveries: HandmadeDeliveries) -> None:
    deliveries.register("customers", "2025-03-04", customer(rep="R02", changed_on="2025-03-04"))
    deliveries.register(
        "customers",
        "2025-03-05",
        customer(name="Cedar Hill Hotel", rep="R02", changed_on="2025-03-05"),
    )
    assert deliveries.built_rows(
        "select customer_name from core.dim_customer where customer_code = 'C00042'"
    ) == [("Cedar Hill Hotel",), ("Cedar Hill Hotel",)]


def test_a_cut_register_ends_nothing_and_the_record_keeps_the_date(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.register("customers", "2025-03-03", customer())
    deliveries.register("customers", "2025-03-04", announced=1)
    deliveries.register("customers", "2025-03-05", customer(rep="R02", changed_on="2025-03-04"))
    assert deliveries.built_rows(VERSIONS) == [
        ("R01", "active", date(2024, 1, 1), date(2025, 3, 4)),
        ("R02", "active", date(2025, 3, 4), OPEN),
    ]
    assert deliveries.rows("select finding, outcome, file from core.findings") == [
        ("cut_register", "ignored", "customers_2025-03-04.csv")
    ]


@pytest.mark.parametrize("changed_on", ["2025-01-01", "2025-01-02", "2025-03-06"])
def test_a_date_that_cannot_be_right_gives_way_to_the_night(
    deliveries: HandmadeDeliveries, changed_on: str
) -> None:
    deliveries.register("customers", "2025-03-05", customer(rep="R02", changed_on=changed_on))
    assert [row[2] for row in deliveries.built_rows(VERSIONS)] == [
        date(2024, 1, 1),
        date(2025, 3, 5),
    ]


def test_a_customer_that_leaves_the_register_and_comes_back(
    deliveries: HandmadeDeliveries,
) -> None:
    other = customer(code="C00043")
    deliveries.register("customers", "2025-03-03", other, customer())
    deliveries.register("customers", "2025-03-04", other)
    deliveries.register("customers", "2025-03-05", other)
    deliveries.register("customers", "2025-03-06", other, customer())
    line = till_line(sold_at="05/03/2025 10:22", customer="C00042")
    deliveries.till_file("S01_2025-03-05.csv", line, total="159,80")
    assert deliveries.built_rows(VERSIONS) == [
        ("R01", "active", date(2024, 1, 1), date(2025, 3, 4)),
        ("R01", "active", date(2025, 3, 6), OPEN),
    ]
    assert deliveries.rows(SALES) == [(date(2025, 3, 5), "unregistered", ["unknown_customer"])]


def test_a_customer_registered_late_gets_the_sales_already_loaded(
    deliveries: HandmadeDeliveries,
) -> None:
    line = till_line(sold_at="04/03/2025 10:22", customer="C00050")
    deliveries.till_file("S01_2025-03-04.csv", line, total="159,80")
    deliveries.order_file("2025-02-27", order_event("A-1", "2025-02-27T12:00:00Z", customer="C50"))
    assert deliveries.built_rows(SALES) == [
        (date(2025, 2, 27), "unregistered", ["customer_code_format", "unknown_customer"]),
        (date(2025, 3, 4), "unregistered", ["unknown_customer"]),
    ]

    newcomer = customer(code="C00050", since="2025-03-01", changed_on="2025-03-07")
    deliveries.register("customers", "2025-03-07", customer(), newcomer)
    load = deliveries.build()
    assert (load.files, load.units) == (1, 2)
    assert deliveries.rows(SALES) == [
        (date(2025, 2, 27), "unregistered", ["customer_code_format", "unknown_customer"]),
        (date(2025, 3, 4), "C00050@2025-03-01", []),
    ]
    assert deliveries.rows(
        "select outcome, file, document from core.findings where finding = 'late_registration'"
    ) == [("backdated", "customers_2025-03-07.csv", "C00050")]


def test_customers_older_than_the_warehouse_are_not_late(deliveries: HandmadeDeliveries) -> None:
    older = customer(since="2019-05-10", changed_on="2023-08-01")
    deliveries.register("customers", "2025-01-02", older)
    assert deliveries.built_rows(VERSIONS) == [("R01", "active", date(2019, 5, 10), OPEN)]
    assert deliveries.rows("select * from core.findings") == []


def test_a_night_that_arrives_late_moves_the_start_of_a_version(
    deliveries: HandmadeDeliveries,
) -> None:
    moved = customer(rep="R02")
    deliveries.register("customers", "2025-03-07", moved)
    line = till_line(sold_at="05/03/2025 10:22", customer="C00042")
    deliveries.till_file("S01_2025-03-05.csv", line, total="159,80")
    assert deliveries.built_rows(SALES) == [(date(2025, 3, 5), "C00042@2024-01-01", [])]
    deliveries.register("customers", "2025-03-05", moved)
    assert deliveries.built_rows(SALES) == [(date(2025, 3, 5), "C00042@2025-03-05", [])]


def test_prices_have_a_history_too(deliveries: HandmadeDeliveries) -> None:
    pan = "010001,Enamel saucepan,cookware,{},{}"
    deliveries.register("products", "2025-02-28", pan.format("79.90", "2024-03-01"))
    deliveries.register("products", "2025-03-01", pan.format("83.00", "2025-03-01"))
    for day, price in (("28/02", "79,90"), ("01/03", "83,00")):
        line = till_line(sold_at=f"{day}/2025 10:22", quantity="1", unit_price=price, total=price)
        name = f"S01_2025-{day[3:]}-{day[:2]}.csv"
        deliveries.till_file(name, line, total=price)
    assert deliveries.built_rows(
        """
        select sales.sold_on, sales.product_key, products.list_price
        from core.fct_sales as sales
        inner join core.dim_product as products on sales.product_key = products.product_key
        where products.list_price = sales.unit_price
        order by sales.sold_on
        """
    ) == [
        (date(2025, 2, 28), "010001@2024-03-01", Decimal("79.90")),
        (date(2025, 3, 1), "010001@2025-03-01", Decimal("83.00")),
    ]


def test_no_sale_is_lost_by_joining_every_dimension(deliveries: HandmadeDeliveries) -> None:
    deliveries.till_file(
        "S01_2025-03-04.csv",
        till_line(),
        till_line(line="2", customer="C00777", product="000099"),
        till_line(line="3", customer="42"),
        total="479,40",
    )
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z", customer=None))
    assert deliveries.built_rows(
        """
        select customers.customer_name, products.product_name, reps.rep_name, dates.weekday_name
        from core.fct_sales as sales
        inner join core.dim_customer as customers using (customer_key)
        inner join core.dim_product as products using (product_key)
        inner join core.dim_rep as reps on sales.rep_key = reps.rep_key
        inner join core.dim_store as stores on sales.store_key = stores.store_key
        inner join core.dim_date as dates on sales.sold_on = dates.day
        order by sales.sold_on, sales.line
        """
    ) == [
        ("Walk-in customer", "Enamel saucepan", "Sold in the store", "Tuesday"),
        (
            "Customer not in the register",
            "Product not in the register",
            "Sold in the store",
            "Tuesday",
        ),
        ("Amber Hill Hotel", "Enamel saucepan", "Sold in the store", "Tuesday"),
        ("Customer not in the register", "Enamel saucepan", "Bento Paiva", "Wednesday"),
    ]


def test_the_calendar_covers_the_years_with_sales(deliveries: HandmadeDeliveries) -> None:
    deliveries.order_file(
        "2025-01-02",
        order_event("A-1", "2024-12-31T12:00:00Z"),
        order_event("B-1", "2025-01-02T12:00:00Z"),
    )
    assert deliveries.built_rows(
        """
        select
            min(day),
            max(day),
            count(*),
            count(*) filter (is_working_day),
            list(day) filter (is_holiday and year = 2025)
        from core.dim_date
        """
    ) == [(date(2024, 1, 1), date(2025, 12, 31), 731, 519, [date(2025, 1, 1), date(2025, 12, 25)])]
