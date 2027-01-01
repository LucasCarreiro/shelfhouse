from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from shelfhouse.deliveries import FEEDS, DeliveredFile, MissingFeedError, find_files
from shelfhouse.models import (
    DERIVED_LAYERS,
    LAYERS,
    SQL,
    Fingerprints,
    fingerprints,
    load_models,
    read_queries,
)
from shelfhouse.workshop import Built, Kept, Workshop, create_schemas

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
    queries = fingerprints(models)
    with open_warehouse(database) as connection:
        kept = what_can_be_kept(connection, queries)
        loaded = loaded_files(connection)
        if kept is Kept.NOTHING:
            require_files(loaded, files)
            require_feeds(files.values(), deliveries)
            loaded = {}
        arriving = [file for file in files.values() if loaded.get(file.name) != file.digest]
        if kept is Kept.EVERYTHING and not arriving:
            return NOTHING_NEW
        workshop = Workshop(connection, models, arriving, kept)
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


def what_can_be_kept(connection: duckdb.DuckDBPyConnection, queries: Fingerprints) -> Kept:
    if not has_table(connection, "meta", "queries"):
        return Kept.NOTHING
    last = connection.execute("select raw, derived from warehouse.meta.queries").fetchone()
    raw, derived = last or ("", "")
    if raw != queries.raw:
        return Kept.NOTHING
    return Kept.EVERYTHING if derived == queries.derived else Kept.RAW_ROWS


def loaded_files(connection: duckdb.DuckDBPyConnection) -> dict[str, str]:
    if not has_table(connection, "raw", "files"):
        return {}
    return dict(connection.execute("select file, digest from warehouse.raw.files").fetchall())


def has_table(connection: duckdb.DuckDBPyConnection, schema: str, table: str) -> bool:
    found = connection.execute(
        """
        from duckdb_tables()
        where database_name = 'warehouse' and schema_name = $1 and table_name = $2
        """,
        [schema, table],
    ).fetchall()
    return bool(found)


def require_files(loaded: Mapping[str, str], files: Mapping[str, DeliveredFile]) -> None:
    lost = loaded.keys() - files.keys()
    if lost:
        raise LostFilesError(
            "the files are read in another way now, so each of them has to be loaded again, but "
            f"{len(lost):,} of them cannot be found, such as {min(lost)}"
        )


def require_feeds(files: Iterable[DeliveredFile], deliveries: Path) -> None:
    present = {file.feed for file in files}
    for feed, pattern in FEEDS.items():
        if feed not in present:
            raise MissingFeedError(f"no file matches {(deliveries / pattern).as_posix()}")


def replace_tables(connection: duckdb.DuckDBPyConnection, workshop: Workshop) -> None:
    outdated = {Kept.NOTHING: LAYERS, Kept.RAW_ROWS: DERIVED_LAYERS, Kept.EVERYTHING: ()}
    for layer in reversed(outdated[workshop.kept]):
        connection.execute(f"drop schema if exists {layer} cascade")
    create_schemas(connection, "warehouse")
    for model in workshop.raw:
        arrived = f"fresh.arrived.{model.table}"
        connection.execute(f"create table if not exists {model.name} as from {arrived} limit 0")
        connection.execute(f"delete from {model.name} where file in (from fresh.arriving)")
        connection.execute(f"insert into {model.name} by name from {arrived}")
    for model in workshop.derived:
        fresh = f"fresh.{model.name}"
        if model.name not in workshop.replaced_by_unit:
            connection.execute(f"create or replace table {model.name} as from {fresh}")
            continue
        connection.execute(f"create table if not exists {model.name} as from {fresh} limit 0")
        connection.execute(f"delete from {model.name} where load_unit in (from fresh.units)")
        connection.execute(f"insert into {model.name} by name from {fresh}")


def record_load(
    connection: duckdb.DuckDBPyConnection, queries: Fingerprints, files: int, units: int
) -> None:
    connection.execute("create schema if not exists meta")
    connection.execute(
        """
        create table if not exists meta.loads (
            number integer, loaded_at timestamptz, files integer, units integer
        )
        """
    )
    connection.execute(
        """
        insert into meta.loads by name
        select
            coalesce(max(number), 0) + 1 as number,
            now() as loaded_at,
            $1 as files,
            $2 as units
        from meta.loads
        """,
        [files, units],
    )
    connection.execute("create or replace table meta.queries (raw varchar, derived varchar)")
    connection.execute("insert into meta.queries values ($1, $2)", [queries.raw, queries.derived])


def run_checks(connection: duckdb.DuckDBPyConnection) -> int:
    checks = list(read_queries(SQL / "checks"))
    problems = []
    for name, query in checks:
        result = connection.execute(query)
        columns = [column[0] for column in result.description or []]
        broken = result.fetchall()
        if broken:
            shown = [
                ", ".join(f"{column}={value}" for column, value in zip(columns, row, strict=True))
                for row in broken[:SHOWN_ROWS]
            ]
            count = "1 row" if len(broken) == 1 else f"{len(broken):,} rows"
            problems.append("\n  ".join((f"{name}: {count}", *shown)))
    if problems:
        raise FailedCheckError("\n".join(problems))
    return len(checks)
