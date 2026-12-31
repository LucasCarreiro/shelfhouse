from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta

EARLIEST_DAY = date(2020, 1, 1)
GROWTH_PER_YEAR = 0.05

WEEKDAY_FACTORS = (0.85, 0.85, 0.9, 1.0, 1.25, 1.6, 0.75)
MONTH_FACTORS = (0.8, 0.8, 0.9, 0.95, 1.15, 0.95, 0.95, 0.95, 0.9, 1.0, 1.15, 1.45)

SATURDAY = 5
SUNDAY = 6


@dataclass(frozen=True, slots=True)
class Period:
    first: date
    last: date

    def __post_init__(self) -> None:
        if self.first < EARLIEST_DAY:
            raise ValueError(f"the first day has to be {EARLIEST_DAY} or later")
        if self.last < self.first:
            raise ValueError("the last day comes before the first day")

    def days(self) -> Iterator[date]:
        for offset in range((self.last - self.first).days + 1):
            yield self.first + timedelta(days=offset)

    def months(self) -> Iterator[date]:
        for day in self.days():
            if day.day == 1 or day == self.first:
                yield day


def months_later(day: date, months: int) -> date:
    years, month = divmod(day.month - 1 + months, 12)
    return date(day.year + years, month + 1, 1)


def black_friday(year: int) -> date:
    november = date(year, 11, 1)
    first_thursday = november + timedelta(days=(3 - november.weekday()) % 7)
    return first_thursday + timedelta(days=22)


def is_holiday(day: date) -> bool:
    return (day.month, day.day) in {(1, 1), (12, 25)}


def is_working_day(day: date) -> bool:
    return day.weekday() < SATURDAY and not is_holiday(day)


def add_working_days(day: date, count: int) -> date:
    while count > 0:
        day += timedelta(days=1)
        if is_working_day(day):
            count -= 1
    return day


def growth(day: date) -> float:
    return 1 + GROWTH_PER_YEAR * (day - EARLIEST_DAY).days / 365


def event_factor(day: date) -> float:
    after_black_friday = (day - black_friday(day.year)).days
    if after_black_friday == 0:
        return 3.0
    if after_black_friday in (1, 2):
        return 1.8
    if day.month == 12 and 15 <= day.day <= 24:
        return 1.5
    return 1.0


def shopping_factor(day: date) -> float:
    after_payday = 1.15 if 5 <= day.day <= 10 else 1.0
    return (
        WEEKDAY_FACTORS[day.weekday()]
        * MONTH_FACTORS[day.month - 1]
        * after_payday
        * event_factor(day)
        * growth(day)
    )
