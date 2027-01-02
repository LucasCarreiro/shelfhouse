import argparse
import difflib
import os
import re
import shlex
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

PAGES = ("README.md", "docs/marts.md", "docs/deliveries.md", "docs/design.md")
KEPT_VARIABLES = ("PATH", "LD_LIBRARY_PATH")
REPEATABLE = (
    ("duckdb",),
    ("shelfhouse", "grade"),
    ("shelfhouse", "reconcile"),
    ("shelfhouse", "trace"),
    ("python", "scripts/check_lineage.py"),
    ("python", "scripts/who_stopped.py"),
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the commands of the pages and compare the output with what is written."
    )
    parser.add_argument("--write", action="store_true", help="replace what is written")
    writes: bool = parser.parse_args().write
    checked = different = 0
    for page in map(Path, PAGES):
        text = page.read_text("utf-8")
        for command, written in examples(text):
            checked += 1
            printed = run(command)
            if printed == written:
                continue
            different += 1
            if writes:
                text = text.replace(f"$ {command}\n{written}```", f"$ {command}\n{printed}```")
            else:
                print(f"{page}: {command}")
                print(*difflib.ndiff(written.splitlines(), printed.splitlines()), sep="\n")
        if writes:
            page.write_text(text, encoding="utf-8", newline="\n")
    print(f"{checked} commands, {different} with another output")
    return 0 if writes or not different else 1


def examples(text: str) -> Iterator[tuple[str, str]]:
    for block in re.findall(r"^```console\n(.*?)^```", text, flags=re.MULTILINE | re.DOTALL):
        found = re.match(r'\$ ((?:[^"\n]|"[^"]*")+)\n(.*)', block, flags=re.DOTALL)
        if found and is_repeatable(found[1]):
            yield found[1], found[2]


def is_repeatable(command: str) -> bool:
    words = tuple(shlex.split(command))
    return any(words[: len(start)] == start for start in REPEATABLE)


def run(command: str) -> str:
    finished = subprocess.run(
        shlex.split(command),
        capture_output=True,
        check=True,
        encoding="utf-8",
        env={name: os.environ[name] for name in KEPT_VARIABLES if name in os.environ},
    )
    return finished.stdout


if __name__ == "__main__":
    sys.exit(main())
