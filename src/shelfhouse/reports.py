from collections.abc import Iterator, Sequence
from decimal import Decimal
from itertools import groupby

from shelfhouse.grade import Grade
from shelfhouse.reconciliation import Reconciliation


def describe_grade(result: Grade) -> list[str]:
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


def describe_reconciliation(result: Reconciliation) -> Iterator[str]:
    for flow, steps in groupby(result.steps, key=lambda step: step.flow):
        yield from aligned(
            (flow, "files", "lines", "amount"),
            [(step.name, step.files, step.lines, step.amount) for step in steps],
        )
        yield ""
    yield from aligned(
        ("totals", "parts", "expected", "found", "difference", "explained by"),
        [
            (t.name, t.parts, t.expected, t.found, t.difference, t.explanation)
            for t in result.totals
        ],
    )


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
