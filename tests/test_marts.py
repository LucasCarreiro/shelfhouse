from datetime import date
from decimal import Decimal

import duckdb
import pytest

from conftest import Chain
from handmade import HandmadeDeliveries, customer, order_event, till_line
from reference import Answers

MARCH = date(2025, 3, 1)

ANSWERS = {
    "rep_results": "month, rep_key, target, target_to_date, sold",
    "rep_coverage": """
        month, rep_key, customers, with_orders, only_in_stores, without_purchases
    """,
    "product_classes": "month, position, product_code, sold, class",
    "customer_segments": """
        month, customer_code, rep_key, last_purchase_on, purchases, bought,
        recency, frequency, amount, segment
    """,
    "customer_cohorts": "cohort, month, customers, buyers, bought",
}


@pytest.fixture(scope="session")
def answers(long_chain: Chain) -> Answers:
    return Answers(long_chain.deliveries / "key", date(2024, 10, 20), date(2025, 11, 14))


@pytest.mark.parametrize("mart", ANSWERS)
def test_the_marts_agree_with_answers_calculated_from_the_key(
    long_chain: Chain, answers: Answers, mart: str
) -> None:
    with duckdb.connect(long_chain.database, read_only=True) as connection:
        found = connection.execute(f"select {ANSWERS[mart]} from marts.{mart}").fetchall()
    expected = list(getattr(answers, mart)())
    assert len(found) == len(expected) > 100
    assert set(found) ^ set(expected) == set()


def sell(deliveries: HandmadeDeliveries, day: str, *sales: tuple[str, str, str]) -> None:
    written = date.fromisoformat(day)
    lines = [
        till_line(
            receipt=f"{number:04d}",
            sold_at=f"{written:%d/%m/%Y} 10:00",
            product=product,
            customer=buyer,
            quantity="-1" if total.startswith("-") else "1",
            unit_price=total.removeprefix("-"),
            total=total,
        )
        for number, (product, buyer, total) in enumerate(sales, start=1)
    ]
    cents = sum(int(total.replace(",", "")) for _, _, total in sales)
    sign, cents = "-" if cents < 0 else "", abs(cents)
    total = f"{sign}{cents // 100},{cents % 100:02d}"
    deliveries.till_file(f"S01_{day}.csv", *lines, total=total)


def test_a_year_is_full_when_its_first_month_was_loaded_from_the_first_day(
    deliveries: HandmadeDeliveries,
) -> None:
    for night in ("2024-04-01", "2025-04-29"):
        deliveries.register("stores", night, "S01,Porto Lume,Coast,True")
    assert deliveries.built_rows(
        """
        select month, last_day, is_complete, has_full_year
        from marts.months
        where month >= '2025-02-01'
        order by month
        """
    ) == [
        (date(2025, 2, 1), date(2025, 2, 28), True, False),
        (MARCH, date(2025, 3, 31), True, True),
        (date(2025, 4, 1), date(2025, 4, 29), False, True),
    ]


def test_the_target_of_the_month_in_progress_is_the_part_that_has_passed(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.register("stores", "2025-03-14", "S01,Porto Lume,Coast,True")
    deliveries.order_file(
        "2025-03-05",
        order_event("A-1", "2025-03-05T12:00:00Z"),
        order_event("B-1", "2025-03-05T12:00:00Z", rep="R02"),
    )
    assert deliveries.built_rows(
        """
        select
            month, is_complete, rep_key, target, target_to_date, sold,
            achieved, round(achieved_to_date, 4)
        from marts.rep_results
        where month >= '2025-02-01'
        order by all
        """
    ) == [
        (date(2025, 2, 1), True, "R01", 1000, 1000, 0, 0, 0),
        (MARCH, False, "R01", 1000, Decimal("476.19"), Decimal("479.40"), 0.4794, 1.0067),
        (MARCH, False, "R02", None, None, Decimal("479.40"), None, None),
    ]


def test_a_customer_counts_for_the_rep_of_the_last_day(deliveries: HandmadeDeliveries) -> None:
    registered = [
        customer(rep="R02", changed_on="2025-03-31"),
        customer(code="C00043"),
        customer(code="C00044"),
        customer(code="C00045"),
        customer(code="C00046", status="inactive", changed_on="2025-03-10"),
    ]
    deliveries.register("customers", "2025-03-03", customer(), *registered[1:4])
    deliveries.register("customers", "2025-03-31", *registered)
    deliveries.order_file(
        "2025-03-05",
        order_event("A-1", "2025-03-05T12:00:00Z"),
        order_event("B-1", "2025-03-05T12:00:00Z", customer="C00046"),
    )
    sell(deliveries, "2025-03-06", ("010001", "C00043", "79,90"), ("010001", "C00044", "-79,90"))
    assert deliveries.built_rows(
        """
        select rep_key, customers, with_orders, only_in_stores, without_purchases, coverage
        from marts.rep_coverage
        where month = '2025-03-01'
        order by rep_key
        """
    ) == [("R01", 3, 0, 1, 2, 0), ("R02", 1, 1, 0, 0, 1)]


def test_the_class_depends_on_what_was_sold_before_the_product(
    deliveries: HandmadeDeliveries,
) -> None:
    codes = ("010001", "010002", "010003", "010004", "010005")
    register = [f"{code},Pan {code[-1]},Cookware,10.00,2024-03-01" for code in codes]
    deliveries.register("products", "2025-03-04", *register)
    sell(
        deliveries,
        "2025-03-04",
        ("010001", "", "80,00"),
        ("010002", "", "15,00"),
        ("999999", "", "5,00"),
        ("010003", "", "-7,00"),
    )
    sell(deliveries, "2024-03-31", ("010004", "", "500,00"))
    assert deliveries.built_rows(
        """
        select position, product_code, product_name, sold, share_so_far, class
        from marts.product_classes
        where month = '2025-03-01'
        order by position
        """
    ) == [
        (1, "010001", "Pan 1", 80, 0.8, "A"),
        (2, "010002", "Pan 2", 15, 0.95, "B"),
        (3, "999999", "Product not in the register", 5, 1, "C"),
        (4, "010004", "Pan 4", 0, 1, "C"),
        (5, "010005", "Pan 5", 0, 1, "C"),
        (6, "010003", "Pan 3", -7, 1, "C"),
    ]


def test_customers_that_bought_the_same_have_the_same_score(
    deliveries: HandmadeDeliveries,
) -> None:
    codes = [f"C000{number}" for number in range(11, 17)]
    deliveries.register(
        "customers",
        "2025-03-31",
        *(customer(code=code) for code in codes),
        customer(code="C00020", since="2025-01-31", changed_on="2025-01-31"),
        customer(code="C00021", since="2025-01-01", changed_on="2025-01-01"),
    )
    sell(deliveries, "2025-02-13", *(("010001", code, "100,00") for code in codes[:3]))
    sell(deliveries, "2025-02-14", *(("010001", code, "100,00") for code in codes[3:5]))
    sell(deliveries, "2025-03-30", ("010001", "C00021", "0,00"))
    sell(
        deliveries,
        "2025-03-31",
        *[("010001", codes[5], "90,00")] * 2,
        ("010001", codes[0], "-1,00"),
    )
    assert deliveries.built_rows(
        """
        select
            customer_code, days_without_buying, purchases, bought,
            recency, frequency, amount, segment
        from marts.customer_segments
        where month = '2025-03-01'
        order by customer_code
        """
    ) == [
        ("C00011", 46, 1, 99, 1, 1, 1, "quiet"),
        ("C00012", 46, 1, 100, 1, 1, 1, "quiet"),
        ("C00013", 46, 1, 100, 1, 1, 1, "quiet"),
        ("C00014", 45, 1, 100, 3, 1, 1, "steady"),
        ("C00015", 45, 1, 100, 3, 1, 1, "steady"),
        ("C00016", 0, 2, 180, 5, 5, 5, "best"),
        ("C00020", None, 0, 0, None, None, None, "new"),
        ("C00021", None, 0, 0, None, None, None, "new"),
    ]


def test_only_customers_that_arrived_after_the_first_day_make_a_cohort(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.register(
        "customers",
        "2025-04-30",
        customer(),
        customer(code="C00050", since="2025-01-02", changed_on="2025-01-02"),
        customer(code="C00051", since="2025-01-10", changed_on="2025-01-10"),
        customer(code="C00052", since="2025-02-01", changed_on="2025-02-01"),
    )
    sell(deliveries, "2025-01-20", ("010001", "C00042", "10,00"), ("010001", "C00051", "-10,00"))
    sell(deliveries, "2025-02-20", ("010001", "C00050", "10,00"), ("010001", "C00051", "10,00"))
    sell(deliveries, "2025-04-20", ("010001", "C00050", "30,00"), ("010001", "C00051", "-4,00"))
    assert deliveries.built_rows(
        """
        select cohort, months_later, customers, buyers, bought, retention
        from marts.customer_cohorts
        order by all
        """
    ) == [
        (date(2025, 2, 1), 0, 2, 2, 20, 1),
        (date(2025, 2, 1), 1, 2, 0, 0, 0),
        (date(2025, 2, 1), 2, 2, 1, 26, 0.5),
    ]
