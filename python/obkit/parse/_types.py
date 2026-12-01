"""Param types: the generated name tables plus hand-written converters."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import get_args

# TypeName, Canonical and CANONICAL come from spec/types.json, via spec/generate.py
from ._types_gen import CANONICAL, Canonical, TypeName

Value = str | int | float | bool

# accepted spellings of a logical value, compared lowercased; ob writes a
# false value as `--flag False` (a true one as a bare `--flag`)
_TRUE = frozenset({"true", "1", "yes"})
_FALSE = frozenset({"false", "0", "no"})


# argparse names a failed conversion after the converter's __name__
# ("invalid integer value: '2.5'"), so the converters carry R's type names.
def character(value: str) -> str:
    return value  # values arrive as strings already


def integer(value: str) -> int:
    return int(value)


def numeric(value: str) -> float:
    return float(value)


def logical(value: str) -> bool:
    v = value.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise argparse.ArgumentTypeError(f"expected a logical (true/false), got {value!r}")


CONVERTERS: dict[Canonical, Callable[[str], Value]] = {
    "character": character,
    "integer": integer,
    "numeric": numeric,
    "logical": logical,
}


def canonical(type_name: str) -> Canonical:
    """R's name for a type name or alias; ValueError for anything else."""
    try:
        return CANONICAL[type_name]
    except (KeyError, TypeError):
        known = ", ".join(f'"{t}"' for t in get_args(TypeName))
        raise ValueError(f"unknown type {type_name!r}; use one of {known}") from None


def coerce(value: object, type_: Canonical) -> Value:
    """`value` as a value of `type_` (an int is accepted for numeric);
    ValueError when it does not fit."""
    if type_ == "character" and isinstance(value, str):
        return value
    if type_ == "integer" and isinstance(value, int) and not isinstance(value, bool):
        return value
    if (
        type_ == "numeric"
        and isinstance(value, int | float)
        and not isinstance(value, bool)
    ):
        return float(value)
    if type_ == "logical" and isinstance(value, bool):
        return value
    raise ValueError(f"{value!r} is not a {type_} value")


__all__ = [
    "CANONICAL",
    "CONVERTERS",
    "Canonical",
    "TypeName",
    "Value",
    "canonical",
    "character",
    "coerce",
    "integer",
    "logical",
    "numeric",
]
