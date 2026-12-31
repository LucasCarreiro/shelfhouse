from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from itertools import zip_longest


@dataclass(frozen=True, slots=True)
class State:
    since: date
    facts: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Version:
    facts: tuple[str, ...]
    valid_from: date
    valid_to: date | None


def known_versions(states: Sequence[State], nights: Sequence[date]) -> list[Version]:
    starts: list[State] = []
    for state, following in zip_longest(states, states[1:]):
        if not was_exported(state, following, nights):
            continue
        if not starts:
            starts.append(State(states[0].since, state.facts))
        elif state.facts != starts[-1].facts:
            starts.append(state)
    return [
        Version(start.facts, start.since, following.since if following else None)
        for start, following in zip_longest(starts, starts[1:])
    ]


def was_exported(state: State, following: State | None, nights: Sequence[date]) -> bool:
    position = bisect_left(nights, state.since)
    if position == len(nights):
        return False
    return following is None or nights[position] < following.since
