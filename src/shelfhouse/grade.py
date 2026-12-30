from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

from shelfhouse.warehouse import SQL


class MissingKeyError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class SalesGrade:
    channel: str
    expected: int
    loaded: int
    missing: int
    extra: int
    different: int

    @property
    def is_perfect(self) -> bool:
        return not (self.missing or self.extra or self.different)


@dataclass(frozen=True, slots=True)
class DefectGrade:
    defect: str
    planted: int
    recognized: int
    missed: int
    invented: int

    @property
    def is_perfect(self) -> bool:
        return not (self.missed or self.invented)


@dataclass(frozen=True, slots=True)
class Amounts:
    sold: Decimal
    delivered: Decimal
    delivered_difference: Decimal
    loaded: Decimal
    loaded_difference: Decimal


@dataclass(frozen=True, slots=True)
class Grade:
    sales: tuple[SalesGrade, ...]
    amounts: Amounts
    defects: tuple[DefectGrade, ...]

    @property
    def is_perfect(self) -> bool:
        return all(sales.is_perfect for sales in self.sales) and all(
            defect.is_perfect for defect in self.defects
        )


def grade(database: Path, deliveries: Path) -> Grade:
    key = deliveries / "key"
    for table in ("sales", "defects"):
        if not (key / f"{table}.csv").is_file():
            raise MissingKeyError(f"there is no answer key in {key}")
    with duckdb.connect() as connection:
        connection.execute("set variable key = $1", [key.as_posix()])
        connection.execute("create schema key")
        connection.execute(f"attach '{quoted(database)}' as warehouse (read_only)")
        for table in ("sales", "defects"):
            connection.execute(f"create table key.{table} as {read(f'key_{table}')}")
        return Grade(
            sales=tuple(SalesGrade(*row) for row in rows_of(connection, "sales")),
            amounts=Amounts(*rows_of(connection, "amounts")[0]),
            defects=tuple(DefectGrade(*row) for row in rows_of(connection, "defects")),
        )


def quoted(path: Path) -> str:
    return path.as_posix().replace("'", "''")


def read(name: str) -> str:
    return (SQL / "grade" / f"{name}.sql").read_text("utf-8")


def rows_of(connection: duckdb.DuckDBPyConnection, name: str) -> list[tuple[Any, ...]]:
    return connection.execute(read(name)).fetchall()
