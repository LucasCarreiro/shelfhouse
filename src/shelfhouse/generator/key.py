import csv
from collections.abc import Iterable
from datetime import date, datetime
from pathlib import Path
from types import TracebackType

from shelfhouse.generator.defects import Finding
from shelfhouse.generator.history import Version
from shelfhouse.generator.sales import Line
from shelfhouse.generator.text import plain_money

COLUMNS = {
    "sales": (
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
    ),
    "defects": ("defect", "file", "document", "line"),
    "customers": ("customer_code", "valid_from", "valid_to", "kind", "rep_code", "status"),
    "products": ("product_code", "valid_from", "valid_to", "category", "list_price"),
    "stopped": ("customer_code", "stopped_on"),
    "targets": ("rep_code", "month", "target", "sent_on"),
}


class AnswerKey:
    def __init__(self, directory: Path) -> None:
        directory.mkdir(parents=True)
        self.sales = 0
        self.defects = 0
        self._files = {
            table: (directory / f"{table}.csv").open("w", encoding="utf-8", newline="")
            for table in COLUMNS
        }
        self._writers = {
            table: csv.writer(file, lineterminator="\n") for table, file in self._files.items()
        }
        for table, columns in COLUMNS.items():
            self._writers[table].writerow(columns)

    def __enter__(self) -> "AnswerKey":
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        for file in self._files.values():
            file.close()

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
            self._writers["sales"].writerow(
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
            self._writers["defects"].writerow(
                (finding.defect, finding.file, finding.document, finding.line)
            )

    def add_customer(self, code: str, versions: Iterable[Version]) -> None:
        self._add_versions("customers", code, versions)

    def add_product(self, code: str, versions: Iterable[Version]) -> None:
        self._add_versions("products", code, versions)

    def add_stopped(self, customer_code: str, stopped_on: date) -> None:
        self._writers["stopped"].writerow((customer_code, stopped_on))

    def add_target(self, rep_code: str, month: date, target: int, sent_on: date) -> None:
        self._writers["targets"].writerow((rep_code, month, plain_money(target), sent_on))

    def _add_versions(self, table: str, code: str, versions: Iterable[Version]) -> None:
        for version in versions:
            valid_to = version.valid_to or date.max
            self._writers[table].writerow((code, version.valid_from, valid_to, *version.facts))
