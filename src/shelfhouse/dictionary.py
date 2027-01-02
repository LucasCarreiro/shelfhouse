from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from shelfhouse.checks import column_types
from shelfhouse.contracts import ColumnContract, is_list
from shelfhouse.deliveries import FEEDS
from shelfhouse.lineage import Column, Lineage, Link, Origins, read_lineages
from shelfhouse.models import LAYERS, RAW, BrokenModelError, Model, load_models
from shelfhouse.warehouse import read_warehouse

LAYER_TITLES = {
    "raw": "Every row of every file, as text. Nothing is corrected and nothing is missing.",
    "staging": "The same rows with types, repaired when something proves the right value, "
    "and with one outcome for each.",
    "core": "The star schema: what was sold, the targets, and the history of customers and prices.",
    "marts": "The answers, in each month.",
    "audit": "The proof that nothing was lost between the files and the answers.",
}
QUERIES = "../../src/shelfhouse/sql"


@dataclass(frozen=True, slots=True)
class Table:
    model: Model
    types: Mapping[str, str]
    lineage: Lineage
    meanings: Mapping[str, str]
    read_by: tuple[str, ...]


def write_dictionary(database: Path, folder: Path) -> list[Path]:
    pages = render_dictionary(read_tables(database))
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in pages.items():
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return [folder / name for name in pages]


def read_tables(database: Path) -> list[Table]:
    models = load_models()
    with read_warehouse(database) as connection:
        lineages = read_lineages(connection)
        types = {model.name: column_types(connection, model.name) for model in models}
    meanings = meanings_of(models, lineages)
    return [
        Table(
            model,
            types[model.name],
            lineages[model.name],
            {name: meanings[Column(model.name, name)] for name in types[model.name]},
            tuple(sorted(other.name for other in models if model.name in other.reads)),
        )
        for model in sorted(models, key=lambda model: model.name)
    ]


def meanings_of(models: Sequence[Model], lineages: Mapping[str, Lineage]) -> dict[Column, str]:
    meanings: dict[Column, str] = {}
    for model in models:
        for name, origins in lineages[model.name].columns.items():
            written = model.contract.columns.get(name, ColumnContract()).about
            meaning = written or meaning_of_the_copied(origins, meanings)
            if not meaning:
                raise BrokenModelError(
                    f"{model.name}.{name} is not a copy of one thing, so it needs an `about`"
                )
            meanings[Column(model.name, name)] = meaning
    return meanings


def meaning_of_the_copied(origins: Origins, meanings: Mapping[Column, str]) -> str:
    if Link.CALCULATION in origins.values():
        return ""
    found = {meanings[origin] for origin in origins}
    return found.pop() if len(found) == 1 else ""


def render_dictionary(tables: Sequence[Table]) -> dict[str, str]:
    pages = {"README.md": "\n".join(index_page(tables))}
    for layer in LAYERS:
        chosen = [table for table in tables if table.model.layer == layer]
        pages[f"{layer}.md"] = "\n".join(layer_page(layer, chosen))
    return pages


def index_page(tables: Sequence[Table]) -> Iterator[str]:
    yield "# Data dictionary"
    yield ""
    yield (
        "Every table and column of the warehouse. `shelfhouse dictionary` writes these pages from "
        "the contracts and the queries in [src/shelfhouse/sql](../../src/shelfhouse/sql), and the "
        "tests fail when a page is out of date."
    )
    for layer in LAYERS:
        yield ""
        yield f"## {layer}"
        yield ""
        yield LAYER_TITLES[layer]
        yield ""
        yield "| Table | One row is | Columns |"
        yield "| --- | --- | ---: |"
        for table in tables:
            if table.model.layer == layer:
                about = table.model.contract.about
                yield f"| {link_to(table.model.name)} | {cell(about)} | {len(table.types)} |"
    yield ""


def layer_page(layer: str, tables: Sequence[Table]) -> Iterator[str]:
    yield f"# {layer}"
    yield ""
    yield (
        f"{LAYER_TITLES[layer]} A column without a text in *When it is empty* is never empty. "
        "[All the tables](README.md)."
    )
    for table in tables:
        yield ""
        yield from table_section(table)
    yield ""


def table_section(table: Table) -> Iterator[str]:
    model, contract = table.model, table.model.contract
    yield f"## {model.name}"
    yield ""
    yield f"{contract.about} [Query]({QUERIES}/{model.layer}/{model.table}.sql)."
    yield ""
    yield f"- Key: {', '.join(f'`{name}`' for name in contract.key)}"
    for condition in contract.always:
        yield f"- Always true: `{condition}`"
    if model.layer == RAW and model.table in FEEDS:
        yield f"- Files: `{FEEDS[model.table]}`"
    if model.reads:
        yield f"- Reads: {', '.join(link_to(name) for name in sorted(model.reads))}"
    if table.read_by:
        yield f"- Read by: {', '.join(link_to(name) for name in table.read_by)}"
    if table.lineage.rows:
        chosen = ", ".join(f"`{column}`" for column in sorted(table.lineage.rows))
        yield f"- Rows chosen by: {chosen}"
    yield ""
    yield "| Column | Type | What it is | When it is empty | Comes from |"
    yield "| --- | --- | --- | --- | --- |"
    for name, kind in table.types.items():
        rules = contract.columns.get(name, ColumnContract())
        cells = (
            f"`{name}`",
            kind.lower(),
            " ".join((table.meanings[name], *details(rules, kind))),
            emptiness(rules),
            origins_in_words(table.lineage.columns[name]),
        )
        yield f"| {' | '.join(map(cell, cells))} |"


def details(rules: ColumnContract, kind: str) -> Iterator[str]:
    if rules.values:
        quantity = "Any" if is_list(kind) else "One"
        yield f"{quantity} of {', '.join(f'`{value}`' for value in rules.values)}."
    if rules.references:
        yield f"Always in `{rules.references}`."


def emptiness(rules: ColumnContract) -> str:
    return f"`{rules.empty_when}`" if rules.empty_when else rules.may_be_empty


def origins_in_words(origins: Origins) -> str:
    return ", ".join(
        f"copy of `{column}`" if link is Link.COPY else f"`{column}`"
        for column, link in sorted(origins.items())
    )


def link_to(name: str) -> str:
    layer, _, _ = name.partition(".")
    return f"[{name}]({layer}.md#{name.replace('.', '')})"


def cell(text: str) -> str:
    return text.replace("|", "\\|")
