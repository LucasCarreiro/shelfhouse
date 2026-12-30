import json
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from random import Random

from shelfhouse.generator.defects import Defect, Finding, Rates
from shelfhouse.generator.key import AnswerKey
from shelfhouse.generator.randomness import chance, stream
from shelfhouse.generator.sales import Line, Order, OrderEvent
from shelfhouse.generator.text import misspell_customer, money, utc


@dataclass(frozen=True, slots=True)
class Arrival:
    event: OrderEvent
    text: str
    defects: tuple[Defect, ...]
    is_copy: bool


class OrderDesk:
    def __init__(self, seed: int, rates: Rates, registered_customers: frozenset[str]) -> None:
        self._seed = seed
        self._rates = rates
        self._registered = registered_customers
        self._waiting: defaultdict[date, list[Arrival]] = defaultdict(list)
        self._known: dict[str, tuple[OrderEvent, str, tuple[Defect, ...]]] = {}
        self._orders: dict[str, Order] = {}

    def accept(self, orders: Sequence[Order]) -> None:
        for order in orders:
            self._orders[order.number] = order
            for event in order.events:
                self._schedule(order, event)

    def close_day(self, day: date) -> tuple[str, list[Finding]]:
        name = f"orders_{day}.jsonl"
        arrivals = sorted(self._waiting.pop(day, []), key=lambda a: a.event.happened_at)
        findings = []
        for arrival in arrivals:
            event = arrival.event
            if arrival.is_copy:
                findings.append(Finding(Defect.REPEATED_EVENT, name, event.event_id))
                continue
            if event.happened_at.date() < day:
                findings.append(Finding(Defect.LATE_EVENT, name, event.event_id))
            self._remember(arrival, name)
        return "".join(f"{arrival.text}\n" for arrival in arrivals), findings

    def write_key(self, key: AnswerKey) -> None:
        for number, (event, file, defects) in self._known.items():
            if event.status != "invoiced":
                continue
            order = self._orders[number]
            key.add_sale(
                channel="order",
                document=number,
                sold_at=event.happened_at,
                store_code=order.customer.rep.store.code,
                rep_code=order.customer.rep.code,
                customer_code=order.customer_code,
                lines=event.lines,
            )
            key.add_findings(
                Finding(defect, file, number, line.number)
                for line in event.lines
                for defect in (*defects, *self._gaps_in_the_registers(order, line))
            )

    def _schedule(self, order: Order, event: OrderEvent) -> None:
        rng = stream(self._seed, "arrival", event.event_id)
        text, defects = self._print(rng, order, event)
        arrives_on = event.happened_at.date()
        if chance(rng, self._rates.late_event):
            arrives_on += timedelta(days=1 + int(rng.random() * 6))
        self._waiting[arrives_on].append(Arrival(event, text, defects, is_copy=False))
        if chance(rng, self._rates.repeated_event):
            again_on = arrives_on + timedelta(days=int(rng.random() * 3))
            self._waiting[again_on].append(Arrival(event, text, defects, is_copy=True))

    def _remember(self, arrival: Arrival, file: str) -> None:
        number = arrival.event.event_id.partition("-")[0]
        latest = self._known.get(number)
        if latest is None or latest[0].happened_at < arrival.event.happened_at:
            self._known[number] = (arrival.event, file, arrival.defects)

    def _gaps_in_the_registers(self, order: Order, line: Line) -> list[Defect]:
        gaps = []
        if order.customer_code not in self._registered:
            gaps.append(Defect.UNKNOWN_CUSTOMER)
        if not line.product.registered:
            gaps.append(Defect.UNKNOWN_PRODUCT)
        return gaps

    def _print(
        self, rng: Random, order: Order, event: OrderEvent
    ) -> tuple[str, tuple[Defect, ...]]:
        defects = []
        customer = order.customer_code
        if chance(rng, self._rates.customer_code_format):
            customer = misspell_customer(rng, customer)
            defects.append(Defect.CUSTOMER_CODE_FORMAT)
        rep = order.customer.rep
        settings = stream(self._seed, "app", rep.code, f"{event.happened_at:%Y-%m}")
        writes_commas = chance(settings, self._rates.decimal_comma_app)
        if writes_commas:
            defects.append(Defect.DECIMAL_COMMA)
        content = {
            "event_id": event.event_id,
            "sent_at": utc(event.happened_at),
            "status": event.status,
            "order": {
                "number": order.number,
                "placed_at": utc(order.placed_at),
                "invoiced_at": utc(event.happened_at) if event.status == "invoiced" else None,
                "customer": customer,
                "rep": rep.code,
                "ships_from": rep.store.code,
                "lines": [
                    {
                        "line": line.number,
                        "product": line.product.code,
                        "quantity": line.quantity,
                        "unit_price": amount(line.unit_price, writes_commas),
                        "discount": amount(line.discount, writes_commas),
                    }
                    for line in event.lines
                ],
            },
        }
        return json.dumps(content, separators=(",", ":")), tuple(defects)


def amount(cents: int, as_text_with_comma: bool) -> float | str:
    return money(cents) if as_text_with_comma else cents / 100
