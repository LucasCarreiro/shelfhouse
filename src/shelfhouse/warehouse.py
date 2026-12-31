from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from shelfhouse.deliveries import FEEDS, DeliveredFile, MissingFeedError, find_files
from shelfhouse.models import LAYERS, SQL, fingerprint, load_models, read_queries
from shelfhouse.workshop import Built, Workshop, create_schemas

SHOWN_ROWS = 5


class LostFilesError(Exception):
    pass


class FailedCheckError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Load:
    files: int
    units: int
    checks: int


NOTHING_NEW = Load(files=0, units=0, checks=0)


def build(
    database: Path,
    deliveries: Path,
    until: date | None = None,
    on_built: Callable[[Built], None] = lambda _: None,
) -> Load:
    files = find_files(deliveries, until)
    models = load_models()
    queries = fingerprint(models)
    with open_warehouse(database) as connection:
        loaded = loaded_files(connection, queries, files)
        arriving = [file for file in files.values() if loaded.get(file.name) != file.digest]
        if not loaded:
            require_feeds(arriving, deliveries)
        if not arriving:
            return NOTHING_NEW
        workshop = Workshop(connection, models, arriving, from_scratch=not loaded)
        workshop.prepare(on_built)
        connection.execute("use warehouse")
        connection.begin()
        try:
            replace_tables(connection, workshop)
            units = workshop.count_units()
            record_load(connection, queries, len(arriving), units)
            checks = run_checks(connection)
        except BaseException:
            connection.rollback()
            raise
        connection.commit()
    return Load(len(arriving), units, checks)


@contextmanager
def open_warehouse(database: Path, read_only: bool = False) -> Iterator[duckdb.DuckDBPyConnection]:
    with duckdb.connect() as connection:
        connection.execute("set python_enable_replacements = false")
        mode = "read_only" if read_only else "read_write"
        connection.execute(f"attach '{quoted(database)}' as warehouse ({mode})")
        yield connection


def quoted(path: Path) -> str:
    return path.as_posix().replace("'", "''")


def loaded_files(
    connection: duckdb.DuckDBPyConnection, queries: str, files: Mapping[str, DeliveredFile]
) -> dict[str, str]:
    has_loads = connection.execute(
        """
        from duckdb_tables()
        where database_name = 'warehouse' and schema_name = 'meta' and table_name = 'loads'
        """
    ).fetchall()
    if not has_loads:
        return {}
    loaded = dict(connection.execute("select file, digest from warehouse.raw.files").fetchall())
    last = connection.execute(
        "select queries from warehouse.meta.loads order by number desc limit 1"
    ).fetchone()
    if last == (queries,):
        return loaded
    lost = loaded.keys() - files.keys()
    if lost:
        raise LostFilesError(
            "the queries changed, so every file has to be loaded again, but "
            f"{len(lost):,} of them cannot be found, such as {min(lost)}"
        )
    return {}


def require_feeds(arriving: Sequence[DeliveredFile], deliveries: Path) -> None:
    present = {file.feed for file in arriving}
    for feed, pattern in FEEDS.items():
        if feed not in present:
            raise MissingFeedError(f"no file matches {(deliveries / pattern).as_posix()}")


def replace_tables(connection: duckdb.DuckDBPyConnection, workshop: Workshop) -> None:
    if workshop.from_scratch:
        for layer in reversed(LAYERS):
            connection.execute(f"drop schema if exists {layer} cascade")
    create_schemas(connection, "warehouse")
    for model in workshop.raw:
        arrived = f"fresh.arrived.{model.table}"
        connection.execute(f"create table if not exists {model.name} as from {arrived} limit 0")
        connection.execute(f"delete from {model.name} where file in (from fresh.arriving)")
        connection.execute(f"insert into {model.name} by name from {arrived}")
    for model in workshop.derived:
        fresh = f"fresh.{model.name}"
        if model.name not in workshop.kept_by_unit:
            connection.execute(f"create or replace table {model.name} as from {fresh}")
            continue
        connection.execute(f"create table if not exists {model.name} as from {fresh} limit 0")
        connection.execute(f"delete from {model.name} where load_unit in (from fresh.units)")
        connection.execute(f"insert into {model.name} by name from {fresh}")


def record_load(
    connection: duckdb.DuckDBPyConnection, queries: str, files: int, units: int
) -> None:
    connection.execute("create schema if not exists meta")
    connection.execute(
        """
        create table if not exists meta.loads (
            number integer, loaded_at timestamptz, queries varchar, files integer, units integer
        )
        """
    )
    connection.execute(
        """
        insert into meta.loads
        select coalesce(max(number), 0) + 1, now(), $1, $2, $3
        from meta.loads
        """,
        [queries, files, units],
    )


def run_checks(connection: duckdb.DuckDBPyConnection) -> int:
    passed = 0
    for name, query in read_queries(SQL / "checks"):
        result = connection.execute(query)
        columns = [column[0] for column in result.description or []]
        broken = result.fetchall()
        if broken:
            shown = [
                ", ".join(f"{column}={value}" for column, value in zip(columns, row, strict=True))
                for row in broken[:SHOWN_ROWS]
            ]
            count = "1 row" if len(broken) == 1 else f"{len(broken):,} rows"
            raise FailedCheckError(f"{name}: {count}\n  " + "\n  ".join(shown))
        passed += 1
    return passed
