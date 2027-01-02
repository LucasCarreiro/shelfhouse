from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from shelfhouse.checks import broken_rows
from shelfhouse.models import SQL
from shelfhouse.warehouse import read_warehouse

CHECKS = ("files_add_up_to_the_sales", "totals_agree")


@dataclass(frozen=True, slots=True)
class Step:
    flow: str
    name: str
    files: int
    lines: int
    amount: Decimal


@dataclass(frozen=True, slots=True)
class Total:
    name: str
    parts: int
    expected: Decimal
    found: Decimal
    difference: Decimal
    explanation: str


@dataclass(frozen=True, slots=True)
class Reconciliation:
    steps: tuple[Step, ...]
    totals: tuple[Total, ...]
    problems: tuple[str, ...]


def reconcile(database: Path) -> Reconciliation:
    with read_warehouse(database) as connection:
        steps = connection.execute(read("reconciliation/flows")).fetchall()
        totals = connection.execute(read("reconciliation/totals")).fetchall()
        problems = [
            problem
            for check in CHECKS
            for problem in broken_rows(connection, check, read(f"checks/{check}"))
        ]
    return Reconciliation(
        steps=tuple(Step(*row) for row in steps),
        totals=tuple(Total(*row) for row in totals),
        problems=tuple(problems),
    )


def read(name: str) -> str:
    return (SQL / f"{name}.sql").read_text("utf-8")
