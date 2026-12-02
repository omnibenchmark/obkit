"""Param types: Python's own `str`, `int`, `float` and `bool`, and how ob's
command-line strings become values of them."""

from __future__ import annotations

import argparse
from collections.abc import Callable
from typing import TypeVar

Value = str | int | float | bool
"""A param value."""

ParamType = type[str] | type[int] | type[float] | type[bool]
"""A param type: one of `str`, `int`, `float`, `bool`."""

# for param(): the constraints let a type checker see that a default and the
# choices fit the declared type
ParamT = TypeVar("ParamT", str, int, float, bool)

# accepted spellings of a bool value, compared lowercased; ob writes a false
# value as `--flag False` (a true one as a bare `--flag`)
_TRUE = frozenset({"true", "1", "yes"})
_FALSE = frozenset({"false", "0", "no"})


def _bool_from_string(value: str) -> bool:
    # bool() itself would turn the string "False" into True
    v = value.strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    raise argparse.ArgumentTypeError(f"expected a bool (true/false), got {value!r}")


# For each param type, the function that turns the string ob passes on the
# command line into a value of that type. argparse calls it, and names a
# failed conversion after it ("invalid int value: '2.5'"), so str, int and
# float convert themselves.
STR_TO: dict[ParamType, Callable[[str], Value]] = {
    str: str,
    int: int,
    float: float,
    bool: _bool_from_string,
}


def param_type(t: object) -> ParamType:
    """`t` if it is a param type; ValueError for anything else."""
    # bool is a subclass of int, so compare by identity, not issubclass
    for known in STR_TO:
        if t is known:
            return known
    raise ValueError(f"{t!r} is not a param type; use str, int, float or bool")


def check_value(value: object, t: ParamType) -> Value:
    """`value`, a `default=` or one of the `choices=` of `param()`, as a value
    of the param type `t`: an int is accepted for float (and stored as a
    float); ValueError when it does not fit."""
    # bool first: True is also an int
    if isinstance(value, bool):
        if t is bool:
            return value
    elif t is float and isinstance(value, int | float):
        return float(value)
    elif (t is int and isinstance(value, int)) or (t is str and isinstance(value, str)):
        return value
    raise ValueError(f"{value!r} is not a {t.__name__} value")


__all__ = ["STR_TO", "ParamT", "ParamType", "Value", "check_value", "param_type"]
