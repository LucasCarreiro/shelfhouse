from collections.abc import Sequence
from random import Random
from typing import TypeVar

Option = TypeVar("Option")


def stream(*key: object) -> Random:
    return Random("/".join(str(part) for part in key))


def chance(rng: Random, probability: float) -> bool:
    return rng.random() < probability


def around(rng: Random, mean: float) -> int:
    trials = 2 * int(mean) + 2
    probability = mean / trials
    return sum(rng.random() < probability for _ in range(trials))


def pick(rng: Random, options: Sequence[Option]) -> Option:
    return options[int(rng.random() * len(options))]
