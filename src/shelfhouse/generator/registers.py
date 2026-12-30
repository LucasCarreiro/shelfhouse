import csv
from collections.abc import Iterable
from pathlib import Path
from random import Random

from shelfhouse.generator.calendar import Period
from shelfhouse.generator.company import Company
from shelfhouse.generator.key import open_csv
from shelfhouse.generator.randomness import chance, pick, stream
from shelfhouse.generator.text import plain_money


def write_registers(company: Company, seed: int, period: Period, directory: Path) -> None:
    directory.mkdir(parents=True)
    rng = stream(seed, "registers")
    write_table(
        directory / "stores.csv",
        ("code", "town", "region", "open_on_sundays"),
        (
            (store.code, store.town, typed_by_hand(rng, store.region), store.open_on_sundays)
            for store in company.stores
        ),
    )
    write_table(
        directory / "products.csv",
        ("code", "name", "category", "list_price"),
        (
            (
                product.code,
                product.name,
                typed_by_hand(rng, product.category),
                plain_money(product.price_on(period.last)),
            )
            for product in company.products
            if product.registered
        ),
    )
    write_table(
        directory / "reps.csv",
        ("code", "name", "store"),
        ((rep.code, rep.name, rep.store.code) for rep in company.reps),
    )
    write_table(
        directory / "customers.csv",
        ("code", "name", "kind", "rep", "since"),
        (
            (
                customer.code,
                customer.name,
                typed_by_hand(rng, customer.kind),
                customer.rep.code,
                customer.since,
            )
            for customer in company.customers
        ),
    )


def write_table(path: Path, header: Iterable[str], rows: Iterable[Iterable[object]]) -> None:
    with open_csv(path) as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def typed_by_hand(rng: Random, text: str) -> str:
    if chance(rng, 0.85):
        return text
    return pick(rng, (text.upper(), text.lower(), f"{text} ", f" {text}"))
