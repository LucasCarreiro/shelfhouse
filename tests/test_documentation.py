import re
from pathlib import Path

import duckdb
import pytest

from conftest import Chain
from shelfhouse.checks import column_types, rules_for
from shelfhouse.generator import Defect
from shelfhouse.models import SQL, load_models, read_queries

ROOT = Path(__file__).parent.parent
PAGES = (ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md")))


def test_every_defect_is_described_once() -> None:
    page = (ROOT / "docs" / "deliveries.md").read_text("utf-8")
    described = re.findall(r"^\| `(\w+)` \|", page, flags=re.MULTILINE)
    assert sorted(described) == sorted(Defect)


def test_the_readme_counts_the_checks_and_the_defects(chain: Chain) -> None:
    readme = (ROOT / "README.md").read_text("utf-8")
    models, checks = load_models(), list(read_queries(SQL / "checks"))
    with duckdb.connect(chain.database, read_only=True) as connection:
        types = {model.name: column_types(connection, model.name) for model in models}
    rules = len(models) + sum(len(rules_for(model, types[model.name])) for model in models)
    assert f"{{{len(models)} contracts<br>and {len(checks)} checks}}" in readme
    assert f"{len(models)} tables and {sum(map(len, types.values()))} columns" in readme
    assert f"There are {rules} rules" in readme
    assert f"all {len(Defect)} defects" in readme


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.relative_to(ROOT).as_posix())
def test_links_between_pages_lead_somewhere(page: Path) -> None:
    targets = re.findall(r"\]\((?!https?://)([^)#]+)", page.read_text("utf-8"))
    assert [target for target in targets if not (page.parent / target).exists()] == []
