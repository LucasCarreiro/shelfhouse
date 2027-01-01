import hashlib
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

FEEDS = {
    "stores": "erp/*/stores_*.csv",
    "products": "erp/*/products_*.csv",
    "reps": "erp/*/reps_*.csv",
    "customers": "erp/*/customers_*.csv",
    "till_rows": "tills/*/*.csv",
    "order_events": "orders/*.jsonl",
    "targets": "targets/targets_*.csv",
}
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


class MissingFeedError(Exception):
    pass


class AmbiguousFileError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class DeliveredFile:
    feed: str
    path: Path
    digest: str

    @property
    def name(self) -> str:
        return self.path.name


def find_files(deliveries: Path, until: date | None = None) -> dict[str, DeliveredFile]:
    if not deliveries.is_dir():
        raise MissingFeedError(f"there is no folder {deliveries}")
    found: dict[str, DeliveredFile] = {}
    for feed, pattern in FEEDS.items():
        for path in sorted(deliveries.glob(pattern)):
            if until and is_after(path, until):
                continue
            if path.name in found:
                first = found[path.name].path
                raise AmbiguousFileError(
                    f"{first.as_posix()} and {path.as_posix()} have the same name, "
                    "and a file is known by its name"
                )
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            found[path.name] = DeliveredFile(feed, path, digest)
    return found


def is_after(path: Path, until: date) -> bool:
    day = DAY.search(path.name)
    return day is not None and day[0] > until.isoformat()
