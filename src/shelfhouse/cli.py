import argparse
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import duckdb

from shelfhouse import __version__
from shelfhouse.checks import FailedCheckError
from shelfhouse.deliveries import AmbiguousFileError, MissingFeedError
from shelfhouse.dictionary import write_dictionary
from shelfhouse.generator import Period, generate
from shelfhouse.grade import MissingKeyError, grade
from shelfhouse.models import BrokenModelError
from shelfhouse.reconciliation import reconcile
from shelfhouse.reports import describe_grade, describe_reconciliation
from shelfhouse.tracing import UnknownColumnError, trace
from shelfhouse.warehouse import (
    NOTHING_NEW,
    LostFilesError,
    MissingWarehouseError,
    OutdatedWarehouseError,
    build,
)
from shelfhouse.workshop import Built

DONE = 0
FAILED = 1
UNUSABLE = 2


def main(arguments: Sequence[str] | None = None) -> int:
    options = parser().parse_args(arguments)
    try:
        return int(options.run(options))
    except FailedCheckError as problem:
        print(f"check failed: {problem}", file=sys.stderr)
        print("the warehouse was left as it was", file=sys.stderr)
        return FAILED
    except (
        AmbiguousFileError,
        BrokenModelError,
        LostFilesError,
        MissingFeedError,
        MissingKeyError,
        MissingWarehouseError,
        OSError,
        OutdatedWarehouseError,
        UnknownColumnError,
        ValueError,
        duckdb.Error,
    ) as problem:
        print(f"shelfhouse: {problem}", file=sys.stderr)
        return UNUSABLE


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(
        prog="shelfhouse",
        description="A retail warehouse on DuckDB, with messy deliveries and an answer key.",
    )
    root.add_argument("--version", action="version", version=f"shelfhouse {__version__}")
    commands = root.add_subparsers(required=True, metavar="command")

    generating = commands.add_parser("generate", help="write the deliveries of an invented chain")
    generating.add_argument("--seed", type=int, default=7, help="same seed, same files (default 7)")
    generating.add_argument("--start", type=date.fromisoformat, default=date(2024, 1, 1))
    generating.add_argument("--end", type=date.fromisoformat, default=date(2025, 12, 31))
    add_deliveries(generating)
    generating.set_defaults(run=run_generate)

    building = commands.add_parser("build", help="load the files that are new or different")
    building.add_argument(
        "--until",
        type=date.fromisoformat,
        metavar="DAY",
        help="leave out the files of the days after this one",
    )
    add_deliveries(building)
    add_database(building)
    building.set_defaults(run=run_build)

    grading = commands.add_parser("grade", help="compare the warehouse with the answer key")
    add_deliveries(grading)
    add_database(grading)
    grading.set_defaults(run=run_grade)

    reconciling = commands.add_parser(
        "reconcile", help="follow the lines and the amounts from the files to the marts"
    )
    add_database(reconciling)
    reconciling.set_defaults(run=run_reconcile)

    tracing = commands.add_parser("trace", help="show where a column comes from and where it goes")
    tracing.add_argument("column", help="such as marts.rep_results.sold")
    add_database(tracing)
    tracing.set_defaults(run=run_trace)

    describing = commands.add_parser(
        "dictionary", help="write a page for each layer, with every table and column"
    )
    describing.add_argument("--out", type=Path, default=Path("docs/dictionary"))
    add_database(describing)
    describing.set_defaults(run=run_dictionary)
    return root


def add_deliveries(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--deliveries", type=Path, default=Path("deliveries"), help="folder with the files"
    )


def add_database(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--database", type=Path, default=Path("shelfhouse.duckdb"), help="DuckDB file"
    )


def run_generate(options: argparse.Namespace) -> int:
    out: Path = options.deliveries
    made = generate(out, options.seed, Period(options.start, options.end))
    sheets = "1 target sheet" if made.target_files == 1 else f"{made.target_files:,} target sheets"
    print(
        f"{out}: {made.till_files:,} till files, {made.order_files:,} order files, "
        f"{made.register_files:,} register files and {sheets}"
    )
    print(f"{out / 'key'}: {made.sales:,} lines sold and {made.defects:,} defects planted")
    return DONE


def run_build(options: argparse.Namespace) -> int:
    def show(table: Built) -> None:
        print(f"{table.name:<24}{table.rows:>10,} rows {table.seconds:>6.2f} s", flush=True)

    load = build(options.database, options.deliveries, options.until, show)
    if load == NOTHING_NEW:
        print("nothing new")
    else:
        print(f"{load.files:,} files loaded, {load.units:,} units replaced")
        print(f"{load.checked.contracts} contracts and {load.checked.checks} checks passed")
    return DONE


def run_grade(options: argparse.Namespace) -> int:
    result = grade(options.database, options.deliveries)
    print("\n".join(describe_grade(result)))
    return DONE if result.is_perfect else FAILED


def run_reconcile(options: argparse.Namespace) -> int:
    result = reconcile(options.database)
    print("\n".join(describe_reconciliation(result)))
    for problem in result.problems:
        print(problem, file=sys.stderr)
    return FAILED if result.problems else DONE


def run_trace(options: argparse.Namespace) -> int:
    print("\n".join(trace(options.database, options.column)))
    return DONE


def run_dictionary(options: argparse.Namespace) -> int:
    for page in write_dictionary(options.database, options.out):
        print(page.as_posix())
    return DONE
