import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from handmade import HandmadeDeliveries, till_line
from shelfhouse.cli import DONE, FAILED, UNUSABLE, main
from shelfhouse.models import LAYERS


def shelfhouse(folder: Path, *arguments: str, zone: str = "UTC") -> str:
    finished = subprocess.run(
        [sys.executable, "-m", "shelfhouse", *arguments],
        cwd=folder,
        env=os.environ | {"TZ": zone, "PYTHONIOENCODING": "utf-8"},
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    assert (finished.returncode, finished.stderr) == (DONE, "")
    return finished.stdout


@pytest.mark.parametrize("zone", ["UTC", "Asia/Tokyo"])
def test_generate_build_and_grade(tmp_path: Path, zone: str) -> None:
    generated = shelfhouse(
        tmp_path, "generate", "--start", "2025-03-01", "--end", "2025-03-31", zone=zone
    )
    assert "31 order files, 124 register files and 1 target sheet\n" in generated
    built = shelfhouse(tmp_path, "build", zone=zone)
    assert "core.fct_sales" in built
    assert built.endswith("38 contracts and 9 checks passed\n")
    assert shelfhouse(tmp_path, "build", zone=zone) == "nothing new\n"
    graded = shelfhouse(tmp_path, "grade", zone=zone)
    assert "customer versions" in graded
    assert "repeated_line" in graded
    assert "sold in rep_results" in shelfhouse(tmp_path, "reconcile", zone=zone)
    assert "in orders/*.jsonl" in shelfhouse(tmp_path, "trace", "marts.rep_results.sold", zone=zone)
    pages = shelfhouse(tmp_path, "dictionary", "--out", "pages", zone=zone).split()
    assert len(pages) == len(LAYERS) + 1
    assert (tmp_path / pages[0]).read_text("utf-8").startswith("# Data dictionary\n")


def test_a_failed_check_has_its_own_status(
    deliveries: HandmadeDeliveries, capsys: pytest.CaptureFixture[str]
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="1,00")
    arguments = ["--deliveries", str(deliveries.folder), "--database", str(deliveries.database)]
    assert main(["build", *arguments]) == FAILED
    error = capsys.readouterr().err
    assert "totals_agree" in error
    assert "left as it was" in error


def test_totals_that_do_not_agree_have_the_same_status(
    deliveries: HandmadeDeliveries, capsys: pytest.CaptureFixture[str]
) -> None:
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute("update audit.totals set found = 5 where total = 'sold in rep_results'")
    assert main(["reconcile", "--database", str(deliveries.database)]) == FAILED
    printed = capsys.readouterr()
    assert "sold in rep_results" in printed.out
    assert printed.err.startswith("totals_agree: 1 row\n")


@pytest.mark.parametrize(
    "arguments",
    [["reconcile"], ["trace", "core.fct_sales.total"], ["dictionary", "--out", "pages"]],
)
def test_a_warehouse_of_other_queries_has_to_be_built_again(
    deliveries: HandmadeDeliveries, capsys: pytest.CaptureFixture[str], arguments: list[str]
) -> None:
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute("update meta.queries set derived = 'older'")
    assert main([*arguments, "--database", str(deliveries.database)]) == UNUSABLE
    assert "built with other queries" in capsys.readouterr().err


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["reconcile"], "no warehouse in shelfhouse.duckdb"),
        (["build", "--deliveries", "nowhere"], "there is no folder nowhere"),
        (["grade", "--deliveries", "nowhere"], "no answer key"),
        (["generate", "--start", "2025-02-01", "--end", "2025-01-01"], "before the first day"),
    ],
)
def test_unusable_input_is_explained_in_one_line(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    arguments: list[str],
    message: str,
) -> None:
    monkeypatch.chdir(tmp_path)
    assert main(arguments) == UNUSABLE
    error = capsys.readouterr().err
    assert message in error
    assert error.count("\n") == 1
    assert list(tmp_path.iterdir()) == []
