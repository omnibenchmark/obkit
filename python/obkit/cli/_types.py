"""Param types: Python's own `str`, `int`, `float` and `bool`, and the converters
that turn ob's command-line strings into them."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import TypeVar

Value = str | int | float | bool

# the types a param can take; the TypeVar's constraints let mypy check that a
# default and its choices fit the declared type
ParamType = type[str] | type[int] | type[float] | type[bool]
V = TypeVar("V", str, int, float, bool)

# accepted spellings of a bool value, compared lowercased; ob writes a false
# value as `--flag False` (a true one as a bare `--flag`)
_TRUE = frozenset({"true", "1", "yes"})
_FALSE = frozenset({"false", "0", "no"})


def _bool(value: str) -> bool:
    # bool() itself would turn the string "False" into True
    v = value.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise argparse.ArgumentTypeError(f"expected a bool (true/false), got {value!r}")


# argparse names a failed conversion after the converter ("invalid int value:
# '2.5'"), so str, int and float convert themselves
CONVERTERS: dict[ParamType, Callable[[str], Value]] = {
    str: str,
    int: int,
    float: float,
    bool: _bool,
}


def check_type(t: object) -> ParamType:
    """`t` if it is a param type; ValueError for anything else."""
    # bool is a subclass of int, so compare by identity, not issubclass
    for known in CONVERTERS:
        if t is known:
            return known
    raise ValueError(f"{t!r} is not a param type; use str, int, float or bool")


def coerce(value: object, t: ParamType) -> Value:
    """`value` as a value of `t` (an int is accepted for float); ValueError when
    it does not fit."""
    if t is bool:
        ok = isinstance(value, bool)
    elif t is float:
        ok = isinstance(value, int | float) and not isinstance(value, bool)
    elif t is int:
        ok = isinstance(value, int) and not isinstance(value, bool)
    else:
        ok = isinstance(value, str)
    if not ok:
        raise ValueError(f"{value!r} is not a {t.__name__} value")
    return float(value) if t is float else value  # type: ignore[arg-type,return-value]


__all__ = ["CONVERTERS", "ParamType", "V", "Value", "check_type", "coerce"]
