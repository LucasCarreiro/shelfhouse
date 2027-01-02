from datetime import date
from decimal import Decimal

import pytest

from handmade import HandmadeDeliveries
from shelfhouse.checks import FailedCheckError

JANUARY, FEBRUARY, MARCH = (date(2025, month, 1) for month in (1, 2, 3))
SECOND_QUARTER = ("2025-04", "2025-05", "2025-06")
TARGETS = "select rep_key, month, target from core.fct_targets order by rep_key, month"
OF_APRIL = """
    select rep_key, target
    from core.fct_targets
    where month = '2025-04-01'
    order by rep_key
"""
FINDINGS = "select finding, outcome, document from core.findings order by all"
REJECTED = "select document, rejected_for, written from core.rejected_lines order by all"


def april(deliveries: HandmadeDeliveries, *rows: tuple[str, str], total: str) -> None:
    deliveries.target_sheet(
        "2025-04-01",
        *(f"{rep};;{target};;" for rep, target in rows),
        totals=(total, "", ""),
        months=SECOND_QUARTER,
    )


def test_a_sheet_has_a_target_for_each_rep_and_month(deliveries: HandmadeDeliveries) -> None:
    deliveries.target_sheet(
        "2025-01-02",
        "R01;Bento Paiva;1.000,00;2.000,00;3.000,00",
        " r02 ;Aline Guedes;500;0,00;",
        totals=("1.500,00", "2.000,00", "3.000,00"),
    )
    assert deliveries.built_rows(TARGETS) == [
        ("R01", JANUARY, 1000),
        ("R01", FEBRUARY, 2000),
        ("R01", MARCH, 3000),
        ("R02", JANUARY, 500),
        ("R02", FEBRUARY, 0),
    ]
    assert deliveries.rows(REJECTED) == []
    assert deliveries.rows(FINDINGS) == []


@pytest.mark.parametrize(
    ("sent_on", "expected"),
    [
        ("2025-01-31", (2000, 2000, 2000)),
        ("2025-02-01", (1000, 2000, 2000)),
        ("2025-04-01", (1000, 1000, 1000)),
    ],
)
def test_a_target_counts_when_it_was_sent_before_the_month_ended(
    deliveries: HandmadeDeliveries, sent_on: str, expected: tuple[int, ...]
) -> None:
    deliveries.target_sheet(sent_on, "R01;;2.000,00;2.000,00;2.000,00", totals=("2.000,00",) * 3)
    assert [row[2] for row in deliveries.built_rows(TARGETS)] == list(expected)
    assert deliveries.rows(FINDINGS) == [
        ("late_target", "ignored", f"R01 2025-0{month}")
        for month, target in enumerate(expected, start=1)
        if target == 1000
    ]


def test_repeating_the_target_of_a_month_that_ended_is_not_a_finding(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.target_sheet(
        "2025-02-10", "R01;;1.000,00;1.500,00;1.000,00", totals=("1.000,00", "1.500,00", "1.000,00")
    )
    assert deliveries.built_rows(FINDINGS) == []
    assert [row[2] for row in deliveries.rows(TARGETS)] == [1000, 1500, 1000]


def test_a_target_that_did_not_exist_before_the_month_ended_is_late(
    deliveries: HandmadeDeliveries,
) -> None:
    deliveries.target_sheet(
        "2025-02-10",
        "R01;;1.000,00;1.000,00;1.000,00",
        "R02;;500,00;;",
        totals=("1.500,00", "1.000,00", "1.000,00"),
    )
    assert deliveries.built_rows(FINDINGS) == [("late_target", "ignored", "R02 2025-01")]
    assert {row[0] for row in deliveries.rows(TARGETS)} == {"R01"}


def test_the_total_proves_that_a_target_is_in_thousands(deliveries: HandmadeDeliveries) -> None:
    april(deliveries, ("R01", "150,50"), ("R02", "98.000,00"), total="248.500,00")
    assert deliveries.built_rows(OF_APRIL) == [("R01", 150_500), ("R02", 98_000)]
    assert deliveries.rows(FINDINGS) == [("target_in_thousands", "target", "R01 2025-04")]


@pytest.mark.parametrize(
    ("first", "second", "total"),
    [
        ("150,50", "98,00", "248.500,00"),
        ("150,50", "150,50", "150.650,50"),
        ("150.500,00", "98.000,00", "250.000,00"),
        ("150.500,00", "98.000,00", ""),
        ("0,00", "98.000,00", "99.000,00"),
    ],
)
def test_without_a_proof_the_month_is_rejected_and_the_last_good_sheet_counts(
    deliveries: HandmadeDeliveries, first: str, second: str, total: str
) -> None:
    deliveries.target_sheet(
        "2025-03-20",
        "R01;;;140.000,00;",
        totals=("", "140.000,00", ""),
        months=("2025-03", "2025-04", "2025-05"),
    )
    april(deliveries, ("R01", first), ("R02", second), total=total)
    assert deliveries.built_rows(OF_APRIL) == [("R01", 140_000)]
    assert deliveries.rows(REJECTED) == [
        ("R01 2025-04", "wrong_total", first),
        ("R02 2025-04", "wrong_total", second),
    ]


def test_a_cell_that_is_not_a_number_is_rejected_alone(deliveries: HandmadeDeliveries) -> None:
    april(deliveries, ("R01", "to be decided"), ("R02", "98.000,00"), total="98.000,00")
    assert deliveries.built_rows(OF_APRIL) == [("R02", Decimal(98_000))]
    assert deliveries.rows(REJECTED) == [("R01 2025-04", "unreadable_amounts", "to be decided")]


@pytest.mark.parametrize("reps", [("R01", "R01"), ("R01", "R09")])
def test_a_rep_that_is_repeated_or_unknown_stops_the_build(
    deliveries: HandmadeDeliveries, reps: tuple[str, str]
) -> None:
    april(deliveries, *((rep, "1.000,00") for rep in reps), total="2.000,00")
    with pytest.raises(
        FailedCheckError, match=f"staging.target_cells: .*rep_(code|key).*\n.*rep_code={reps[1]}"
    ):
        deliveries.build()


@pytest.mark.parametrize("months", [("04/2025", "2025-05", "2025-06"), ("2025-13", "", "")])
def test_a_header_without_months_stops_the_build(
    deliveries: HandmadeDeliveries, months: tuple[str, ...]
) -> None:
    deliveries.target_sheet(
        "2025-04-01", "R01;;1.000,00;;", totals=("1.000,00", "", ""), months=months
    )
    with pytest.raises(FailedCheckError, match="target_sheets_have_the_known_columns"):
        deliveries.build()


def test_the_calendar_has_the_months_of_the_targets(deliveries: HandmadeDeliveries) -> None:
    deliveries.target_sheet(
        "2025-12-01",
        "R01;;1.000,00;1.000,00;1.000,00",
        totals=("1.000,00",) * 3,
        months=("2025-12", "2026-01", "2026-02"),
    )
    assert deliveries.built_rows(
        """
        select count(*), count(dates.day)
        from core.fct_targets as targets
        left join core.dim_date as dates on targets.month = dates.day
        """
    ) == [(6, 6)]
