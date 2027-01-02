import json
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, TypeAlias

import duckdb

from shelfhouse.models import RAW, BrokenModelError, load_models

JOINS_WITH_BOTH_SIDES = frozenset({"INNER", "LEFT", "RIGHT", "FULL"})
JOINS_WITH_THE_LEFT_SIDE = frozenset({"SEMI", "ANTI"})
CHANGES_OF_POSITION = (
    "projection_ids",
    "projection_map",
    "left_projection_map",
    "right_projection_map",
)
BODY_OF_A_LAMBDA = "lambda_expr"


class Link(StrEnum):
    COPY = "copy"
    CALCULATION = "calculation"


@dataclass(frozen=True, slots=True, order=True)
class Column:
    table: str
    name: str

    def __str__(self) -> str:
        return f"{self.table}.{self.name}"


Origins: TypeAlias = Mapping[Column, Link]
Node: TypeAlias = dict[str, Any]


@dataclass(frozen=True, slots=True)
class Lineage:
    columns: Mapping[str, Origins]
    rows: frozenset[Column]


def read_lineages(connection: duckdb.DuckDBPyConnection) -> dict[str, Lineage]:
    return {
        model.name: Lineage({name: {} for name in names_in(model.name, connection)}, frozenset())
        if model.layer == RAW
        else lineage_of(model.query, connection)
        for model in load_models()
    }


def lineage_of(query: str, connection: duckdb.DuckDBPyConnection) -> Lineage:
    answers = connection.execute(
        "select json_serialize_plan($1::varchar, optimize := false)", [query]
    ).fetchall()
    answer: Node = json.loads(answers[0][0])
    if answer["error"]:
        raise BrokenModelError(answer["error_message"])
    reader = PlanReader()
    outputs = reader.outputs(answer["plans"][0])
    columns = dict(zip(names_in(query, connection), outputs, strict=True))
    return Lineage(columns, frozenset(reader.rows))


def names_in(query: str, connection: duckdb.DuckDBPyConnection) -> list[str]:
    return [name for name, *_ in connection.execute(f"describe {query}").fetchall()]


@dataclass(frozen=True, slots=True)
class Shape:
    keeps_inputs: bool
    adds: tuple[str, ...] = ()
    chooses_rows_by: tuple[str, ...] = ()


SHAPES = {
    "LOGICAL_AGGREGATE_AND_GROUP_BY": Shape(False, ("groups", "expressions"), ("groups",)),
    "LOGICAL_CROSS_PRODUCT": Shape(True),
    "LOGICAL_DISTINCT": Shape(True, (), ("distinct_targets",)),
    "LOGICAL_DUMMY_SCAN": Shape(False),
    "LOGICAL_FILTER": Shape(True, (), ("expressions",)),
    "LOGICAL_ORDER_BY": Shape(True),
    "LOGICAL_PROJECTION": Shape(False, ("expressions",)),
    "LOGICAL_UNNEST": Shape(True, ("expressions",), ("expressions",)),
    "LOGICAL_WINDOW": Shape(True, ("expressions",)),
}


class PlanReader:
    def __init__(self) -> None:
        self.rows: set[Column] = set()
        self._ctes: dict[int, list[Origins]] = {}
        self._special: dict[str, Callable[[Node], list[Origins]]] = {
            "LOGICAL_COMPARISON_JOIN": self._join,
            "LOGICAL_CTE_REF": lambda node: self._ctes[node["cte_index"]],
            "LOGICAL_EXPRESSION_GET": self._values,
            "LOGICAL_GET": columns_read,
            "LOGICAL_MATERIALIZED_CTE": self._with,
            "LOGICAL_UNION": lambda node: merged([self.outputs(part) for part in node["children"]]),
        }

    def outputs(self, node: Node) -> list[Origins]:
        kind = node["type"]
        if any(node.get(change) for change in CHANGES_OF_POSITION):
            raise BrokenModelError(f"the columns of {kind} are in another order")
        if kind in self._special:
            return self._special[kind](node)
        if kind not in SHAPES:
            raise BrokenModelError(f"nobody knows the lineage of {kind}")
        shape = SHAPES[kind]
        inputs = [origins for child in node["children"] for origins in self.outputs(child)]
        for name in shape.chooses_rows_by:
            self._choose_rows(node[name], inputs)
        added = [origins_of(part, inputs) for name in shape.adds for part in node[name]]
        return [*inputs, *added] if shape.keeps_inputs else added

    def _with(self, node: Node) -> list[Origins]:
        definition, query = node["children"]
        self._ctes[node["table_index"]] = self.outputs(definition)
        return self.outputs(query)

    def _join(self, node: Node) -> list[Origins]:
        left, right = map(self.outputs, node["children"])
        for condition in node["conditions"]:
            self._choose_rows(condition["left"], left)
            self._choose_rows(condition["right"], right)
        if node["join_type"] in JOINS_WITH_BOTH_SIDES:
            return [*left, *right]
        if node["join_type"] in JOINS_WITH_THE_LEFT_SIDE:
            return left
        raise BrokenModelError(f"nobody knows the lineage of a {node['join_type']} join")

    def _values(self, node: Node) -> list[Origins]:
        return merged([[origins_of(part, []) for part in row] for row in node["expressions"]])

    def _choose_rows(self, expressions: object, inputs: Sequence[Origins]) -> None:
        for position in positions_in(expressions):
            self.rows.update(inputs[position])


def columns_read(node: Node) -> list[Origins]:
    source = node.get("function_data", {})
    if "table" not in source:
        raise BrokenModelError(f"nobody knows the lineage of {node['qname']['path'][-1]}()")
    table, names = f"{source['schema']}.{source['table']}", node["names"]
    return [
        {Column(table, names[column["index"]]): Link.COPY} if column["index"] < len(names) else {}
        for column in node["column_indexes"]
    ]


def origins_of(expression: Node, inputs: Sequence[Origins]) -> Origins:
    if expression["type"] == "BOUND_REF":
        return inputs[expression["index"]]
    if expression["type"] == "OPERATOR_CAST":
        return origins_of(expression["children"][0], inputs)
    return {
        column: Link.CALCULATION
        for position in positions_in(expression)
        for column in inputs[position]
    }


def positions_in(expression: object) -> Iterator[int]:
    if isinstance(expression, list):
        for item in expression:
            yield from positions_in(item)
    elif isinstance(expression, dict):
        if expression.get("type") == "BOUND_REF":
            yield expression["index"]
        else:
            for name, value in expression.items():
                if name != BODY_OF_A_LAMBDA:
                    yield from positions_in(value)


def merged(branches: Sequence[Sequence[Origins]]) -> list[Origins]:
    return [merged_origins(column) for column in zip(*branches, strict=True)]


def merged_origins(branches: Sequence[Origins]) -> Origins:
    links: defaultdict[Column, set[Link]] = defaultdict(set)
    for branch in branches:
        for column, link in branch.items():
            links[column].add(link)
    return {
        column: Link.CALCULATION if Link.CALCULATION in found else Link.COPY
        for column, found in links.items()
    }
