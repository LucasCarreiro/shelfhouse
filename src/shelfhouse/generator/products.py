from bisect import bisect
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import accumulate
from random import Random

from shelfhouse.generator.calendar import EARLIEST_DAY
from shelfhouse.generator.catalog import (
    CATEGORIES,
    FAMILIES,
    SEASONS,
    UNREGISTERED_FAMILIES,
    Family,
)
from shelfhouse.generator.randomness import stream

YEARLY_PRICE_INCREASE = 4
MONTH_OF_PRICE_INCREASE = 3
PRICE_THAT_HALVES_DEMAND = 10_000
UNREGISTERED_POPULARITY = 0.0015


@dataclass(frozen=True, slots=True)
class Product:
    code: str
    name: str
    category: str
    first_price: int
    popularity: float
    registered: bool

    def price_on(self, day: date) -> int:
        price = self.first_price
        for _ in range(price_increases(day)):
            price += price * YEARLY_PRICE_INCREASE // 100
        return price // 10 * 10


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


def price_increases(day: date) -> int:
    years = day.year - EARLIEST_DAY.year
    return max(years if day.month >= MONTH_OF_PRICE_INCREASE else years - 1, 0)


def last_price_increase(day: date) -> date:
    increases = price_increases(day)
    if increases == 0:
        return EARLIEST_DAY
    return date(EARLIEST_DAY.year + increases, MONTH_OF_PRICE_INCREASE, 1)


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
