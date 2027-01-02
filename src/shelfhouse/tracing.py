from collections.abc import Iterable, Iterator, Mapping
from pathlib import Path

from shelfhouse.deliveries import FEEDS
from shelfhouse.lineage import Column, Lineage, Link, read_lineages
from shelfhouse.models import RAW
from shelfhouse.warehouse import read_warehouse


class UnknownColumnError(Exception):
    pass


def trace(database: Path, name: str) -> list[str]:
    with read_warehouse(database) as connection:
        lineages = read_lineages(connection)
    table, _, column = name.rpartition(".")
    if table not in lineages or column not in lineages[table].columns:
        raise UnknownColumnError(
            f"there is no column {name}; write the layer too, as in core.fct_sales.total"
        )
    start = Column(table, column)
    return [
        *section("comes from", [*files_of(start), *origins_below(start, lineages, set())]),
        *section("its rows are chosen by", map(str, sorted(lineages[table].rows))),
        *uses_above(start, lineages),
    ]


def files_of(column: Column) -> list[str]:
    layer, _, feed = column.table.partition(".")
    return [FEEDS[feed]] if layer == RAW and feed in FEEDS else []


def section(title: str, lines: Iterable[str]) -> list[str]:
    found = [f"  {line}" for line in lines]
    return [title, *found] if found else []


def origins_below(
    column: Column, lineages: Mapping[str, Lineage], shown: set[Column]
) -> Iterator[str]:
    for origin, link in sorted(lineages[column.table].columns[column.name].items()):
        copied = ["copied"] if link is Link.COPY else []
        if origin in shown:
            yield ", ".join((str(origin), *copied, "as above"))
            continue
        shown.add(origin)
        yield ", ".join((str(origin), *copied, *(f"in {files}" for files in files_of(origin))))
        yield from (f"  {below}" for below in origins_below(origin, lineages, shown))


def uses_above(start: Column, lineages: Mapping[str, Lineage]) -> Iterator[str]:
    reached = {start}
    changed: dict[str, list[str]] = {}
    chosen = []
    for table, lineage in lineages.items():
        names = [name for name, origins in lineage.columns.items() if reached & origins.keys()]
        if names:
            changed[table] = names
            reached |= {Column(table, name) for name in names}
        if reached & lineage.rows:
            chosen.append(table)
    yield from section(
        "goes to", (f"{table}: {', '.join(names)}" for table, names in changed.items())
    )
    yield from section("chooses or groups the rows of", chosen)
