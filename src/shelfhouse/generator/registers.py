import csv
import io
from bisect import bisect_left
from collections.abc import Iterable, Iterator, Sequence
from datetime import date

from shelfhouse.generator.calendar import Period
from shelfhouse.generator.company import Company
from shelfhouse.generator.defects import Defect, Finding, Rates
from shelfhouse.generator.files import TextFile, cut
from shelfhouse.generator.history import State, Version, known_versions
from shelfhouse.generator.key import AnswerKey
from shelfhouse.generator.people import Customer
from shelfhouse.generator.products import Product, last_price_increase
from shelfhouse.generator.randomness import chance, stream
from shelfhouse.generator.text import plain_money, typed_by_hand

COLUMNS = {
    "stores": ("code", "town", "region", "open_on_sundays"),
    "products": ("code", "name", "category", "list_price", "changed_on"),
    "reps": ("code", "name", "store"),
    "customers": ("code", "name", "kind", "rep", "status", "since", "changed_on"),
}


class RegisterOffice:
    def __init__(self, company: Company, seed: int, rates: Rates, period: Period) -> None:
        self._company = company
        self._seed = seed
        self._last_day = period.last
        self._complete_nights = {
            register: [
                day
                for day in period.days()
                if day == period.first
                or not chance(stream(seed, "cut register", register, day), rates.cut_register)
            ]
            for register in COLUMNS
        }

    def close_day(self, day: date) -> tuple[list[TextFile], list[Finding]]:
        rows = {
            "stores": self._stores(),
            "products": self._products(day),
            "reps": self._reps(),
            "customers": self._customers(day),
        }
        files, findings = [], []
        for register, columns in COLUMNS.items():
            name = f"{register}_{day}.csv"
            content = print_register(columns, list(rows[register]))
            if day not in self._complete_nights[register]:
                content = cut(stream(self._seed, "cut", register, day), content, spared=2)
                findings.append(Finding(Defect.CUT_REGISTER, name))
            files.append(TextFile(name, content))
        return files, findings

    def known_customers(self) -> frozenset[str]:
        return frozenset(
            customer.code for customer in self._company.customers if self._nights_of(customer)
        )

    def write_key(self, key: AnswerKey) -> None:
        for customer in self._company.customers:
            nights = self._nights_of(customer)
            key.add_customer(customer.code, known_versions(customer_states(customer), nights))
            if nights and customer.registered_on > customer.since:
                file = f"customers_{nights[0]}.csv"
                key.add_findings([Finding(Defect.LATE_REGISTRATION, file, customer.code)])
            if customer.stopped_on and customer.stopped_on <= self._last_day:
                key.add_stopped(customer.code, customer.stopped_on)
        for product in self._company.products:
            if product.registered:
                key.add_product(product.code, self._versions_of(product))

    def _nights_of(self, customer: Customer) -> Sequence[date]:
        nights = self._complete_nights["customers"]
        return nights[bisect_left(nights, customer.registered_on) :]

    def _versions_of(self, product: Product) -> list[Version]:
        nights = self._complete_nights["products"]
        increases = sorted({last_price_increase(night) for night in nights})
        states = [
            State(day, (product.category, plain_money(product.price_on(day)))) for day in increases
        ]
        return known_versions(states, nights)

    def _stores(self) -> Iterator[tuple[object, ...]]:
        for store in self._company.stores:
            region = typed_by_hand(stream(self._seed, "register", store.code), store.region)
            yield store.code, store.town, region, store.open_on_sundays

    def _reps(self) -> Iterator[tuple[object, ...]]:
        for rep in self._company.reps:
            yield rep.code, rep.name, rep.store.code

    def _products(self, day: date) -> Iterator[tuple[object, ...]]:
        changed_on = last_price_increase(day)
        for product in self._company.products:
            if product.registered:
                rng = stream(self._seed, "register", product.code, changed_on)
                category = typed_by_hand(rng, product.category)
                price = plain_money(product.price_on(day))
                yield product.code, product.name, category, price, changed_on

    def _customers(self, day: date) -> Iterator[tuple[object, ...]]:
        for customer in self._company.customers:
            if customer.registered_on <= day:
                record = customer.record_on(day)
                yield (
                    customer.code,
                    record.name,
                    record.written_kind,
                    record.rep.code,
                    record.status,
                    customer.since,
                    max(record.changed_on, customer.registered_on),
                )


def customer_states(customer: Customer) -> list[State]:
    return [
        State(record.changed_on, (record.kind, record.rep.code, record.status))
        for record in customer.records
    ]


def print_register(columns: Iterable[str], rows: Sequence[Iterable[object]]) -> str:
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(columns)
    writer.writerows(rows)
    writer.writerow(("TOTAL", len(rows)))
    return text.getvalue()
