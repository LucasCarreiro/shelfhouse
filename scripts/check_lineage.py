import argparse
import sys
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from shelfhouse.generator import Period, Rates, generate
from shelfhouse.lineage import Column, Lineage, read_lineages
from shelfhouse.models import RAW, Model, load_models
from shelfhouse.warehouse import build, open_warehouse
from shelfhouse.workshop import create_schemas

THREE_WEEKS = Period(date(2025, 3, 22), date(2025, 4, 11))
MANY_DEFECTS = Rates(**{name: min(0.5, 20 * rate) for name, rate in asdict(Rates()).items()})
SHUFFLED = """
    select original.* replace (other.{column} as {column})
    from warehouse.{table} as original
    positional join (
        select {column}
        from warehouse.{table}
        order by hash(rowid + 1)
    ) as other
"""
EMPTIED = "select * replace (null as {column}) from warehouse.{table}"


@dataclass
class Result:
    queries: int = 0
    links: set[str] = field(default_factory=set)
    seen: set[str] = field(default_factory=set)
    surprises: set[str] = field(default_factory=set)


def main() -> int:
    argparse.ArgumentParser(
        description="Change each column of each table, and see if the columns that change above it "
        "are the ones that the lineage says."
    ).parse_args()
    with TemporaryDirectory() as folder:
        database, deliveries = Path(folder, "small.duckdb"), Path(folder, "deliveries")
        generate(deliveries, 20, THREE_WEEKS, MANY_DEFECTS)
        build(database, deliveries)
        with open_warehouse(database, read_only=True) as connection:
            result = change_every_column(connection)
    print(f"{result.queries:,} queries, each with one column changed below it")
    print(f"{len(result.surprises)} columns changed without a link")
    print(f"{len(result.seen)} of {len(result.links)} links seen")
    for surprise in sorted(result.surprises):
        print(surprise)
    return 1 if result.surprises else 0


def change_every_column(connection: duckdb.DuckDBPyConnection) -> Result:
    models = load_models()
    connection.execute("use warehouse")
    lineages = read_lineages(connection)
    create_schemas(connection, "memory")
    connection.execute("create schema usual")
    for model in models:
        show(connection, model.name, f"warehouse.{model.name}")
    for model in models:
        if model.layer != RAW:
            connection.execute(f"create table {usual(model)} as {model.query}")
    result = Result()
    for table in models:
        readers = [model for model in models if table.name in model.reads]
        for name in lineages[table.name].columns:
            column = Column(table.name, name)
            for change in (SHUFFLED, EMPTIED) if readers else ():
                query = change.format(table=table.name, column=name)
                connection.execute(f"create or replace temp table changed as {query}")
                show(connection, table.name, "changed")
                for reader in readers:
                    compare(connection, column, reader, lineages[reader.name], result)
        show(connection, table.name, f"warehouse.{table.name}")
    return result


def compare(
    connection: duckdb.DuckDBPyConnection,
    column: Column,
    reader: Model,
    lineage: Lineage,
    result: Result,
) -> None:
    linked = {name: [name] for name, origins in lineage.columns.items() if column in origins}
    others = [name for name in lineage.columns if name not in linked]
    if column in lineage.rows:
        linked, others = {"the rows": list(lineage.columns)}, []
    links = {f"{column} -> {reader.name}, {part}": names for part, names in linked.items()}
    result.queries += 1
    result.links |= links.keys()
    try:
        connection.execute(f"create or replace temp table found as {reader.query}")
    except duckdb.Error as problem:
        result.seen |= links.keys()
        if not links:
            result.surprises.add(f"{column} -> {reader.name}: {problem}")
        return
    result.seen |= {link for link, names in links.items() if differ(connection, reader, names)}
    if others and differ(connection, reader, others):
        result.surprises |= {
            f"{column} -> {reader.name}, {name}"
            for name in others
            if differ(connection, reader, [name])
        } or {f"{column} -> {reader.name}, {', '.join(others)}"}


def differ(connection: duckdb.DuckDBPyConnection, model: Model, names: list[str]) -> bool:
    columns = ", ".join(names)
    return any(
        connection.execute(
            f"(select {columns} from {one}) except all (select {columns} from {other}) limit 1"
        ).fetchall()
        for one, other in ((usual(model), "found"), ("found", usual(model)))
    )


def usual(model: Model) -> str:
    return f'memory.usual."{model.name}"'


def show(connection: duckdb.DuckDBPyConnection, table: str, source: str) -> None:
    connection.execute(f"create or replace view memory.{table} as from {source}")


if __name__ == "__main__":
    sys.exit(main())
