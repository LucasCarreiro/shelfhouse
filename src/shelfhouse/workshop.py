import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import Enum, auto

import duckdb

from shelfhouse.deliveries import DeliveredFile
from shelfhouse.models import (
    LAYERS,
    PREPARED_LAYERS,
    RAW,
    SQL,
    Model,
    names_that_need_sales,
    read_macros,
)

FACT = "core.fct_sales"
STALE_SALES = SQL / "checks" / "sales_use_the_version_of_their_day.sql"


class Kept(Enum):
    NOTHING = auto()
    RAW_ROWS = auto()
    EVERYTHING = auto()


@dataclass(frozen=True, slots=True)
class Built:
    name: str
    rows: int
    seconds: float


class Workshop:
    def __init__(
        self,
        connection: duckdb.DuckDBPyConnection,
        models: Sequence[Model],
        arriving: Sequence[DeliveredFile],
        kept: Kept,
    ) -> None:
        self.raw = [model for model in models if model.layer == RAW]
        self.derived = [model for model in models if model.layer in PREPARED_LAYERS]
        self.replaced_by_unit: set[str] = set()
        self.kept = kept
        self._arriving = arriving
        self._connection = connection

    def prepare(self, on_built: Callable[[Built], None]) -> None:
        self._open_catalogs()
        for model in self.raw:
            on_built(self._read(model))
        for model in self.raw:
            self._find_units_that_changed(model)
        for model in self.raw:
            self._show_units_that_changed(model)

        need_sales = names_that_need_sales(self.derived)
        for model in self.derived:
            if model.name not in need_sales:
                on_built(self._derive(model))
        if self.kept is Kept.EVERYTHING:
            self._find_sales_with_other_versions()
        for model in self.derived:
            if model.name in need_sales:
                on_built(self._derive(model))

    def count_units(self) -> int:
        return self._count("fresh.units")

    def _open_catalogs(self) -> None:
        for catalog in ("fresh", "whole"):
            self._connection.execute(f"attach ':memory:' as {catalog}")
            create_schemas(self._connection, catalog)
        self._connection.execute("create schema fresh.arrived")
        self._connection.execute("create table fresh.units (load_unit varchar)")
        self._connection.execute(
            "create table fresh.arriving as select unnest($1) as file",
            [[file.name for file in self._arriving]],
        )
        self._set("arriving_files", [file.name for file in self._arriving])
        self._set("arriving_feeds", [file.feed for file in self._arriving])
        self._set("arriving_digests", [file.digest for file in self._arriving])

    def _read(self, model: Model) -> Built:
        started = time.perf_counter()
        paths = [file.path.as_posix() for file in self._arriving if file.feed == model.table]
        self._set("arriving_paths", paths)
        has_rows = bool(paths) or model.table == "files"
        query = model.query if has_rows else f"from warehouse.{model.name} limit 0"
        arrived = f"fresh.arrived.{model.table}"
        self._connection.execute("use fresh")
        self._connection.execute(f"create table {arrived} as {query}")
        return Built(model.name, self._count(arrived), time.perf_counter() - started)

    def _find_units_that_changed(self, model: Model) -> None:
        self._add_units(f"from fresh.arrived.{model.table}")
        if self.kept is Kept.EVERYTHING:
            self._add_units(f"from warehouse.{model.name} semi join fresh.arriving using (file)")
        elif self.kept is Kept.RAW_ROWS:
            self._add_units(f"from warehouse.{model.name}")

    def _show_units_that_changed(self, model: Model) -> None:
        query = f"from fresh.arrived.{model.table}"
        if self.kept is not Kept.NOTHING:
            query += f"""
                union all by name
                from warehouse.{model.name}
                semi join fresh.units using (load_unit)
                anti join fresh.arriving using (file)
            """
        self._connection.execute(f"create view fresh.{model.name} as {query}")

    def _find_sales_with_other_versions(self) -> None:
        self._show_whole(FACT, f"from warehouse.{FACT}")
        self._connection.execute("use whole")
        self._add_units(f"from ({STALE_SALES.read_text('utf-8')})")

    def _derive(self, model: Model) -> Built:
        started = time.perf_counter()
        self._connection.execute("use fresh")
        columns = self._connection.execute(f"describe {model.query}").fetchall()
        fresh = f"fresh.{model.name}"
        whole = f"from {fresh}"
        if "load_unit" not in {column[0] for column in columns}:
            self._connection.execute("use whole")
        else:
            self.replaced_by_unit.add(model.name)
            if self.kept is Kept.EVERYTHING:
                whole += f" union all by name {self._unchanged(model.name)}"
        self._connection.execute(f"create table {fresh} as {model.query}")
        self._show_whole(model.name, whole)
        return Built(model.name, self._count(fresh), time.perf_counter() - started)

    def _unchanged(self, table: str) -> str:
        return f"from warehouse.{table} anti join fresh.units using (load_unit)"

    def _show_whole(self, table: str, query: str) -> None:
        self._connection.execute(f"create or replace view whole.{table} as {query}")

    def _add_units(self, rows: str) -> None:
        self._connection.execute(
            f"""
            insert into fresh.units
            (select load_unit {rows} where load_unit is not null) except (from fresh.units)
            """
        )

    def _set(self, variable: str, value: Sequence[str]) -> None:
        self._connection.execute(f"set variable {variable} = $1", [value])

    def _count(self, table: str) -> int:
        row = self._connection.execute(f"select count(*) from {table}").fetchone()
        return row[0] if row else 0


def create_schemas(connection: duckdb.DuckDBPyConnection, catalog: str) -> None:
    connection.execute(f"use {catalog}")
    macros = read_macros()
    for layer in LAYERS:
        connection.execute(f"create schema if not exists {layer}")
        connection.execute(macros.get(layer, ""))
