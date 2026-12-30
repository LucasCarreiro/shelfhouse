import json
from pathlib import Path
from typing import Any

import duckdb

from shelfhouse.warehouse import build

HEADER = (
    "record;till;cashier;receipt;line;sold_at;product;description;customer;"
    "quantity;unit_price;discount;total"
)
REGISTERS = {
    "stores": "code,town,region,open_on_sundays\nS01,Porto Lume,Coast,True\n",
    "products": "code,name,category,list_price\n"
    "010001,Enamel saucepan,COOKWARE ,79.90\n020002,Stoneware bowl, tableware,1249.90\n",
    "reps": "code,name,store\nR01,Bento Paiva,S01\n",
    "customers": "code,name,kind,rep,since\nC00042,Amber Hill Hotel,hotel,R01,2024-01-01\n",
}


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
        for name, content in REGISTERS.items():
            self.write(f"erp/{name}.csv", content)
        self.till_file("S01_2025-01-02.csv", total="0,00")
        self.order_file("2025-01-02")

    def write(self, name: str, content: str) -> None:
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")

    def till_file(self, name: str, *lines: str, total: str, announced: int | None = None) -> None:
        count = len(lines) if announced is None else announced
        trailer = f"T;;;;;;;;;{count};;;{total}"
        self.write(f"tills/2025/{name}", "\n".join((HEADER, *lines, trailer)) + "\n")

    def order_file(self, day: str, *events: dict[str, Any]) -> None:
        content = "".join(json.dumps(event) + "\n" for event in events)
        self.write(f"orders/orders_{day}.jsonl", content)

    def build(self) -> None:
        build(self.database, self.folder)

    def rows(self, query: str) -> list[tuple[Any, ...]]:
        with duckdb.connect(self.database, read_only=True) as connection:
            return connection.execute(query).fetchall()

    def built_rows(self, query: str) -> list[tuple[Any, ...]]:
        self.build()
        return self.rows(query)
