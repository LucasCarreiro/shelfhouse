from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from random import Random

from shelfhouse.generator.calendar import (
    SUNDAY,
    add_working_days,
    black_friday,
    is_holiday,
    is_working_day,
    shopping_factor,
)
from shelfhouse.generator.company import Company
from shelfhouse.generator.people import Customer, Rep, Store
from shelfhouse.generator.products import Product
from shelfhouse.generator.randomness import around, chance, pick, stream

WORKING_DAYS_PER_MONTH = 21
TILLS_PER_STORE = 3
EXPENSIVE = 20_000
BUSIEST_ORDER_DAY = 2.0


@dataclass(frozen=True, slots=True)
class Line:
    number: int
    product: Product
    quantity: int
    unit_price: int
    discount: int

    @property
    def total(self) -> int:
        return self.quantity * self.unit_price - self.discount


@dataclass(frozen=True, slots=True)
class Receipt:
    store: Store
    till: int
    number: int
    cashier: str
    sold_at: datetime
    customer: Customer | None
    lines: tuple[Line, ...]

    @property
    def document(self) -> str:
        return f"{self.store.code}-{self.sold_at:%Y-%m-%d}-{self.till}-{self.number:04d}"


@dataclass(frozen=True, slots=True)
class OrderEvent:
    event_id: str
    status: str
    happened_at: datetime
    lines: tuple[Line, ...]


@dataclass(frozen=True, slots=True)
class Order:
    number: str
    customer_code: str
    rep: Rep
    placed_at: datetime
    events: tuple[OrderEvent, ...]


def percent_of(amount: int, percent: int) -> int:
    return (amount * percent + 50) // 100


def is_open(store: Store, day: date) -> bool:
    return not is_holiday(day) and (store.open_on_sundays or day.weekday() != SUNDAY)


def ring_up(
    company: Company, seed: int, store: Store, day: date, regulars: Sequence[Customer]
) -> list[Receipt]:
    rng = stream(seed, "tills", store.code, day)
    visits = around(rng, store.receipts_per_day * shopping_factor(day))
    minutes = sorted(int(rng.random() * 11 * 60) for _ in range(visits))
    opening = datetime.combine(day, time(9))
    issued: Counter[int] = Counter()
    receipts = []
    for minute in minutes:
        till = 1 + int(rng.random() * TILLS_PER_STORE)
        issued[till] += 1
        receipts.append(
            Receipt(
                store=store,
                till=till,
                number=issued[till],
                cashier=f"{store.code[1:]}{till}{1 + minute // 330}",
                sold_at=opening + timedelta(minutes=minute),
                customer=pick(rng, regulars) if regulars and chance(rng, 0.06) else None,
                lines=basket(rng, company, day),
            )
        )
    return receipts


def basket(rng: Random, company: Company, day: date) -> tuple[Line, ...]:
    if chance(rng, 0.012):
        product = company.assortment.choose(rng, day)
        return (Line(1, product, -1, product.price_on(day), 0),)
    return tuple(
        shelf_line(rng, number, company.assortment.choose(rng, day), day)
        for number in range(1, 1 + pick(rng, (1, 1, 1, 2, 2, 3, 4, 5)))
    )


def shelf_line(rng: Random, number: int, product: Product, day: date) -> Line:
    price = product.price_on(day)
    quantity = pick(rng, (1, 1, 1, 1, 1, 2) if price >= EXPENSIVE else (1, 1, 1, 1, 2, 2, 3, 4, 6))
    if day == black_friday(day.year):
        percent = pick(rng, (0, 10, 20, 30))
    else:
        percent = pick(rng, (5, 10, 15)) if chance(rng, 0.12) else 0
    return Line(number, product, quantity, price, percent_of(quantity * price, percent))


def take_orders(company: Company, seed: int, day: date) -> list[Order]:
    if not is_working_day(day):
        return []
    factor = min(shopping_factor(day), BUSIEST_ORDER_DAY) / WORKING_DAYS_PER_MONTH
    orders: list[Order] = []
    for customer in company.customers:
        if not customer.buys_on(day):
            continue
        rng = stream(seed, "orders", customer.code, day)
        if chance(rng, customer.orders_per_month * factor):
            orders.append(take_order(rng, customer, day, len(orders) + 1))
    return orders


def take_order(rng: Random, customer: Customer, day: date, number_of_the_day: int) -> Order:
    number = f"{day:%y%m%d}{number_of_the_day:03d}"
    placed_at = working_moment(rng, day)
    is_prospect = chance(rng, 0.006)
    lines = tuple(
        order_line(rng, position, pick(rng, customer.usual_products), customer, day)
        for position in range(1, 4 + int(rng.random() * 6))
    )
    return Order(
        number=number,
        customer_code=f"C9{number_of_the_day:02d}{day.day:02d}" if is_prospect else customer.code,
        rep=customer.record_on(day).rep,
        placed_at=placed_at,
        events=tuple(follow_order(rng, number, placed_at, lines)),
    )


def order_line(rng: Random, number: int, product: Product, customer: Customer, day: date) -> Line:
    price = product.price_on(day)
    quantity = pick(rng, (1, 1, 2, 2, 3, 4) if price >= EXPENSIVE else (2, 4, 6, 6, 12, 12, 24))
    return Line(
        number, product, quantity, price, percent_of(quantity * price, customer.discount_percent)
    )


def working_moment(rng: Random, day: date) -> datetime:
    in_the_evening = chance(rng, 0.06)
    hour, span = (21, 3 * 3600) if in_the_evening else (8, 10 * 3600)
    return datetime.combine(day, time(hour)) + timedelta(seconds=int(rng.random() * span))


def follow_order(
    rng: Random, number: str, placed_at: datetime, lines: tuple[Line, ...]
) -> list[OrderEvent]:
    events = [OrderEvent(f"{number}-1", "placed", placed_at, lines)]

    def record(status: str, happened_at: datetime, new_lines: Sequence[Line]) -> None:
        event_id = f"{number}-{len(events) + 1}"
        events.append(OrderEvent(event_id, status, happened_at, tuple(new_lines)))

    if chance(rng, 0.07):
        changed = change_quantity(rng, lines)
        minutes = 5 + int(rng.random() * 90)
        record("placed", placed_at + timedelta(minutes=minutes), changed)
        lines = changed

    next_day = add_working_days(placed_at.date(), 1)
    if chance(rng, 0.04):
        record("cancelled", working_moment(rng, next_day), lines)
        return events

    invoiced_on = add_working_days(next_day, int(rng.random() * 4))
    record("invoiced", working_moment(rng, invoiced_on), lines)
    if chance(rng, 0.01):
        refused_on = add_working_days(invoiced_on, 1 + int(rng.random() * 5))
        record("cancelled", working_moment(rng, refused_on), lines)
    return events


def change_quantity(rng: Random, lines: Sequence[Line]) -> tuple[Line, ...]:
    chosen = int(rng.random() * len(lines))
    return tuple(
        Line(
            line.number,
            line.product,
            2 * line.quantity,
            line.unit_price,
            2 * line.discount,
        )
        if position == chosen
        else line
        for position, line in enumerate(lines)
    )
