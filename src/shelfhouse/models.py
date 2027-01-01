import hashlib
import json
from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from graphlib import TopologicalSorter
from importlib.resources import files
from importlib.resources.abc import Traversable

import duckdb

RAW = "raw"
DERIVED_LAYERS = ("staging", "core", "marts")
LAYERS = (RAW, *DERIVED_LAYERS)
SALES_FEEDS = frozenset({"raw.till_rows", "raw.order_events"})

SQL = files("shelfhouse") / "sql"


class BrokenModelError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Fingerprints:
    raw: str
    derived: str


@dataclass(frozen=True, slots=True)
class Model:
    layer: str
    table: str
    query: str
    reads: frozenset[str]

    @property
    def name(self) -> str:
        return f"{self.layer}.{self.table}"


@cache
def load_models() -> tuple[Model, ...]:
    with duckdb.connect() as parser:
        found = [
            Model(layer, table, query, tables_read_by(query, parser))
            for layer in LAYERS
            for table, query in read_queries(SQL / layer)
        ]
    return in_order(found)


def in_order(found: Sequence[Model]) -> tuple[Model, ...]:
    models = {model.name: model for model in found}
    for model in found:
        unknown = model.reads - models.keys()
        if unknown:
            raise BrokenModelError(
                f"{model.name} reads {', '.join(sorted(unknown))}, which do not exist"
            )
    order = TopologicalSorter({name: sorted(models[name].reads) for name in sorted(models)})
    return tuple(models[name] for name in order.static_order())


def names_that_need_sales(models: Sequence[Model]) -> set[str]:
    needy = set(SALES_FEEDS)
    for model in models:
        if model.reads & needy:
            needy.add(model.name)
    return needy


def read_queries(directory: Traversable) -> Iterator[tuple[str, str]]:
    for file in sorted(directory.iterdir(), key=lambda entry: entry.name):
        if file.name.endswith(".sql"):
            yield file.name.removesuffix(".sql"), file.read_text("utf-8")


def read_macros() -> dict[str, str]:
    return dict(read_queries(SQL / "macros"))


def fingerprints(models: Sequence[Model]) -> Fingerprints:
    return Fingerprints(raw=digest_of(models, [RAW]), derived=digest_of(models, DERIVED_LAYERS))


def digest_of(models: Sequence[Model], layers: Collection[str]) -> str:
    macros = read_macros()
    parts = [(layer, macros.get(layer, "")) for layer in layers]
    parts += [(model.name, model.query) for model in models if model.layer in layers]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def tables_read_by(query: str, parser: duckdb.DuckDBPyConnection) -> frozenset[str]:
    row = parser.execute("select json_serialize_sql($1::varchar)", [query]).fetchone()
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
