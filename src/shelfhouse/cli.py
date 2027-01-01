import argparse
import sys
from collections.abc import Sequence
from datetime import date
from decimal import Decimal
from pathlib import Path

import duckdb

from shelfhouse import __version__
from shelfhouse.deliveries import AmbiguousFileError, MissingFeedError
from shelfhouse.generator import Period, generate
from shelfhouse.grade import Grade, MissingKeyError, MissingWarehouseError, grade
from shelfhouse.models import BrokenModelError
from shelfhouse.warehouse import NOTHING_NEW, FailedCheckError, LostFilesError, build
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
        print(f"{load.checks} checks passed")
    return DONE


def run_grade(options: argparse.Namespace) -> int:
    result = grade(options.database, options.deliveries)
    print("\n".join(describe(result)))
    return DONE if result.is_perfect else FAILED


def describe(result: Grade) -> list[str]:
    amounts = result.amounts
    return [
        *aligned(
            ("", "expected", "loaded", "missing", "extra", "different"),
            [
                (f"{r.part} {kind}", r.expected, r.loaded, r.missing, r.extra, r.different)
                for kind, rows in (
                    ("lines", result.sales),
                    ("versions", result.versions),
                    ("targets", result.targets),
                )
                for r in rows
            ],
        ),
        "",
        *aligned(
            ("amount", "total", "difference", ""),
            [
                ("sold", amounts.sold, "", ""),
                (
                    "every delivered line",
                    amounts.delivered,
                    amounts.delivered_difference,
                    share(amounts.delivered_difference, amounts.sold),
                ),
                (
                    "warehouse",
                    amounts.loaded,
                    amounts.loaded_difference,
                    share(amounts.loaded_difference, amounts.sold),
                ),
            ],
        ),
        "",
        *aligned(
            ("defects", "planted", "recognized", "missed", "invented"),
            [(d.defect, d.planted, d.recognized, d.missed, d.invented) for d in result.defects],
        ),
    ]


def share(part: Decimal, whole: Decimal) -> str:
    return f"{part / whole:+.2%}"


def aligned(header: Sequence[str], rows: Sequence[Sequence[object]]) -> list[str]:
    table = [header, *([written(cell) for cell in row] for row in rows)]
    widths = [max(len(row[column]) for row in table) for column in range(len(header))]
    return [
        "  ".join(
            cell.ljust(width) if column == 0 else cell.rjust(width)
            for column, (cell, width) in enumerate(zip(row, widths, strict=True))
        ).rstrip()
        for row in table
    ]


def written(value: object) -> str:
    return f"{value:,}" if isinstance(value, int | Decimal) else str(value)
