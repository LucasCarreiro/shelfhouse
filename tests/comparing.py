from pathlib import Path

import duckdb


def tables_that_differ(first: Path, second: Path) -> list[str]:
    with duckdb.connect() as connection:
        for name, database in (("first", first), ("second", second)):
            connection.execute(f"attach '{database}' as {name} (read_only)")
        tables = [
            {
                row[0]
                for row in connection.execute(
                    """
                    select schema_name || '.' || table_name
                    from duckdb_tables()
                    where database_name = $1 and schema_name <> 'meta'
                    """,
                    [name],
                ).fetchall()
            }
            for name in ("first", "second")
        ]
        assert tables[0] == tables[1]
        assert len(tables[0]) > 20
        return [table for table in sorted(tables[0]) if differs(connection, table)]


def differs(connection: duckdb.DuckDBPyConnection, table: str) -> bool:
    return any(
        connection.execute(f"(from {one}.{table}) except all (from {other}.{table})").fetchall()
        for one, other in (("first", "second"), ("second", "first"))
    )
