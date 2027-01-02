import shutil
from pathlib import Path

import duckdb
import pytest

from conftest import Chain
from shelfhouse.generator import Defect
from shelfhouse.grade import Grade, MissingKeyError, grade
from shelfhouse.warehouse import MissingWarehouseError


def grade_after(chain: Chain, folder: Path, statement: str) -> Grade:
    database = folder / "changed.duckdb"
    shutil.copyfile(chain.database, database)
    with duckdb.connect(database) as connection:
        connection.execute(statement)
    return grade(database, chain.deliveries)


def test_the_warehouse_finds_every_sale_and_every_defect(chain: Chain) -> None:
    result = grade(chain.database, chain.deliveries)
    assert result.is_perfect
    assert {sales.part for sales in result.sales} == {"till", "order"}
    assert {versions.part for versions in result.versions} == {"customer", "product"}
    assert [(targets.expected, targets.loaded) for targets in result.targets] == [(24, 24)]
    assert {defect.defect for defect in result.defects} == set(Defect)
    assert sum(defect.planted for defect in result.defects) == chain.generated.defects


def test_only_rejected_lines_separate_the_warehouse_from_the_truth(chain: Chain) -> None:
    amounts = grade(chain.database, chain.deliveries).amounts
    with duckdb.connect(chain.database, read_only=True) as connection:
        announced = connection.execute(
            """
            select sum(files.total_announced) - (
                select sum(total) from core.fct_sales where channel = 'till'
            )
            from staging.till_files as files
            where files.is_current
            """
        ).fetchone()
    assert announced == (-amounts.loaded_difference,)
    assert amounts.delivered_difference > 0


@pytest.mark.parametrize(
    ("statement", "column"),
    [
        ("delete from core.fct_sales where line = 2", "missing"),
        ("insert into core.fct_sales from core.fct_sales where line = 2", "extra"),
        ("update core.fct_sales set document = document || 'x' where line = 2", "extra"),
        ("update core.fct_sales set sold_on = sold_on + 1 where line = 2", "different"),
        ("update core.fct_sales set sold_at = sold_at + interval 1 hour", "different"),
        ("update core.fct_sales set customer_code = 'C99999' where line = 2", "different"),
        ("update core.fct_sales set product_key = 'unregistered' where line = 2", "different"),
    ],
)
def test_a_wrong_sale_costs_points(
    chain: Chain, tmp_path: Path, statement: str, column: str
) -> None:
    right = grade(chain.database, chain.deliveries)
    wrong = grade_after(chain, tmp_path, statement)
    assert not wrong.is_perfect
    for before, after in zip(right.sales, wrong.sales, strict=True):
        assert getattr(after, column) > getattr(before, column)


@pytest.mark.parametrize(
    ("statement", "column"),
    [
        ("delete from core.dim_{} where is_current", "missing"),
        ("update core.dim_{} set valid_from = valid_from + 1 where is_current", "extra"),
        ("update core.dim_{} set valid_to = valid_to - 1 where is_current", "different"),
    ],
)
def test_a_wrong_version_costs_points(
    chain: Chain, tmp_path: Path, statement: str, column: str
) -> None:
    for position, dimension in enumerate(("customer", "product")):
        folder = tmp_path / dimension
        folder.mkdir()
        wrong = grade_after(chain, folder, statement.format(dimension))
        assert not wrong.is_perfect
        assert getattr(wrong.versions[position], column) > 0
        assert wrong.versions[1 - position].is_perfect


@pytest.mark.parametrize(
    ("statement", "column"),
    [
        ("delete from core.fct_targets where rep_key = 'R01'", "missing"),
        ("update core.fct_targets set rep_key = 'R09' where rep_key = 'R01'", "extra"),
        ("update core.fct_targets set target = target + 1 where rep_key = 'R01'", "different"),
        ("update core.fct_targets set sent_on = sent_on - 1 where rep_key = 'R01'", "different"),
    ],
)
def test_a_wrong_target_costs_points(
    chain: Chain, tmp_path: Path, statement: str, column: str
) -> None:
    wrong = grade_after(chain, tmp_path, statement)
    assert not wrong.is_perfect
    assert getattr(wrong.targets[0], column) == 3


def test_missed_and_invented_defects_cost_points(chain: Chain, tmp_path: Path) -> None:
    statement = "update core.findings set finding = 'wrong_clock' where finding = 'lost_zeros'"
    wrong = {defect.defect: defect for defect in grade_after(chain, tmp_path, statement).defects}
    assert wrong["lost_zeros"].missed == wrong["lost_zeros"].planted > 0
    assert wrong["wrong_clock"].invented > 0
    assert not wrong["wrong_clock"].is_perfect


def test_grading_needs_the_key_and_the_warehouse(chain: Chain, tmp_path: Path) -> None:
    with pytest.raises(MissingKeyError, match="no answer key"):
        grade(chain.database, tmp_path)
    with pytest.raises(MissingWarehouseError, match="no warehouse"):
        grade(tmp_path / "other.duckdb", chain.deliveries)
    assert list(tmp_path.iterdir()) == []
