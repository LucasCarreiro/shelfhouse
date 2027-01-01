from calendar import monthrange
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from functools import cache

from shelfhouse.generator.calendar import Period, is_working_day, months_later, shopping_factor
from shelfhouse.generator.company import Company
from shelfhouse.generator.defects import Defect, Finding, Rates
from shelfhouse.generator.files import TextFile
from shelfhouse.generator.key import AnswerKey
from shelfhouse.generator.people import Customer, Rep
from shelfhouse.generator.randomness import chance, pick, stream
from shelfhouse.generator.sales import BUSIEST_ORDER_DAY, EXPENSIVE, WORKING_DAYS_PER_MONTH
from shelfhouse.generator.text import money

MONTHS_PER_SHEET = 3
CHANCE_OF_A_REVISION = 0.6
CHANCE_OF_ANOTHER_TARGET = 0.4
DAYS_BEFORE_A_REVISION = 5
LINES_PER_ORDER = 5.5
PIECES_OF_A_CHEAP_PRODUCT = 9.4
PIECES_OF_AN_EXPENSIVE_PRODUCT = 2.2
ORDERS_THAT_ARE_INVOICED = 0.95
SMALLEST_STEP = 50_000


@dataclass(frozen=True, slots=True)
class Cell:
    rep_code: str
    month: date

    def __str__(self) -> str:
        return f"{self.rep_code} {self.month:%Y-%m}"

    def was_over(self, day: date) -> bool:
        return months_later(self.month, 1) <= day


@dataclass(frozen=True, slots=True)
class Sheet:
    sent_on: date
    months: tuple[date, ...]
    targets: Mapping[Cell, int]
    moved_too_late: tuple[Cell, ...]
    rep_in_thousands: str | None

    @property
    def name(self) -> str:
        return f"targets_{self.sent_on}.csv"

    def findings(self) -> list[Finding]:
        late = [Finding(Defect.LATE_TARGET, self.name, str(cell)) for cell in self.moved_too_late]
        in_thousands = [
            Finding(Defect.TARGET_IN_THOUSANDS, self.name, str(cell))
            for cell in self.targets
            if cell.rep_code == self.rep_in_thousands
        ]
        return late + in_thousands

    def text(self, reps: tuple[Rep, ...]) -> str:
        rows = [("rep", "name", *(f"{month:%Y-%m}" for month in self.months))]
        for rep in reps:
            unit = 1000 if rep.code == self.rep_in_thousands else 1
            amounts = (self.targets[Cell(rep.code, month)] // unit for month in self.months)
            rows.append((rep.code, rep.name, *map(money, amounts)))
        totals = (sum(self.targets[Cell(rep.code, month)] for rep in reps) for month in self.months)
        rows.append(("TOTAL", "", *map(money, totals)))
        return "".join(";".join(row) + "\n" for row in rows)


class TargetDesk:
    def __init__(self, company: Company, seed: int, rates: Rates, period: Period) -> None:
        self._company = company
        self._seed = seed
        self._rates = rates
        self._sheets = {sheet.sent_on: sheet for sheet in self._plan(period)}

    def close_day(self, day: date) -> tuple[list[TextFile], list[Finding]]:
        sheet = self._sheets.get(day)
        if sheet is None:
            return [], []
        return [TextFile(sheet.name, sheet.text(self._company.reps))], sheet.findings()

    def write_key(self, key: AnswerKey) -> None:
        valid = {
            cell: (target, sheet.sent_on)
            for sheet in self._sheets.values()
            for cell, target in sheet.targets.items()
            if not cell.was_over(sheet.sent_on)
        }
        for cell, (target, sent_on) in valid.items():
            key.add_target(cell.rep_code, cell.month, target, sent_on)

    def _plan(self, period: Period) -> Iterator[Sheet]:
        sent_on = period.first
        while sent_on <= period.last:
            following = months_later(sent_on, MONTHS_PER_SHEET)
            first = self._set_targets(sent_on)
            yield first
            rng = stream(self._seed, "target revision", sent_on)
            if chance(rng, CHANCE_OF_A_REVISION):
                room = (following - sent_on).days - DAYS_BEFORE_A_REVISION
                days = DAYS_BEFORE_A_REVISION + int(rng.random() * room)
                revised_on = sent_on + timedelta(days=days)
                if revised_on <= period.last:
                    yield self._revise(first, revised_on)
            sent_on = following

    def _set_targets(self, day: date) -> Sheet:
        months = tuple(months_later(day, offset) for offset in range(MONTHS_PER_SHEET))
        targets = {}
        for rep in self._company.reps:
            ambition = 0.85 + 0.35 * stream(self._seed, "ambition", rep.code, day).random()
            usual = sum(
                usual_month(customer, day)
                for customer in self._company.customers
                if customer.buys_on(day) and customer.record_on(day).rep is rep
            )
            for month in months:
                targets[Cell(rep.code, month)] = rounded(usual * ambition * busyness(month))
        return Sheet(day, months, targets, (), self._rep_in_thousands(day))

    def _revise(self, sheet: Sheet, day: date) -> Sheet:
        targets, moved_too_late = dict(sheet.targets), []
        for cell, target in sheet.targets.items():
            rng = stream(self._seed, "revised target", cell, day)
            if cell.was_over(day):
                if chance(rng, self._rates.late_target):
                    targets[cell] = rounded(target * (0.8 + 0.1 * rng.random()))
            elif chance(rng, CHANCE_OF_ANOTHER_TARGET):
                targets[cell] = rounded(target * (0.85 + 0.3 * rng.random()))
            if cell.was_over(day) and targets[cell] != target:
                moved_too_late.append(cell)
        return Sheet(day, sheet.months, targets, tuple(moved_too_late), self._rep_in_thousands(day))

    def _rep_in_thousands(self, day: date) -> str | None:
        rng = stream(self._seed, "target sheet", day)
        if chance(rng, self._rates.target_in_thousands):
            return pick(rng, self._company.reps).code
        return None


def rounded(amount: float) -> int:
    return max(int(amount / SMALLEST_STEP), 1) * SMALLEST_STEP


def usual_month(customer: Customer, day: date) -> float:
    prices = [product.price_on(day) for product in customer.usual_products]
    line = sum(
        price
        * (PIECES_OF_AN_EXPENSIVE_PRODUCT if price >= EXPENSIVE else PIECES_OF_A_CHEAP_PRODUCT)
        for price in prices
    ) / len(prices)
    order = LINES_PER_ORDER * line * (100 - customer.discount_percent) / 100
    return customer.orders_per_month * order * ORDERS_THAT_ARE_INVOICED


@cache
def busyness(month: date) -> float:
    last = monthrange(month.year, month.month)[1]
    days = [month.replace(day=day) for day in range(1, last + 1)]
    factors = [shopping_factor(day) for day in days if is_working_day(day)]
    return sum(min(factor, BUSIEST_ORDER_DAY) for factor in factors) / WORKING_DAYS_PER_MONTH
