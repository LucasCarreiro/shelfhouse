from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

import duckdb

from shelfhouse.contracts import BrokenContractError, Rule, rules_of
from shelfhouse.models import SQL, BrokenModelError, Model, load_models, read_queries

SHOWN_ROWS = 5


class FailedCheckError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class Checked:
    contracts: int
    checks: int


NOTHING_CHECKED = Checked(contracts=0, checks=0)


def run_checks(connection: duckdb.DuckDBPyConnection) -> Checked:
    models = load_models()
    checks = list(read_queries(SQL / "checks"))
    problems = [problem for model in models for problem in broken_rules(connection, model)]
    for name, query in checks:
        problems += broken_rows(connection, name, query)
    if problems:
        raise FailedCheckError("\n".join(problems))
    return Checked(contracts=len(models), checks=len(checks))


def broken_rules(connection: duckdb.DuckDBPyConnection, model: Model) -> Iterator[str]:
    key = ", ".join(model.contract.key)
    yield from broken_rows(
        connection,
        f"{model.name}: no two rows have the same {key}",
        f"select {key}, count(*) as copies from {model.name} group by all having copies > 1",
    )
    rules = rules_for(model, column_types(connection, model.name))
    counted = ", ".join(f"count(*) filter (where {rule.is_broken})" for rule in rules)
    counts = connection.execute(f"select {counted} from {model.name}").fetchone()
    for rule, broken in zip(rules, counts or (), strict=True):
        if broken:
            shown = [*dict.fromkeys((*model.contract.key, rule.column))] if rule.column else ["*"]
            yield from broken_rows(
                connection,
                f"{model.name}: {rule.text}",
                f"select {', '.join(shown)} from {model.name} where {rule.is_broken}",
            )


def rules_for(model: Model, types: Mapping[str, str]) -> list[Rule]:
    try:
        return list(rules_of(model.contract, types))
    except BrokenContractError as problem:
        raise BrokenModelError(f"the contract of {model.name} cannot be used: {problem}") from None


def column_types(connection: duckdb.DuckDBPyConnection, table: str) -> dict[str, str]:
    rows: Sequence[tuple[str, str]] = connection.execute(
        f"select column_name, column_type from (describe {table})"
    ).fetchall()
    return dict(rows)


def broken_rows(connection: duckdb.DuckDBPyConnection, name: str, query: str) -> Iterator[str]:
    result = connection.execute(query)
    columns = [column[0] for column in result.description or []]
    broken = result.fetchall()
    if broken:
        shown = [
            ", ".join(f"{column}={value}" for column, value in zip(columns, row, strict=True))
            for row in broken[:SHOWN_ROWS]
        ]
        count = "1 row" if len(broken) == 1 else f"{len(broken):,} rows"
        yield "\n  ".join((f"{name}: {count}", *shown))
