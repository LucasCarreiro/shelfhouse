import csv
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from types import TracebackType
from typing import TextIO

from shelfhouse.generator.defects import Finding
from shelfhouse.generator.sales import Line
from shelfhouse.generator.text import plain_money

SALE_COLUMNS = (
    "channel",
    "document",
    "line",
    "sold_at",
    "store_code",
    "rep_code",
    "customer_code",
    "product_code",
    "quantity",
    "unit_price",
    "discount",
    "total",
)
DEFECT_COLUMNS = ("defect", "file", "document", "line")


class AnswerKey:
    def __init__(self, directory: Path) -> None:
        directory.mkdir(parents=True)
        self.sales = 0
        self.defects = 0
        self._sales_file = open_csv(directory / "sales.csv")
        self._defects_file = open_csv(directory / "defects.csv")
        self._sales = csv.writer(self._sales_file, lineterminator="\n")
        self._defects = csv.writer(self._defects_file, lineterminator="\n")
        self._sales.writerow(SALE_COLUMNS)
        self._defects.writerow(DEFECT_COLUMNS)

    def __enter__(self) -> "AnswerKey":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._sales_file.close()
        self._defects_file.close()

    def add_sale(
        self,
        *,
        channel: str,
        document: str,
        sold_at: datetime,
        store_code: str,
        rep_code: str,
        customer_code: str,
        lines: Iterable[Line],
    ) -> None:
        for line in lines:
            self.sales += 1
            self._sales.writerow(
                (
                    channel,
                    document,
                    line.number,
                    f"{sold_at:%Y-%m-%d %H:%M:%S}",
                    store_code,
                    rep_code,
                    customer_code,
                    line.product.code,
                    line.quantity,
                    plain_money(line.unit_price),
                    plain_money(line.discount),
                    plain_money(line.total),
                )
            )

    def add_findings(self, findings: Iterable[Finding]) -> None:
        for finding in findings:
            self.defects += 1
            self._defects.writerow((finding.defect, finding.file, finding.document, finding.line))


def open_csv(path: Path) -> TextIO:
    return path.open("w", encoding="utf-8", newline="")
