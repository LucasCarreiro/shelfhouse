from dataclasses import dataclass
from pathlib import Path

from shelfhouse.generator.calendar import Period
from shelfhouse.generator.company import found_company
from shelfhouse.generator.defects import NO_DEFECTS, Defect, Finding, Rates
from shelfhouse.generator.key import AnswerKey
from shelfhouse.generator.order_files import OrderDesk
from shelfhouse.generator.registers import write_registers
from shelfhouse.generator.sales import is_open, ring_up, take_orders
from shelfhouse.generator.till_files import StoreDay, TextFile, export_tills

__all__ = ["NO_DEFECTS", "Defect", "Finding", "Generated", "Period", "Rates", "generate"]


@dataclass(frozen=True, slots=True)
class Generated:
    till_files: int
    order_files: int
    sales: int
    defects: int


def generate(out: Path, seed: int, period: Period, rates: Rates | None = None) -> Generated:
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"{out} is not empty")
    rates = rates or Rates()
    company = found_company(seed, period)
    write_registers(company, seed, period, out / "erp")

    till_files = order_files = 0
    desk = OrderDesk(seed, rates, frozenset(customer.code for customer in company.customers))
    with AnswerKey(out / "key") as key:
        for day in period.days():
            for store in company.stores:
                if not is_open(store, day):
                    continue
                receipts = ring_up(company, seed, store, day)
                files, findings = export_tills(company, seed, rates, StoreDay(store, day, receipts))
                for file in files:
                    write_file(out / "tills" / f"{day:%Y-%m}", file)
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
            write_file(out / "orders", TextFile(f"orders_{day}.jsonl", content))
            order_files += 1
            key.add_findings(findings)
        desk.write_key(key)
        return Generated(till_files, order_files, key.sales, key.defects)


def write_file(directory: Path, file: TextFile) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / file.name).write_text(file.content, encoding="utf-8", newline="\n")
