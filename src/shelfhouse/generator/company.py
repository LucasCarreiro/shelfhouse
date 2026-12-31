from dataclasses import dataclass
from datetime import date

from shelfhouse.generator.calendar import Period
from shelfhouse.generator.catalog import PLACES
from shelfhouse.generator.defects import Rates
from shelfhouse.generator.people import Customer, Rep, Store, make_customers, make_reps
from shelfhouse.generator.products import Assortment, Product, make_products


@dataclass(frozen=True, slots=True)
class Company:
    stores: tuple[Store, ...]
    products: tuple[Product, ...]
    reps: tuple[Rep, ...]
    customers: tuple[Customer, ...]
    assortment: Assortment

    def regulars_on(self, day: date) -> dict[str, list[Customer]]:
        regulars: dict[str, list[Customer]] = {store.code: [] for store in self.stores}
        for customer in self.customers:
            if customer.is_active(day):
                regulars[customer.record_on(day).rep.store.code].append(customer)
        return regulars


def found_company(seed: int, rates: Rates, period: Period) -> Company:
    stores = tuple(Store(*place) for place in PLACES)
    products = make_products(seed)
    reps = make_reps(seed, stores)
    return Company(
        stores=stores,
        products=products,
        reps=reps,
        customers=make_customers(seed, rates, period, products, reps),
        assortment=Assortment.of(products),
    )
