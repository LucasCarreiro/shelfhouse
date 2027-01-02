import re
from dataclasses import replace
from pathlib import Path

import duckdb
import pytest

from conftest import Chain
from shelfhouse.contracts import ColumnContract
from shelfhouse.dictionary import (
    Table,
    meaning_of_the_copied,
    meanings_of,
    read_tables,
    render_dictionary,
)
from shelfhouse.lineage import Column, Link, read_lineages
from shelfhouse.models import BrokenModelError, load_models

PAGES = Path(__file__).parent.parent / "docs" / "dictionary"


@pytest.fixture(scope="module")
def tables(chain: Chain) -> list[Table]:
    return read_tables(chain.database)


def test_the_pages_are_up_to_date(tables: list[Table]) -> None:
    written = {page.name: page.read_text("utf-8") for page in PAGES.iterdir()}
    assert render_dictionary(tables) == written


def test_every_link_to_a_table_has_a_title_to_land_on(tables: list[Table]) -> None:
    pages = render_dictionary(tables)
    titles = {
        f"{name}#{title.replace('.', '')}"
        for name, text in pages.items()
        for title in re.findall(r"^## (\S+)$", text, flags=re.MULTILINE)
    }
    links = {link for text in pages.values() for link in re.findall(r"\]\((\w+\.md#\w+)\)", text)}
    assert len(links) == len(load_models())
    assert links <= titles


def test_a_copy_has_the_meaning_of_the_original(tables: list[Table]) -> None:
    meanings = {table.model.name: table.meanings for table in tables}
    assert (
        meanings["marts.rep_results"]["rep_name"]
        == meanings["core.dim_rep"]["rep_name"]
        == meanings["staging.reps"]["rep_name"]
        == "Name of the rep."
    )


def test_no_meaning_is_written_where_it_would_be_inherited(
    warehouse: duckdb.DuckDBPyConnection,
) -> None:
    models, lineages = load_models(), read_lineages(warehouse)
    meanings = meanings_of(models, lineages)
    assert [
        f"{model.name}.{name}"
        for model in models
        for name, column in model.contract.columns.items()
        if column.about == meaning_of_the_copied(lineages[model.name].columns[name], meanings) != ""
    ] == []


def test_a_calculated_column_needs_a_meaning_of_its_own(
    warehouse: duckdb.DuckDBPyConnection,
) -> None:
    models = [
        replace(
            model,
            contract=replace(
                model.contract, columns={**model.contract.columns, "sold": ColumnContract()}
            ),
        )
        if model.name == "marts.rep_results"
        else model
        for model in load_models()
    ]
    with pytest.raises(BrokenModelError, match=r"marts\.rep_results\.sold is not a copy"):
        meanings_of(models, read_lineages(warehouse))


def test_two_originals_give_a_meaning_only_when_they_agree() -> None:
    one, two, three = Column("a", "one"), Column("a", "two"), Column("a", "three")
    meanings = {one: "Code.", two: "Code.", three: "Name."}
    assert meaning_of_the_copied({one: Link.COPY, two: Link.COPY}, meanings) == "Code."
    assert meaning_of_the_copied({one: Link.COPY, three: Link.COPY}, meanings) == ""
    assert meaning_of_the_copied({one: Link.CALCULATION}, meanings) == ""
    assert meaning_of_the_copied({}, meanings) == ""
