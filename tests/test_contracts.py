from dataclasses import replace

import duckdb
import pytest

from handmade import HandmadeDeliveries, customer, order_event, till_line
from shelfhouse.checks import FailedCheckError, run_checks
from shelfhouse.contracts import BrokenContractError, parse_contract, rules_of
from shelfhouse.models import SQL, BrokenModelError, fingerprints, load_models, read_contract

TYPES = {"id": "INTEGER", "name": "VARCHAR", "tags": "VARCHAR[]"}


def test_a_column_is_never_empty_unless_the_contract_says_when() -> None:
    contract = parse_contract(
        """
        about = "Something."
        key = ["id"]

        [columns]
        name.empty_when = "id = 0"

        [as_written]
        tags = "Labels."
        """
    )
    assert [rule.text for rule in rules_of(contract, TYPES)] == [
        "`id` is never empty",
        "`name` is empty when `id = 0`, and only then",
    ]


@pytest.mark.parametrize(
    ("contract", "column", "broken"),
    [
        pytest.param(
            """columns.name.empty_when = "tags = ['none']" """,
            "name",
            [1],
            id="a condition that is unknown does not excuse an empty column",
        ),
        pytest.param(
            """always = ["len(tags) > 0"]""",
            "",
            [1, 3],
            id="what is unknown is not true",
        ),
        pytest.param(
            """columns.name.references = "colors.name" """,
            "name",
            [1, 2, 4],
            id="an empty name in the other table does not make every name right",
        ),
    ],
)
def test_empty_values_do_not_hide_a_mistake(contract: str, column: str, broken: list[int]) -> None:
    rules = rules_of(parse_contract(f'about = "Something."\nkey = ["id"]\n{contract}'), TYPES)
    conditions = [rule.is_broken for rule in rules if rule.column == column]
    with duckdb.connect() as connection:
        connection.execute("create table colors as from (values ('red'), (null)) as colors (name)")
        connection.execute(
            """
            create table things as
            from (
                values
                    (1, null, null),
                    (2, null, ['none']),
                    (3, 'red', null),
                    (4, 'blue', ['new'])
            ) as things (id, name, tags)
            """
        )
        found = connection.execute(
            f"select id from things where {' or '.join(conditions)} order by id"
        ).fetchall()
    assert [number for (number,) in found] == broken


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('key = ["id"]', "no about"),
        ('about = "Something."', "no key"),
        ('about = "Something."\nkey = ["id"]\nunique = true', "what unique means"),
        ('about = "Something."\nkey = ["id"]\ncolumns.name.empty = true', "what empty means"),
    ],
)
def test_a_contract_that_nobody_would_check_is_an_error(text: str, message: str) -> None:
    with pytest.raises(BrokenContractError, match=message):
        parse_contract(text)


@pytest.mark.parametrize("text", ['key = ["code"]', 'key = ["id"]\ncolumns.code = "Code."'])
def test_a_contract_about_a_column_that_does_not_exist_is_an_error(text: str) -> None:
    with pytest.raises(BrokenContractError, match="no column code"):
        list(rules_of(parse_contract(f'about = "Something."\n{text}'), TYPES))


def test_a_contract_of_another_table_is_named(deliveries: HandmadeDeliveries) -> None:
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute("alter table marts.portfolio rename column rep_key to rep")
        with pytest.raises(
            BrokenModelError, match=r"the contract of marts\.portfolio .*no column rep_key"
        ):
            run_checks(connection)


def test_every_table_has_a_contract_and_every_contract_a_table() -> None:
    for layer in SQL.iterdir():
        contracts = {file.name for file in layer.iterdir() if file.name.endswith(".toml")}
        tables = {f"{model.table}.toml" for model in load_models() if model.layer == layer.name}
        assert contracts == tables
    with pytest.raises(BrokenModelError, match=r"the contract of core\.fct_returns"):
        read_contract("core", "fct_returns")


@pytest.mark.parametrize(
    ("change", "problem", "shown"),
    [
        (
            "insert into core.fct_sales from core.fct_sales where channel = 'till'",
            "core.fct_sales: no two rows have the same channel, document, line: 1 row",
            "channel=till, document=S01-2025-03-04-1-0001, line=1, copies=2",
        ),
        (
            "update core.fct_sales set rep_key = null where channel = 'order'",
            "core.fct_sales: `rep_key` is never empty: 1 row",
            "channel=order, document=A, line=1, rep_key=None",
        ),
        (
            "update core.fct_sales set sold_at = null",
            "core.fct_sales: `sold_at` is empty when `list_contains(flags, 'wrong_clock')`, "
            "and only then: 2 rows",
            "channel=till, document=S01-2025-03-04-1-0001, line=1, sold_at=None",
        ),
        (
            "update staging.till_lines set rejected_for = 'wrong_total'",
            "staging.till_lines: `rejected_for` is empty when `outcome <> 'rejected'`, "
            "and only then: 1 row",
            "file=S01_2025-03-04.csv, row_number=2, rejected_for=wrong_total",
        ),
        (
            "update marts.product_classes set class = 'D' "
            "where sold > 300 and month = '2025-03-01'",
            "marts.product_classes: `class` is only `A`, `B`, `C`: 1 row",
            "month=2025-03-01, product_code=010001, class=D",
        ),
        (
            "update core.fct_sales set flags = ['lost_zeros', 'odd'] where channel = 'till'",
            "core.fct_sales: `flags` is only `month_first_date`, `wrong_clock`, `lost_zeros`, "
            "`missing_quantity`, `price_without_decimals`, `customer_code_format`, "
            "`decimal_comma`, `unknown_product`, `unknown_customer`: 1 row",
            "channel=till, document=S01-2025-03-04-1-0001, line=1, flags=['lost_zeros', 'odd']",
        ),
        (
            "update core.fct_sales set store_key = 'S99' where channel = 'till'",
            "core.fct_sales: `store_key` is in `core.dim_store.store_key`: 1 row",
            "channel=till, document=S01-2025-03-04-1-0001, line=1, store_key=S99",
        ),
        (
            "update core.fct_targets set rep_key = 'R99' where month = '2025-02-01'",
            "core.fct_targets: `rep_key` is in `core.dim_rep.rep_key`: 1 row",
            "  rep_key=R99, month=2025-02-01",
        ),
        (
            "update core.fct_sales set total = total + 1 where channel = 'order'",
            "core.fct_sales: `quantity * unit_price - discount = total`: 1 row",
            "total=480.40",
        ),
    ],
)
def test_each_kind_of_rule_finds_the_row_that_breaks_it(
    deliveries: HandmadeDeliveries, change: str, problem: str, shown: str
) -> None:
    deliveries.till_file("S01_2025-03-04.csv", till_line(), total="159,80")
    deliveries.order_file("2025-03-05", order_event("A-1", "2025-03-05T12:00:00Z"))
    deliveries.build()
    with duckdb.connect(deliveries.database) as connection:
        connection.execute(change)
        with pytest.raises(FailedCheckError) as failure:
            run_checks(connection)
    lines = str(failure.value).splitlines()
    assert problem in lines
    assert any(shown in line for line in lines[lines.index(problem) + 1 :])


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"rep": "R99"}, "core.dim_customer: `rep_key` is in `core.dim_rep.rep_key`: 1 row"),
        ({"rep": ""}, "staging.customers: `rep_code` is never empty: 1 row"),
        ({"status": "blocked"}, "staging.customers: `status` is only `active`, `inactive`: 1 row"),
    ],
)
def test_a_register_that_would_lose_a_customer_in_the_reports_stops_the_build(
    deliveries: HandmadeDeliveries, changes: dict[str, str], problem: str
) -> None:
    deliveries.register("customers", "2025-03-04", customer(**changes))
    with pytest.raises(FailedCheckError) as failure:
        deliveries.build()
    assert problem in str(failure.value).splitlines()


def test_another_contract_is_checked_on_what_is_already_loaded(
    deliveries: HandmadeDeliveries, monkeypatch: pytest.MonkeyPatch
) -> None:
    deliveries.build()
    models = load_models()
    stricter = [
        replace(model, contract=replace(model.contract, always=("town <> 'Porto Lume'",)))
        if model.name == "core.dim_store"
        else model
        for model in models
    ]
    assert fingerprints(stricter).raw == fingerprints(models).raw
    for module in ("warehouse", "checks"):
        monkeypatch.setattr(f"shelfhouse.{module}.load_models", lambda: stricter)
    with pytest.raises(FailedCheckError, match=r"core\.dim_store: `town <> 'Porto Lume'`: 1 row"):
        deliveries.build()
