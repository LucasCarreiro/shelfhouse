from bisect import bisect
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import accumulate
from random import Random

from shelfhouse.generator.calendar import EARLIEST_DAY, Period
from shelfhouse.generator.catalog import (
    CATEGORIES,
    CUSTOMER_FIRST_WORDS,
    CUSTOMER_KINDS,
    CUSTOMER_LAST_WORDS,
    FAMILIES,
    PLACES,
    REP_FIRST_NAMES,
    REP_LAST_NAMES,
    SEASONS,
    UNREGISTERED_FAMILIES,
    Family,
)
from shelfhouse.generator.randomness import around, chance, pick, stream

FOUNDING_CUSTOMERS = 180
NEW_CUSTOMERS_PER_MONTH = 6
MONTHLY_CHANCE_OF_LEAVING = 0.015
YEARLY_PRICE_INCREASE = 4
MONTH_OF_PRICE_INCREASE = 3
PRICE_THAT_HALVES_DEMAND = 10_000
UNREGISTERED_POPULARITY = 0.0015


@dataclass(frozen=True, slots=True)
class Store:
    code: str
    town: str
    region: str
    receipts_per_day: float
    open_on_sundays: bool


@dataclass(frozen=True, slots=True)
class Product:
    code: str
    name: str
    category: str
    first_price: int
    popularity: float
    registered: bool

    def price_on(self, day: date) -> int:
        increases = day.year - EARLIEST_DAY.year
        if day.month < MONTH_OF_PRICE_INCREASE:
            increases -= 1
        price = self.first_price
        for _ in range(increases):
            price += price * YEARLY_PRICE_INCREASE // 100
        return price // 10 * 10


@dataclass(frozen=True, slots=True)
class Rep:
    code: str
    name: str
    store: Store


@dataclass(frozen=True, slots=True)
class Customer:
    code: str
    name: str
    kind: str
    rep: Rep
    since: date
    left_on: date | None
    orders_per_month: float
    discount_percent: int
    usual_products: tuple[Product, ...]

    def is_active(self, day: date) -> bool:
        return self.since <= day and (self.left_on is None or day < self.left_on)


@dataclass(frozen=True, slots=True)
class Assortment:
    products: tuple[Product, ...]
    cumulative_weights: tuple[tuple[float, ...], ...]

    @classmethod
    def of(cls, products: Sequence[Product]) -> "Assortment":
        return cls(
            products=tuple(products),
            cumulative_weights=tuple(
                tuple(accumulate(p.popularity * SEASONS[p.category][month] for p in products))
                for month in range(12)
            ),
        )

    def choose(self, rng: Random, day: date) -> Product:
        weights = self.cumulative_weights[day.month - 1]
        return self.products[bisect(weights, rng.random() * weights[-1], hi=len(weights) - 1)]


@dataclass(frozen=True, slots=True)
class Company:
    stores: tuple[Store, ...]
    products: tuple[Product, ...]
    reps: tuple[Rep, ...]
    customers: tuple[Customer, ...]
    assortment: Assortment


def found_company(seed: int, period: Period) -> Company:
    stores = tuple(Store(*place) for place in PLACES)
    products = make_products(seed)
    reps = make_reps(seed, stores)
    return Company(
        stores=stores,
        products=products,
        reps=reps,
        customers=make_customers(seed, period, products, reps),
        assortment=Assortment.of(products),
    )


def make_products(seed: int) -> tuple[Product, ...]:
    rng = stream(seed, "products")
    drafts = [
        (family, variant, position, registered)
        for families, registered in ((FAMILIES, True), (UNREGISTERED_FAMILIES, False))
        for family in families
        for position, variant in enumerate(family.variants)
    ]
    ranks = sorted(range(len(drafts)), key=lambda _: rng.random())
    products = []
    for number, ((family, variant, position, registered), rank) in enumerate(
        zip(drafts, ranks, strict=True), start=1
    ):
        price = variant_price(family, position)
        products.append(
            Product(
                code=f"{CATEGORIES.index(family.category) + 1:02d}{number:04d}",
                name=f"{family.item} {variant}",
                category=family.category,
                first_price=price,
                popularity=demand_for(rank, price) if registered else UNREGISTERED_POPULARITY,
                registered=registered,
            )
        )
    return tuple(products)


def demand_for(rank: int, price: int) -> float:
    return 1 / (rank + 4) / (1 + price / PRICE_THAT_HALVES_DEMAND)


def variant_price(family: Family, position: int) -> int:
    steps = max(len(family.variants) - 1, 1)
    return family.lowest_price + (family.highest_price - family.lowest_price) * position // steps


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
    seed: int, period: Period, products: Sequence[Product], reps: Sequence[Rep]
) -> tuple[Customer, ...]:
    customers: list[Customer] = []
    for month in period.months():
        newcomers = around(stream(seed, "new customers", month), NEW_CUSTOMERS_PER_MONTH)
        if month == period.first:
            newcomers += FOUNDING_CUSTOMERS
        for _ in range(newcomers):
            customers.append(make_customer(seed, len(customers) + 1, month, products, reps))
    return tuple(customers)


def make_customer(
    seed: int, number: int, since: date, products: Sequence[Product], reps: Sequence[Rep]
) -> Customer:
    rng = stream(seed, "customer", number)
    kind = pick(rng, CUSTOMER_KINDS)
    size = rng.random()
    return Customer(
        code=f"C{number:05d}",
        name=f"{pick(rng, CUSTOMER_FIRST_WORDS)} {pick(rng, CUSTOMER_LAST_WORDS)} {kind}",
        kind=kind,
        rep=pick(rng, reps),
        since=since,
        left_on=leaving_day(rng, since),
        orders_per_month=0.4 + 4 * size * size,
        discount_percent=pick(rng, (0, 5, 5, 8, 10, 12)),
        usual_products=tuple(pick(rng, products) for _ in range(8 + int(16 * rng.random()))),
    )


def leaving_day(rng: Random, since: date) -> date | None:
    for months in range(1, 240):
        if chance(rng, MONTHLY_CHANCE_OF_LEAVING):
            years, month = divmod(since.month - 1 + months, 12)
            return date(since.year + years, month + 1, 1)
    return None
