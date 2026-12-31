from dataclasses import dataclass
from random import Random


@dataclass(frozen=True, slots=True)
class TextFile:
    name: str
    content: str


def cut(rng: Random, content: str, spared: int) -> str:
    shortest = content.index("\n") + 1
    longest = len(content) - spared
    return content[: shortest + int(rng.random() * (longest - shortest))]
