from collections import Counter
from collections.abc import Sequence, Set
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from random import Random

from shelfhouse.generator.company import Company
from shelfhouse.generator.defects import Defect, Finding, Rates
from shelfhouse.generator.files import TextFile, cut
from shelfhouse.generator.people import Store
from shelfhouse.generator.randomness import chance, stream
from shelfhouse.generator.sales import TILLS_PER_STORE, Line, Receipt, basket
from shelfhouse.generator.text import misspell_customer, money

COLUMNS = (
    "record",
    "till",
    "cashier",
    "receipt",
    "line",
    "sold_at",
    "product",
    "description",
    "customer",
    "quantity",
    "unit_price",
    "discount",
    "total",
)
HEADER = ";".join(COLUMNS)
TRAINING_CASHIER = "TRAIN"
CLOCK_AFTER_RESET = datetime(2000, 1, 1)


@dataclass(frozen=True, slots=True)
class StoreDay:
    store: Store
    day: date
    receipts: Sequence[Receipt]


@dataclass(slots=True)
class TillRow:
    receipt: Receipt
    line: Line
    sold_at: str
    product: str
    customer: str
    quantity: str
    unit_price: str
    discount: str
    total: str
    defects: list[Defect] = field(default_factory=list)

    @classmethod
    def of(cls, receipt: Receipt, line: Line) -> "TillRow":
        return cls(
            receipt=receipt,
            line=line,
            sold_at=f"{receipt.sold_at:%d/%m/%Y %H:%M}",
            product=line.product.code,
            customer=receipt.customer.code if receipt.customer else "",
            quantity=str(line.quantity),
            unit_price=money(line.unit_price),
            discount=money(line.discount),
            total=money(line.total),
        )

    def text(self) -> str:
        return ";".join(
            (
                "L",
                str(self.receipt.till),
                self.receipt.cashier,
                f"{self.receipt.number:04d}",
                str(self.line.number),
                self.sold_at,
                self.product,
                self.line.product.name,
                self.customer,
                self.quantity,
                self.unit_price,
                self.discount,
                self.total,
            )
        )

    def findings(self, known_customers: Set[str]) -> list[Defect]:
        for decisive in (
            Defect.TRAINING_RECEIPT,
            Defect.CONFLICTING_COPIES,
            Defect.UNREADABLE_AMOUNTS,
        ):
            if decisive in self.defects:
                return [decisive]
        findings = list(self.defects)
        if not self.line.product.registered:
            findings.append(Defect.UNKNOWN_PRODUCT)
        if self.receipt.customer and self.receipt.customer.code not in known_customers:
            findings.append(Defect.UNKNOWN_CUSTOMER)
        return findings


def export_tills(
    company: Company, seed: int, rates: Rates, known_customers: Set[str], shift: StoreDay
) -> tuple[list[TextFile], list[Finding]]:
    store, day = shift.store, shift.day
    rng = stream(seed, "till files", store.code, day)
    training = training_receipts(rng, company, rates, shift)
    rows = [
        TillRow.of(receipt, line)
        for receipt in (*shift.receipts, *training)
        for line in receipt.lines
    ]

    write_month_first(rows, tills_set_to_month_first(seed, rates, store, day))
    reset_clocks(rng, rates, rows)
    if chance(rng, rates.spreadsheet):
        drop_leading_zeros(rows)
    misspell_customers(rng, rates, rows)

    printed: list[str] = []
    for row in rows:
        printed.extend(print_row(rng, rates, row))

    sold = [line for receipt in shift.receipts for line in receipt.lines]
    trailer = f"T;;;;;;;;;{len(sold)};;;{money(sum(line.total for line in sold))}"
    content = "\n".join((HEADER, *printed, trailer)) + "\n"

    files, findings = send(rng, rates, f"{store.code}_{day}", content)
    current = files[-1].name
    findings.extend(
        Finding(defect, current, row.receipt.document, row.line.number)
        for row in rows
        for defect in row.findings(known_customers)
    )
    return files, findings


def training_receipts(
    rng: Random, company: Company, rates: Rates, shift: StoreDay
) -> list[Receipt]:
    issued = Counter(receipt.till for receipt in shift.receipts)
    training = []
    for _ in range(sum(chance(rng, rates.training_receipt) for _ in shift.receipts)):
        till = 1 + int(rng.random() * TILLS_PER_STORE)
        issued[till] += 1
        training.append(
            Receipt(
                store=shift.store,
                till=till,
                number=issued[till],
                cashier=TRAINING_CASHIER,
                sold_at=datetime.combine(shift.day, time(20, int(rng.random() * 60))),
                customer=None,
                lines=basket(rng, company, shift.day),
            )
        )
    return training


def tills_set_to_month_first(seed: int, rates: Rates, store: Store, day: date) -> set[int]:
    return {
        till
        for till in range(1, TILLS_PER_STORE + 1)
        if chance(
            stream(seed, "till settings", store.code, till, f"{day:%Y-%m}"),
            rates.month_first_till,
        )
    }


def write_month_first(rows: Sequence[TillRow], tills: set[int]) -> None:
    for row in rows:
        sold_at = row.receipt.sold_at
        if row.receipt.till in tills and sold_at.day != sold_at.month:
            row.sold_at = f"{sold_at:%m/%d/%Y %H:%M}"
            row.defects.append(Defect.MONTH_FIRST_DATE)


def reset_clocks(rng: Random, rates: Rates, rows: Sequence[TillRow]) -> None:
    for till in range(1, TILLS_PER_STORE + 1):
        if not chance(rng, rates.clock_reset):
            continue
        moments = [row.receipt.sold_at for row in rows if row.receipt.till == till]
        if not moments:
            continue
        failure = moments[int(rng.random() * len(moments))]
        for row in rows:
            if row.receipt.till == till and row.receipt.sold_at >= failure:
                shown = CLOCK_AFTER_RESET + (row.receipt.sold_at - failure) + timedelta(minutes=4)
                row.sold_at = f"{shown:%d/%m/%Y %H:%M}"
                row.defects = [d for d in row.defects if d is not Defect.MONTH_FIRST_DATE]
                row.defects.append(Defect.WRONG_CLOCK)


def drop_leading_zeros(rows: Sequence[TillRow]) -> None:
    for row in rows:
        row.product = row.product.lstrip("0")
        row.defects.append(Defect.LOST_ZEROS)


def misspell_customers(rng: Random, rates: Rates, rows: Sequence[TillRow]) -> None:
    for row in rows:
        if row.customer and chance(rng, rates.customer_code_format):
            row.customer = misspell_customer(rng, row.customer)
            row.defects.append(Defect.CUSTOMER_CODE_FORMAT)


def print_row(rng: Random, rates: Rates, row: TillRow) -> list[str]:
    if row.receipt.cashier == TRAINING_CASHIER:
        row.defects.append(Defect.TRAINING_RECEIPT)
        return [row.text()]

    fate = rng.random()
    if fate < rates.conflicting_copies:
        row.defects.append(Defect.CONFLICTING_COPIES)
        copies = [row.text(), other_version(row).text()]
        return copies if chance(rng, 0.5) else copies[::-1]
    fate -= rates.conflicting_copies
    if fate < rates.unreadable_amounts:
        row.defects.append(Defect.UNREADABLE_AMOUNTS)
        row.quantity = row.total = ""
        return [row.text()]
    fate -= rates.unreadable_amounts
    if fate < rates.price_without_decimals:
        row.defects.append(Defect.PRICE_WITHOUT_DECIMALS)
        row.unit_price = str(row.line.unit_price)
    elif fate - rates.price_without_decimals < rates.missing_quantity:
        row.defects.append(Defect.MISSING_QUANTITY)
        row.quantity = ""

    if chance(rng, rates.repeated_line):
        row.defects.append(Defect.REPEATED_LINE)
        return [row.text(), row.text()]
    return [row.text()]


def other_version(row: TillRow) -> TillRow:
    line = replace(row.line, quantity=row.line.quantity + 2)
    return replace(row, quantity=str(line.quantity), total=money(line.total))


def send(
    rng: Random, rates: Rates, name: str, content: str
) -> tuple[list[TextFile], list[Finding]]:
    first = TextFile(f"{name}.csv", content)
    second = TextFile(f"{name}_2.csv", content)
    fate = rng.random()
    if fate < rates.cut_file:
        incomplete = replace(first, content=cut(rng, content, spared=15))
        return [incomplete, second], [Finding(Defect.CUT_FILE, first.name)]
    if fate - rates.cut_file < rates.repeated_file:
        return [first, second], [Finding(Defect.REPEATED_FILE, first.name)]
    return [first], []
