import csv
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import cached_property
from pathlib import Path
from typing import NamedTuple

ONE_DAY = timedelta(days=1)
CENT = Decimal("0.01")
NOTHING = Decimal(0)
UNRECOVERABLE = {"conflicting_copies", "unreadable_amounts"}


class Sale(NamedTuple):
    channel: str
    document: str
    day: date
    rep: str
    customer: str
    product: str
    total: Decimal


class Version(NamedTuple):
    code: str
    first: date
    end: date
    rep: str
    status: str


class Purchase(NamedTuple):
    channel: str
    day: date
    customer: str
    total: Decimal


def next_month(month: date) -> date:
    return (month.replace(day=28) + 4 * ONE_DAY).replace(day=1)


def eleven_months_before(month: date) -> date:
    return next_month(month.replace(year=month.year - 1))


@dataclass(frozen=True)
class Answers:
    key: Path
    first: date
    last: date

    def _rows(self, table: str) -> Iterator[dict[str, str]]:
        with (self.key / f"{table}.csv").open(encoding="utf-8", newline="") as file:
            yield from csv.DictReader(file)

    @cached_property
    def sales(self) -> list[Sale]:
        refused = {
            (row["document"], row["line"])
            for row in self._rows("defects")
            if row["defect"] in UNRECOVERABLE
        }
        return [
            Sale(
                row["channel"],
                row["document"],
                date.fromisoformat(row["sold_at"][:10]),
                row["rep_code"],
                row["customer_code"],
                row["product_code"],
                Decimal(row["total"]),
            )
            for row in self._rows("sales")
            if (row["document"], row["line"]) not in refused
        ]

    @cached_property
    def customers(self) -> list[Version]:
        return [
            Version(
                row["customer_code"],
                date.fromisoformat(row["valid_from"]),
                date.fromisoformat(row["valid_to"]),
                row["rep_code"],
                row["status"],
            )
            for row in self._rows("customers")
        ]

    @cached_property
    def customer_since(self) -> dict[str, date]:
        since: dict[str, date] = {}
        for version in self.customers:
            since[version.code] = min(since.get(version.code, date.max), version.first)
        return since

    @cached_property
    def purchases(self) -> list[Purchase]:
        totals: defaultdict[tuple[str, str, date, str], Decimal] = defaultdict(Decimal)
        for sale in self.sales:
            if sale.day >= self.customer_since.get(sale.customer, date.max):
                totals[sale.channel, sale.document, sale.day, sale.customer] += sale.total
        return [
            Purchase(channel, day, customer, total)
            for (channel, _, day, customer), total in totals.items()
        ]

    @cached_property
    def months(self) -> list[tuple[date, date]]:
        months = []
        month = self.first.replace(day=1)
        while month <= self.last:
            months.append((month, min(next_month(month) - ONE_DAY, self.last)))
            month = next_month(month)
        return months

    def portfolio(self, last_day: date) -> dict[str, str]:
        return {
            version.code: version.rep
            for version in self.customers
            if version.first <= last_day < version.end and version.status == "active"
        }

    def working_days(self, first: date, last: date) -> int:
        days = (first + offset * ONE_DAY for offset in range((last - first).days + 1))
        return sum(
            day.weekday() < 5 and (day.month, day.day) not in {(1, 1), (12, 25)} for day in days
        )

    def rep_results(self) -> Iterator[tuple[object, ...]]:
        targets = {
            (date.fromisoformat(row["month"]), row["rep_code"]): Decimal(row["target"])
            for row in self._rows("targets")
        }
        for month, last_day in self.months:
            sold: defaultdict[str, Decimal] = defaultdict(Decimal)
            for sale in self.sales:
                if sale.channel == "order" and month <= sale.day <= last_day:
                    sold[sale.rep] += sale.total
            share = Decimal(
                self.working_days(max(month, self.first), last_day)
            ) / self.working_days(month, next_month(month) - ONE_DAY)
            for rep in sold.keys() | {
                rep for target_month, rep in targets if target_month == month
            }:
                target = targets.get((month, rep))
                to_date = None if target is None else (target * share).quantize(CENT)
                yield month, rep, target, to_date, sold[rep]

    def rep_coverage(self) -> Iterator[tuple[object, ...]]:
        for month, last_day in self.months:
            channels: defaultdict[str, set[str]] = defaultdict(set)
            for purchase in self.purchases:
                if month <= purchase.day <= last_day and purchase.total > 0:
                    channels[purchase.customer].add(purchase.channel)
            customers = self.portfolio(last_day)
            for rep in set(customers.values()):
                bought = [channels[code] for code, its_rep in customers.items() if its_rep == rep]
                with_orders = sum("order" in found for found in bought)
                in_stores = sum(found == {"till"} for found in bought)
                yield (
                    month,
                    rep,
                    len(bought),
                    with_orders,
                    in_stores,
                    len(bought) - with_orders - in_stores,
                )

    def product_classes(self) -> Iterator[tuple[object, ...]]:
        versions = [
            (row["product_code"], date.fromisoformat(row["valid_from"]), row["valid_to"])
            for row in self._rows("products")
        ]
        for month, last_day in self.months:
            sold = {
                code: NOTHING
                for code, first, end in versions
                if first <= last_day < date.fromisoformat(end)
            }
            for sale in self.sales:
                if eleven_months_before(month) <= sale.day <= last_day:
                    sold[sale.product] = sold.get(sale.product, NOTHING) + sale.total
            whole = sum(max(amount, NOTHING) for amount in sold.values())
            before = NOTHING
            ranking = sorted(sold.items(), key=lambda item: (-item[1], item[0]))
            for position, (code, amount) in enumerate(ranking, start=1):
                share = before / whole
                is_sold = amount > 0
                product_class = (
                    "A"
                    if is_sold and share < Decimal("0.8")
                    else "B"
                    if is_sold and share < Decimal("0.95")
                    else "C"
                )
                yield month, position, code, amount, product_class
                before += max(amount, NOTHING)

    def customer_segments(self) -> Iterator[tuple[object, ...]]:
        for month, last_day in self.months:
            history: defaultdict[str, list[Purchase]] = defaultdict(list)
            for purchase in self.purchases:
                if eleven_months_before(month) <= purchase.day <= last_day:
                    history[purchase.customer].append(purchase)
            customers = self.portfolio(last_day)
            facts = {
                code: (
                    max(p.day for p in found if p.total > 0),
                    sum(p.total > 0 for p in found),
                    sum((p.total for p in found), NOTHING),
                )
                for code, found in history.items()
                if code in customers and any(p.total > 0 for p in found)
            }
            columns = [list(column) for column in zip(*facts.values(), strict=True)]
            for code, rep in customers.items():
                is_new = next_month(next_month(next_month(self.customer_since[code]))) > month
                if code not in facts:
                    segment = "new" if is_new else "quiet"
                    yield month, code, rep, None, 0, NOTHING, None, None, None, segment
                    continue
                last, count, bought = facts[code]
                recency, frequency, amount = (
                    1 + 5 * sum(other < own for other in column) // len(facts)
                    for own, column in zip(facts[code], columns, strict=True)
                )
                worth, has_stopped = frequency + amount, (last_day - last).days > 45
                segment = (
                    "new"
                    if is_new
                    else ("at risk" if worth >= 7 else "quiet")
                    if has_stopped
                    else ("best" if worth >= 8 else "steady")
                )
                yield month, code, rep, last, count, bought, recency, frequency, amount, segment

    def customer_cohorts(self) -> Iterator[tuple[object, ...]]:
        first_month: dict[str, date] = {}
        for purchase in sorted(self.purchases, key=lambda purchase: purchase.day):
            if purchase.total > 0 and self.customer_since[purchase.customer] >= self.first:
                first_month.setdefault(purchase.customer, purchase.day.replace(day=1))
        for cohort in set(first_month.values()):
            members = {code for code, month in first_month.items() if month == cohort}
            for month, last_day in self.months:
                if month < cohort:
                    continue
                found = [
                    purchase
                    for purchase in self.purchases
                    if purchase.customer in members and month <= purchase.day <= last_day
                ]
                yield (
                    cohort,
                    month,
                    len(members),
                    len({purchase.customer for purchase in found if purchase.total > 0}),
                    sum((purchase.total for purchase in found), NOTHING),
                )
