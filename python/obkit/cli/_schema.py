"""Read the inputs a stage schema file lists."""

from __future__ import annotations

import json
from pathlib import Path
from typing import NamedTuple

# ob's flags that `.parse()` reads itself: a schema entry for one is skipped.
# `--name` and `--output_dir` are reserved names instead (until api 0.10).
OB_FLAGS = frozenset({"--output", "--from-files"})


class Input(NamedTuple):
    """One declared input: always a required path."""

    name: str  # attribute name in the result
    flag: str  # option on the command line
    help: str = ""


def flag_name(flag: str) -> str:
    """A flag's attribute name: `--scores.tsv` -> `scores_tsv`."""
    return flag[2:].replace(".", "_").replace("-", "_")


def read_schema(path: str | Path) -> list[Input]:
    """The inputs in a stage schema file's `args` list: each entry is a path,
    named after its `dest`, or after the flag with `.` and `-` turned into `_`
    (`--scores.tsv` -> `scores_tsv`). An entry's `type` is ignored. ValueError
    for an entry without a `--flag`."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    inputs: list[Input] = []
    for entry in doc.get("args", []):
        flag = entry.get("flag")
        if not isinstance(flag, str) or not flag.startswith("--"):
            raise ValueError(f'{path}: an entry needs a "flag" such as "--x"')
        if flag in OB_FLAGS:
            continue
        name = entry.get("dest") or flag_name(flag)
        inputs.append(Input(name, flag, entry.get("help", "")))
    return inputs


__all__ = ["OB_FLAGS", "Input", "flag_name", "read_schema"]
