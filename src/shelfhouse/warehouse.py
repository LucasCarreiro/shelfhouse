import json
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from graphlib import TopologicalSorter
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path

import duckdb

LAYERS = ("raw", "staging", "core")
FEEDS = (
    "erp/stores.csv",
    "erp/products.csv",
    "erp/reps.csv",
    "erp/customers.csv",
    "tills/*/*.csv",
    "orders/*.jsonl",
)
SHOWN_ROWS = 5

SQL = files("shelfhouse") / "sql"


class MissingFeedError(Exception):
    pass


class BrokenModelError(Exception):
    pass


class FailedCheckError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Model:
    layer: str
    table: str
    query: str
    reads: frozenset[str]

    @property
    def name(self) -> str:
        return f"{self.layer}.{self.table}"


@dataclass(frozen=True, slots=True)
class Built:
    name: str
    rows: int
    seconds: float


def build(
    database: Path, deliveries: Path, on_built: Callable[[Built], None] = lambda _: None
) -> int:
    require_feeds(deliveries)
    models = load_models()
    with duckdb.connect(database) as connection:
        connection.execute("set python_enable_replacements = false")
        connection.execute("set variable deliveries = $1", [deliveries.as_posix()])
        connection.begin()
        try:
            for layer in LAYERS:
                connection.execute(f"create schema if not exists {layer}")
            connection.execute((SQL / "macros.sql").read_text("utf-8"))
            for model in models:
                on_built(create_table(connection, model))
            passed = run_checks(connection)
        except BaseException:
            connection.rollback()
            raise
        connection.commit()
    return passed


def require_feeds(deliveries: Path) -> None:
    for pattern in FEEDS:
        if next(deliveries.glob(pattern), None) is None:
            raise MissingFeedError(f"no file matches {(deliveries / pattern).as_posix()}")


def load_models() -> list[Model]:
    found = [
        Model(layer, table, query, tables_read_by(query))
        for layer in LAYERS
        for table, query in read_queries(SQL / layer)
    ]
    models = {model.name: model for model in found}
    for model in found:
        unknown = model.reads - models.keys()
        if unknown:
            raise BrokenModelError(
                f"{model.name} reads {', '.join(sorted(unknown))}, which do not exist"
            )
    order = TopologicalSorter({name: sorted(models[name].reads) for name in sorted(models)})
    return [models[name] for name in order.static_order()]


def read_queries(directory: Traversable) -> Iterator[tuple[str, str]]:
    for file in sorted(directory.iterdir(), key=lambda entry: entry.name):
        if file.name.endswith(".sql"):
            yield file.name.removesuffix(".sql"), file.read_text("utf-8")


def tables_read_by(query: str) -> frozenset[str]:
    with duckdb.connect() as connection:
        row = connection.execute("select json_serialize_sql($1::varchar)", [query]).fetchone()
    tree = json.loads(row[0]) if row else {"error": True}
    if tree["error"]:
        raise BrokenModelError(tree.get("error_message", "the query could not be read"))
    return frozenset(
        f"{node['schema_name']}.{node['table_name']}"
        for node in nodes_of(tree)
        if node.get("type") == "BASE_TABLE" and node["schema_name"]
    )


def nodes_of(tree: object) -> Iterator[dict[str, object]]:
    if isinstance(tree, dict):
        yield tree
        for value in tree.values():
            yield from nodes_of(value)
    elif isinstance(tree, list):
        for value in tree:
            yield from nodes_of(value)


def create_table(connection: duckdb.DuckDBPyConnection, model: Model) -> Built:
    started = time.perf_counter()
    connection.execute(f"create or replace table {model.name} as {model.query}")
    row = connection.execute(f"select count(*) from {model.name}").fetchone()
    return Built(model.name, row[0] if row else 0, time.perf_counter() - started)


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
