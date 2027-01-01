from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from shelfhouse.generator.calendar import Period
from shelfhouse.generator.company import found_company
from shelfhouse.generator.defects import NO_DEFECTS, Defect, Finding, Rates
from shelfhouse.generator.files import TextFile
from shelfhouse.generator.key import AnswerKey
from shelfhouse.generator.order_files import OrderDesk
from shelfhouse.generator.registers import RegisterOffice
from shelfhouse.generator.sales import is_open, ring_up, take_orders
from shelfhouse.generator.targets import TargetDesk
from shelfhouse.generator.till_files import StoreDay, export_tills

__all__ = ["NO_DEFECTS", "Defect", "Finding", "Generated", "Period", "Rates", "generate"]


@dataclass(frozen=True, slots=True)
class Generated:
    till_files: int
    order_files: int
    register_files: int
    target_files: int
    sales: int
    defects: int


def generate(out: Path, seed: int, period: Period, rates: Rates | None = None) -> Generated:
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty")
    rates = rates or Rates()
    company = found_company(seed, rates, period)
    office = RegisterOffice(company, seed, rates, period)
    known_customers = office.known_customers()
    desk = OrderDesk(seed, rates, known_customers)
    target_desk = TargetDesk(company, seed, rates, period)

    till_files = order_files = register_files = target_files = 0
    with AnswerKey(out / "key") as key:
        for day in period.days():
            regulars = company.regulars_on(day)
            for store in company.stores:
                if not is_open(store, day):
                    continue
                receipts = ring_up(company, seed, store, day, regulars[store.code])
                shift = StoreDay(store, day, receipts)
                files, findings = export_tills(company, seed, rates, known_customers, shift)
                write_files(out / "tills" / f"{day:%Y-%m}", files)
                till_files += len(files)
                key.add_findings(findings)
                for receipt in receipts:
                    key.add_sale(
                        channel="till",
                        document=receipt.document,
                        sold_at=receipt.sold_at,
                        store_code=store.code,
                        rep_code="",
                        customer_code=receipt.customer.code if receipt.customer else "",
                        lines=receipt.lines,
                    )
            desk.accept(take_orders(company, seed, day))
            content, findings = desk.close_day(day)
            write_files(out / "orders", [TextFile(f"orders_{day}.jsonl", content)])
            order_files += 1
            key.add_findings(findings)

            files, findings = office.close_day(day)
            write_files(out / "erp" / f"{day:%Y-%m}", files)
            register_files += len(files)
            key.add_findings(findings)

            files, findings = target_desk.close_day(day)
            write_files(out / "targets", files)
            target_files += len(files)
            key.add_findings(findings)
        desk.write_key(key)
        office.write_key(key)
        target_desk.write_key(key)
        return Generated(
            till_files, order_files, register_files, target_files, key.sales, key.defects
        )


def write_files(directory: Path, files: Iterable[TextFile]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for file in files:
        (directory / file.name).write_text(file.content, encoding="utf-8", newline="\n")
