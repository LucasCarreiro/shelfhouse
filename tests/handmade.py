import json
from datetime import date
from pathlib import Path
from typing import Any

import duckdb

from shelfhouse.checks import Checked
from shelfhouse.models import SQL, load_models, read_queries
from shelfhouse.warehouse import Load, build

EVERY_CHECK = Checked(contracts=len(load_models()), checks=len(list(read_queries(SQL / "checks"))))

HEADER = (
    "record;till;cashier;receipt;line;sold_at;product;description;customer;"
    "quantity;unit_price;discount;total"
)
REGISTERS = {
    "stores": ("code,town,region,open_on_sundays", "S01,Porto Lume,Coast,True"),
    "products": (
        "code,name,category,list_price,changed_on",
        "010001,Enamel saucepan,COOKWARE ,79.90,2024-03-01",
        "020002,Stoneware bowl, tableware,1249.90,2024-03-01",
    ),
    "reps": ("code,name,store", "R01,Bento Paiva,S01", "R02,Aline Guedes,S01"),
    "customers": (
        "code,name,kind,rep,status,since,changed_on",
        "C00042,Amber Hill Hotel,hotel,R01,active,2024-01-01,2024-01-01",
    ),
}
FIRST_NIGHT = "2025-01-02"
FIRST_QUARTER = ("2025-01", "2025-02", "2025-03")


def till_line(**changes: str) -> str:
    fields = {
        "record": "L",
        "till": "1",
        "cashier": "0111",
        "receipt": "0001",
        "line": "1",
        "sold_at": "04/03/2025 10:22",
        "product": "010001",
        "description": "Enamel saucepan",
        "customer": "",
        "quantity": "2",
        "unit_price": "79,90",
        "discount": "0,00",
        "total": "159,80",
    }
    assert changes.keys() <= fields.keys()
    return ";".join((fields | changes).values())


def customer(**changes: str) -> str:
    fields = {
        "code": "C00042",
        "name": "Amber Hill Hotel",
        "kind": "Hotel",
        "rep": "R01",
        "status": "active",
        "since": "2024-01-01",
        "changed_on": "2024-01-01",
    }
    assert changes.keys() <= fields.keys()
    return ",".join((fields | changes).values())


def order_event(
    event_id: str,
    sent_at: str,
    status: str = "invoiced",
    quantity: int | None = 6,
    unit_price: object = 79.9,
    **changes: object,
) -> dict[str, Any]:
    order = {
        "number": event_id.partition("-")[0],
        "placed_at": "2025-03-03T12:00:00Z",
        "invoiced_at": sent_at if status == "invoiced" else None,
        "customer": "C00042",
        "rep": "R01",
        "ships_from": "S01",
        "lines": [
            {
                "line": 1,
                "product": "010001",
                "quantity": quantity,
                "unit_price": unit_price,
                "discount": 0.0,
            }
        ],
    }
    return {
        "event_id": event_id,
        "sent_at": sent_at,
        "status": status,
        "order": order | changes,
    }


class HandmadeDeliveries:
    def __init__(self, folder: Path) -> None:
        self.folder = folder / "deliveries"
        self.database = folder / "warehouse.duckdb"
        for name, (_, *rows) in REGISTERS.items():
            self.register(name, FIRST_NIGHT, *rows)
        self.till_file(f"S01_{FIRST_NIGHT}.csv", total="0,00")
        self.order_file(FIRST_NIGHT)
        self.target_sheet(FIRST_NIGHT, "R01;;1.000,00;1.000,00;1.000,00", totals=("1.000,00",) * 3)

    def write(self, name: str, content: str) -> None:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")

    def register(self, name: str, night: str, *rows: str, announced: int | None = None) -> None:
        count = len(rows) if announced is None else announced
        content = "\n".join((REGISTERS[name][0], *rows, f"TOTAL,{count}")) + "\n"
        self.write(f"erp/2025/{name}_{night}.csv", content)

    def till_file(self, name: str, *lines: str, total: str, announced: int | None = None) -> None:
        count = len(lines) if announced is None else announced
        trailer = f"T;;;;;;;;;{count};;;{total}"
        self.write(f"tills/2025/{name}", "\n".join((HEADER, *lines, trailer)) + "\n")

    def order_file(self, day: str, *events: dict[str, Any]) -> None:
        content = "".join(json.dumps(event) + "\n" for event in events)
        self.write(f"orders/orders_{day}.jsonl", content)

    def target_sheet(
        self,
        day: str,
        *rows: str,
        totals: tuple[str, ...],
        months: tuple[str, ...] = FIRST_QUARTER,
    ) -> None:
        lines = (";".join(("rep", "name", *months)), *rows, ";".join(("TOTAL", "", *totals)))
        self.write(f"targets/targets_{day}.csv", "\n".join(lines) + "\n")

    def build(self, until: date | None = None) -> Load:
        return build(self.database, self.folder, until)

    def rows(self, query: str) -> list[tuple[Any, ...]]:
        with duckdb.connect(self.database, read_only=True) as connection:
            return connection.execute(query).fetchall()

    def built_rows(self, query: str) -> list[tuple[Any, ...]]:
        self.build()
        return self.rows(query)
