from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

from shelfhouse.models import SQL
from shelfhouse.warehouse import open_warehouse

KEY_TABLES = ("sales", "customers", "products", "targets", "defects")


class MissingKeyError(Exception):
    pass


class MissingWarehouseError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class RowsGrade:
    part: str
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
    sales: tuple[RowsGrade, ...]
    versions: tuple[RowsGrade, ...]
    targets: tuple[RowsGrade, ...]
    amounts: Amounts
    defects: tuple[DefectGrade, ...]

    @property
    def is_perfect(self) -> bool:
        rows = [*self.sales, *self.versions, *self.targets]
        return all(row.is_perfect for row in rows) and all(
            defect.is_perfect for defect in self.defects
        )


def grade(database: Path, deliveries: Path) -> Grade:
    key = deliveries / "key"
    for table in KEY_TABLES:
        if not (key / f"{table}.csv").is_file():
            raise MissingKeyError(f"there is no answer key in {key}")
    if not database.is_file():
        raise MissingWarehouseError(f"there is no warehouse in {database}")
    with open_warehouse(database, read_only=True) as connection:
        connection.execute("set variable key = $1", [key.as_posix()])
        connection.execute("create schema key")
        for table in KEY_TABLES:
            connection.execute(f"create table key.{table} as {read(f'key_{table}')}")
        return Grade(
            sales=tuple(RowsGrade(*row) for row in rows_of(connection, "sales")),
            versions=tuple(RowsGrade(*row) for row in rows_of(connection, "versions")),
            targets=tuple(RowsGrade(*row) for row in rows_of(connection, "targets")),
            amounts=Amounts(*rows_of(connection, "amounts")[0]),
            defects=tuple(DefectGrade(*row) for row in rows_of(connection, "defects")),
        )


def read(name: str) -> str:
    return (SQL / "grade" / f"{name}.sql").read_text("utf-8")


def rows_of(connection: duckdb.DuckDBPyConnection, name: str) -> list[tuple[Any, ...]]:
    return connection.execute(read(name)).fetchall()
