import re
from pathlib import Path

import pytest

from shelfhouse.generator import Defect
from shelfhouse.warehouse import SQL, read_queries

ROOT = Path(__file__).parent.parent
PAGES = (ROOT / "README.md", *sorted((ROOT / "docs").glob("*.md")))


def test_every_defect_is_described_once() -> None:
    page = (ROOT / "docs" / "deliveries.md").read_text("utf-8")
    described = re.findall(r"^\| `(\w+)` \|", page, flags=re.MULTILINE)
    assert sorted(described) == sorted(Defect)


def test_the_readme_counts_the_checks_and_the_defects() -> None:
    readme = (ROOT / "README.md").read_text("utf-8")
    checks = len(list(read_queries(SQL / "checks")))
    assert f"{{{checks} checks}}" in readme
    assert f"all {len(Defect)} defects" in readme


@pytest.mark.parametrize("page", PAGES, ids=lambda page: page.name)
def test_links_between_pages_lead_somewhere(page: Path) -> None:
    targets = re.findall(r"\]\((?!https?://)([^)#]+)", page.read_text("utf-8"))
    assert [target for target in targets if not (page.parent / target).exists()] == []
