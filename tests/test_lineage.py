from collections.abc import Iterator

import duckdb
import pytest

from conftest import Chain
from shelfhouse.lineage import Link, PlanReader, lineage_of, read_lineages
from shelfhouse.models import RAW, BrokenModelError, load_models
from shelfhouse.tracing import UnknownColumnError, trace

NOTHING: dict[str, str] = {}


@pytest.fixture(scope="module")
def shop() -> Iterator[duckdb.DuckDBPyConnection]:
    with duckdb.connect() as connection:
        connection.execute("create schema a")
        connection.execute(
            """
            create table a.sales (
                id integer, day date, store varchar, total decimal(12, 2), flags varchar[]
            )
            """
        )
        connection.execute("create table a.stores (store varchar, town varchar, size integer)")
        connection.execute("create macro a.label(written) as upper(trim(written))")
        yield connection


@pytest.mark.parametrize(
    ("query", "columns", "rows"),
    [
        pytest.param(
            "select id as number, total::varchar as written, 1 as one from a.sales",
            {"number": "=sales.id", "written": "=sales.total", "one": ""},
            "",
            id="names and types do not change a copy",
        ),
        pytest.param(
            "select * exclude (flags, day) replace (a.label(store) as store) from a.sales",
            {"id": "=sales.id", "store": "sales.store", "total": "=sales.total"},
            "",
            id="stars and macros",
        ),
        pytest.param(
            "select case when day > '2025-01-01' then total end as recent from a.sales",
            {"recent": "sales.day sales.total"},
            "",
            id="conditions are part of a calculation",
        ),
        pytest.param(
            "select id from a.sales where total > 0 order by day",
            {"id": "=sales.id"},
            "sales.total",
            id="filters choose rows",
        ),
        pytest.param(
            "select store, sum(total) filter (where id > 0) as sold, count(*) as lines "
            "from a.sales group by store",
            {"store": "=sales.store", "sold": "sales.id sales.total", "lines": ""},
            "sales.store",
            id="groups",
        ),
        pytest.param("select count(*) as lines from a.sales", {"lines": ""}, "", id="only a count"),
        pytest.param(
            "select id, lag(total) over (partition by store order by day) as before from a.sales",
            {"id": "=sales.id", "before": "sales.day sales.store sales.total"},
            "",
            id="windows",
        ),
        pytest.param(
            "select id from a.sales "
            "qualify row_number() over (partition by store order by day) = 1",
            {"id": "=sales.id"},
            "sales.day sales.store",
            id="windows that choose rows",
        ),
        pytest.param(
            "select distinct on (store) total from a.sales",
            {"total": "=sales.total"},
            "sales.store",
            id="distinct",
        ),
        pytest.param(
            "select s.id, t.town from a.sales as s left join a.stores as t "
            "on s.store = t.store and t.size > 1",
            {"id": "=sales.id", "town": "=stores.town"},
            "sales.store stores.size stores.store",
            id="joins",
        ),
        pytest.param(
            "select coalesce(s.store, t.store) as store from a.sales as s "
            "full join a.stores as t using (store)",
            {"store": "sales.store stores.store"},
            "sales.store stores.store",
            id="both sides",
        ),
        pytest.param(
            "select town from a.stores semi join a.sales using (store)",
            {"town": "=stores.town"},
            "sales.store stores.store",
            id="semi join",
        ),
        pytest.param(
            "select id, (select max(size) from a.stores) as biggest from a.sales",
            {"id": "=sales.id", "biggest": "stores.size"},
            "",
            id="subquery",
        ),
        pytest.param(
            "select store as name from a.sales union all by name "
            "select town as name from a.stores union all by name select 'none' as name",
            {"name": "=sales.store =stores.town"},
            "",
            id="union of copies",
        ),
        pytest.param(
            "select store as name from a.stores "
            "union all select upper(store) as name from a.stores",
            {"name": "stores.store"},
            "",
            id="union of a copy and a calculation",
        ),
        pytest.param(
            "select id from a.sales union select size from a.stores",
            {"id": "=sales.id =stores.size"},
            "sales.id stores.size",
            id="union without repetitions",
        ),
        pytest.param(
            "select id, unnest(flags) as flag from a.sales",
            {"id": "=sales.id", "flag": "sales.flags"},
            "sales.flags",
            id="lists that become rows",
        ),
        pytest.param(
            "select list_filter(flags, lambda flag: flag <> store) as others from a.sales",
            {"others": "sales.flags sales.store"},
            "",
            id="lambda",
        ),
        pytest.param(
            "with recent as (select store, total from a.sales where id > 0) "
            "select one.total, other.store from recent as one cross join recent as other",
            {"total": "=sales.total", "store": "=sales.store"},
            "sales.id",
            id="a step that is read twice",
        ),
        pytest.param(
            "select size, name from a.stores cross join (values ('x'), ('y')) as names (name)",
            {"size": "=stores.size", "name": ""},
            "",
            id="values",
        ),
        pytest.param(
            "unpivot (select id, store, town from a.sales join a.stores using (store)) "
            "on store, town into name kind value written",
            {"id": "=sales.id", "kind": "", "written": "sales.store stores.town"},
            "sales.store stores.store stores.town",
            id="columns that become rows",
        ),
    ],
)
def test_each_part_of_a_query_is_followed(
    shop: duckdb.DuckDBPyConnection, query: str, columns: dict[str, str], rows: str
) -> None:
    lineage = lineage_of(query, shop)
    assert {
        name: " ".join(
            f"{'=' if link is Link.COPY else ''}{column}".replace("a.", "", 1)
            for column, link in sorted(origins.items())
        )
        for name, origins in lineage.columns.items()
    } == columns
    assert " ".join(str(column).removeprefix("a.") for column in sorted(lineage.rows)) == rows


@pytest.mark.parametrize(
    ("query", "message"),
    [
        ("select id from a.sales limit 1", "lineage of LOGICAL_LIMIT"),
        ("select id from a.sales except select size from a.stores", "lineage of LOGICAL_EXCEPT"),
        ("select id from a.sales where store in (select store from a.stores)", "a MARK join"),
        ("select range as number from range(3)", r"lineage of range\(\)"),
        ("select price from a.sales", 'column "price" not found'),
    ],
)
def test_what_cannot_be_followed_is_an_error(
    shop: duckdb.DuckDBPyConnection, query: str, message: str
) -> None:
    with pytest.raises(BrokenModelError, match=message):
        lineage_of(query, shop)


def test_a_plan_with_its_columns_in_another_order_is_an_error() -> None:
    with pytest.raises(BrokenModelError, match="columns of LOGICAL_FILTER are in another order"):
        PlanReader().outputs({"type": "LOGICAL_FILTER", "children": [], "projection_map": [1, 0]})


def test_the_lineage_of_a_table_is_in_the_tables_it_reads(
    warehouse: duckdb.DuckDBPyConnection,
) -> None:
    lineages = read_lineages(warehouse)
    for model in load_models():
        lineage = lineages[model.name]
        found = {*lineage.rows, *(c for origins in lineage.columns.values() for c in origins)}
        if model.layer != RAW:
            assert {column.table for column in found} == model.reads
        assert all(column.name in lineages[column.table].columns for column in found)


def test_a_trace_goes_down_to_the_files_and_up_to_the_answers(chain: Chain) -> None:
    assert trace(chain.database, "core.dim_rep.rep_name") == [
        "comes from",
        "  staging.reps.rep_name, copied",
        "    raw.reps.name, in erp/*/reps_*.csv",
        "its rows are chosen by",
        "  staging.reps.exported_on",
        "  staging.reps.rep_code",
        "goes to",
        "  marts.rep_results: rep_name",
        "  marts.rep_coverage: rep_name",
    ]
    assert trace(chain.database, "raw.customers.rep") == [
        "comes from",
        "  erp/*/customers_*.csv",
        "goes to",
        "  staging.customers: rep_code",
        "  core.dim_customer: rep_key",
        "  marts.portfolio: rep_key",
        "  marts.customer_segments: rep_key",
        "  marts.rep_coverage: rep_key",
        "chooses or groups the rows of",
        "  staging.record_versions",
        "  marts.rep_coverage",
    ]
    assert trace(chain.database, "raw.targets.name") == ["comes from", "  targets/targets_*.csv"]


def test_a_trace_opens_each_origin_once(chain: Chain) -> None:
    printed = trace(chain.database, "marts.months.has_full_year")
    days = [
        "core.fct_sales.sold_on",
        "core.fct_targets.month",
        "staging.register_files.exported_on",
    ]
    assert [line for line in printed if line.endswith("as above")] == [
        "      raw.files.file, as above",
        *(f"    {day}, as above" for day in days * 2),
    ]


@pytest.mark.parametrize("name", ["core.fct_sales.price", "fct_sales.total", "total", ""])
def test_tracing_a_column_that_does_not_exist_is_an_error(chain: Chain, name: str) -> None:
    with pytest.raises(UnknownColumnError, match=f"no column {name}"):
        trace(chain.database, name)
