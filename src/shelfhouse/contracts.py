import tomllib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, fields
from typing import Any

AS_WRITTEN = "Nothing is checked before `staging`."


class BrokenContractError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ColumnContract:
    about: str = ""
    values: tuple[str, ...] = ()
    references: str = ""
    empty_when: str = ""
    may_be_empty: str = ""


@dataclass(frozen=True, slots=True)
class Contract:
    about: str
    key: tuple[str, ...]
    always: tuple[str, ...] = ()
    columns: Mapping[str, ColumnContract] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Rule:
    text: str
    is_broken: str
    column: str = ""


def parse_contract(text: str) -> Contract:
    written = tomllib.loads(text)
    columns = {name: column_contract(entry) for name, entry in written.pop("columns", {}).items()}
    for name, about in written.pop("as_written", {}).items():
        columns[name] = ColumnContract(about, may_be_empty=AS_WRITTEN)
    missing = {"about", "key"} - written.keys()
    if missing:
        raise BrokenContractError(f"there is no {' and no '.join(sorted(missing))}")
    return Contract(**known(written, Contract), columns=columns)


def column_contract(entry: str | dict[str, Any]) -> ColumnContract:
    if isinstance(entry, str):
        return ColumnContract(entry)
    return ColumnContract(**known(entry, ColumnContract))


def known(written: dict[str, Any], kind: type) -> dict[str, Any]:
    names = {item.name for item in fields(kind)}
    unknown = written.keys() - names
    if unknown:
        raise BrokenContractError(f"nobody knows what {', '.join(sorted(unknown))} means")
    return {
        name: tuple(value) if isinstance(value, list) else value for name, value in written.items()
    }


def rules_of(contract: Contract, types: Mapping[str, str]) -> Iterator[Rule]:
    unknown = {*contract.key, *contract.columns} - types.keys()
    if unknown:
        raise BrokenContractError(f"there is no column {', '.join(sorted(unknown))}")
    for name, kind in types.items():
        yield from rules_of_column(name, kind, contract.columns.get(name, ColumnContract()))
    for condition in contract.always:
        yield Rule(f"`{condition}`", f"({condition}) is not true")


def rules_of_column(name: str, kind: str, column: ColumnContract) -> Iterator[Rule]:
    if column.empty_when:
        yield Rule(
            f"`{name}` is empty when `{column.empty_when}`, and only then",
            f"({name} is null) <> coalesce({column.empty_when}, false)",
            name,
        )
    elif not column.may_be_empty:
        yield Rule(f"`{name}` is never empty", f"{name} is null", name)
    if column.values:
        allowed = ", ".join(f"'{value}'" for value in column.values)
        found = name if is_list(kind) else f"[{name}]"
        yield Rule(
            f"`{name}` is only {', '.join(f'`{value}`' for value in column.values)}",
            f"{name} is not null and not list_has_all([{allowed}], {found})",
            name,
        )
    if column.references:
        table, _, key = column.references.rpartition(".")
        yield Rule(
            f"`{name}` is in `{column.references}`",
            f"{name} not in (select {key} from {table} where {key} is not null)",
            name,
        )


def is_list(kind: str) -> bool:
    return kind.endswith("[]")
