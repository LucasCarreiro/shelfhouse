from datetime import UTC, datetime, timedelta, timezone
from random import Random

from shelfhouse.generator.randomness import chance, pick

COMPANY_TIME = timezone(timedelta(hours=-3))


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    thousands = f"{whole:,}".replace(",", ".")
    return f"{sign}{thousands},{fraction:02d}"


def plain_money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    whole, fraction = divmod(abs(cents), 100)
    return f"{sign}{whole}.{fraction:02d}"


def utc(moment: datetime) -> str:
    return f"{moment.replace(tzinfo=COMPANY_TIME).astimezone(UTC):%Y-%m-%dT%H:%M:%SZ}"


def misspell_customer(rng: Random, code: str) -> str:
    digits = code[1:]
    return pick(
        rng,
        (code.lower(), f"C-{digits}", f" {code} ", digits, digits.lstrip("0")),
    )


def typed_by_hand(rng: Random, text: str) -> str:
    if chance(rng, 0.85):
        return text
    return pick(rng, (text.upper(), text.lower(), f"{text} ", f" {text}"))
