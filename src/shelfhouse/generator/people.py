from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from random import Random

from shelfhouse.generator.calendar import Period, months_later
from shelfhouse.generator.catalog import (
    CUSTOMER_FIRST_WORDS,
    CUSTOMER_KINDS,
    CUSTOMER_LAST_WORDS,
    REP_FIRST_NAMES,
    REP_LAST_NAMES,
)
from shelfhouse.generator.defects import Rates
from shelfhouse.generator.products import Product
from shelfhouse.generator.randomness import around, chance, pick, stream
from shelfhouse.generator.text import typed_by_hand

FOUNDING_CUSTOMERS = 180
NEW_CUSTOMERS_PER_MONTH = 6
MONTHLY_CHANCE_OF_LEAVING = 0.015
MONTHLY_CHANCE_OF_ANOTHER_REP = 0.02
MONTHLY_CHANCE_OF_ANOTHER_KIND = 0.003
MONTHLY_CHANCE_OF_ANOTHER_NAME = 0.004
MONTHLY_CHANCE_OF_A_USELESS_EDIT = 0.03
LONGEST_SILENCE = 120
SHORTEST_STAY = 15


@dataclass(frozen=True, slots=True)
class Store:
    code: str
    town: str
    region: str
    receipts_per_day: float
    open_on_sundays: bool


@dataclass(frozen=True, slots=True)
class Rep:
    code: str
    name: str
    store: Store


@dataclass(frozen=True, slots=True)
class Start:
    since: date
    registered_on: date
    buys_from: date


@dataclass(frozen=True, slots=True)
class CustomerRecord:
    changed_on: date
    name: str
    kind: str
    written_kind: str
    rep: Rep
    status: str


@dataclass(frozen=True, slots=True)
class Customer:
    code: str
    since: date
    registered_on: date
    stopped_on: date | None
    orders_per_month: float
    discount_percent: int
    usual_products: tuple[Product, ...]
    records: tuple[CustomerRecord, ...]

    def buys_on(self, day: date) -> bool:
        return self.since <= day and (self.stopped_on is None or day < self.stopped_on)

    def record_on(self, day: date) -> CustomerRecord:
        for record in reversed(self.records):
            if record.changed_on <= day:
                return record
        raise ValueError(f"{self.code} was not a customer on {day}")


def make_reps(seed: int, stores: Sequence[Store]) -> tuple[Rep, ...]:
    rng = stream(seed, "reps")
    last_names = sorted(REP_LAST_NAMES, key=lambda _: rng.random())
    return tuple(
        Rep(code=f"R{number:02d}", name=f"{first} {last}", store=store)
        for number, (first, last, store) in enumerate(
            zip(REP_FIRST_NAMES, last_names, stores, strict=True), start=1
        )
    )


def make_customers(
    seed: int, rates: Rates, period: Period, products: Sequence[Product], reps: Sequence[Rep]
) -> tuple[Customer, ...]:
    return tuple(
        make_customer(seed, number, start, last_day=period.last, products=products, reps=reps)
        for number, start in enumerate(customer_starts(seed, rates, period), start=1)
    )


def customer_starts(seed: int, rates: Rates, period: Period) -> Iterator[Start]:
    for number in range(FOUNDING_CUSTOMERS):
        rng = stream(seed, "founding customer", number)
        since = period.first - timedelta(days=int(rng.random() * 6 * 365))
        yield Start(since, registered_on=since, buys_from=period.first)
    for month in period.months():
        rng = stream(seed, "new customers", month)
        for _ in range(around(rng, NEW_CUSTOMERS_PER_MONTH)):
            delay = 2 + int(rng.random() * 14) if chance(rng, rates.late_registration) else 0
            yield Start(month, registered_on=month + timedelta(days=delay), buys_from=month)


def make_customer(
    seed: int,
    number: int,
    start: Start,
    *,
    last_day: date,
    products: Sequence[Product],
    reps: Sequence[Rep],
) -> Customer:
    rng = stream(seed, "customer", number)
    code = f"C{number:05d}"
    kind = pick(rng, CUSTOMER_KINDS)
    first = CustomerRecord(
        changed_on=start.since,
        name=f"{pick(rng, CUSTOMER_FIRST_WORDS)} {pick(rng, CUSTOMER_LAST_WORDS)} {kind}",
        kind=kind,
        written_kind=typed_by_hand(rng, kind),
        rep=pick(rng, reps),
        status="active",
    )
    size = rng.random()
    left_on = leaving_day(rng, start.buys_from)
    return Customer(
        code=code,
        since=start.since,
        registered_on=start.registered_on,
        stopped_on=stopping_day(seed, number, start.buys_from, left_on),
        orders_per_month=0.4 + 4 * size * size,
        discount_percent=pick(rng, (0, 5, 5, 8, 10, 12)),
        usual_products=tuple(pick(rng, products) for _ in range(8 + int(16 * rng.random()))),
        records=(
            first,
            *later_records(
                seed, first, code=code, start=start, left_on=left_on, last_day=last_day, reps=reps
            ),
        ),
    )


def leaving_day(rng: Random, buys_from: date) -> date | None:
    for months in range(1, 240):
        if chance(rng, MONTHLY_CHANCE_OF_LEAVING):
            return months_later(buys_from, months)
    return None


def stopping_day(seed: int, number: int, buys_from: date, left_on: date | None) -> date | None:
    if left_on is None:
        return None
    silence = int(stream(seed, "silence", number).random() * LONGEST_SILENCE)
    earliest = buys_from + timedelta(days=SHORTEST_STAY)
    return min(left_on, max(left_on - timedelta(days=silence), earliest))


def later_records(
    seed: int,
    record: CustomerRecord,
    *,
    code: str,
    start: Start,
    left_on: date | None,
    last_day: date,
    reps: Sequence[Rep],
) -> Iterator[CustomerRecord]:
    for months in range(1, 240):
        month = months_later(start.buys_from, months)
        if month > last_day:
            return
        if month == left_on:
            yield replace(record, changed_on=month, status="inactive")
            return
        rng = stream(seed, "office", code, month)
        edited = edit(rng, record, month + timedelta(days=2 + int(rng.random() * 24)), reps)
        if edited and edited.changed_on <= last_day:
            record = edited
            yield record


def edit(
    rng: Random, record: CustomerRecord, day: date, reps: Sequence[Rep]
) -> CustomerRecord | None:
    fate = rng.random()
    if fate < MONTHLY_CHANCE_OF_ANOTHER_REP:
        others = [rep for rep in reps if rep is not record.rep]
        return replace(record, changed_on=day, rep=pick(rng, others))
    fate -= MONTHLY_CHANCE_OF_ANOTHER_REP
    if fate < MONTHLY_CHANCE_OF_ANOTHER_KIND:
        kind = pick(rng, [kind for kind in CUSTOMER_KINDS if kind != record.kind])
        return replace(record, changed_on=day, kind=kind, written_kind=typed_by_hand(rng, kind))
    fate -= MONTHLY_CHANCE_OF_ANOTHER_KIND
    if fate < MONTHLY_CHANCE_OF_ANOTHER_NAME:
        first_word, _, rest = record.name.partition(" ")
        words = [word for word in CUSTOMER_FIRST_WORDS if word != first_word]
        return replace(record, changed_on=day, name=f"{pick(rng, words)} {rest}")
    fate -= MONTHLY_CHANCE_OF_ANOTHER_NAME
    if fate < MONTHLY_CHANCE_OF_A_USELESS_EDIT:
        return replace(record, changed_on=day, written_kind=typed_by_hand(rng, record.kind))
    return None
