"""Declare what a module accepts: inputs, params and outputs, in any order."""

from __future__ import annotations

import argparse
import enum
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from ._parse import parse
from ._schema import OB_FLAGS, Input, flag_name, read_schema
from ._types import ParamT, ParamType, Value, param_type

# ob passes --name and --output_dir until api 0.10
_OB_RESERVED = frozenset({"name", "output_dir"})
# also ob's flags that obkit reads, the result's `outputs`, and --help
_RESERVED = _OB_RESERVED | {flag_name(f) for f in OB_FLAGS} | {"outputs", "help"}


class SpecError(ValueError):
    """A declaration error, raised by the step that makes it."""


# param() needs to tell "no default given" (required) from `default=None`
# (optional, None when absent), so its default is this sentinel, not None.
# An enum member, so a type checker can narrow it away with `is`.
class _Unset(enum.Enum):
    UNSET = enum.auto()


_UNSET = _Unset.UNSET


@dataclass(frozen=True)
class Param:
    """One param declaration; build it with `param()`."""

    type: ParamType
    default: Value | None | _Unset = _UNSET
    choices: Sequence[Value] | None = None

    @property
    def required(self) -> bool:
        return self.default is _UNSET


def param(
    type: type[ParamT],
    /,
    *,
    default: ParamT | None | _Unset = _UNSET,
    choices: Sequence[ParamT] | None = None,
) -> Param:
    """A param with a default, or one limited to `choices`:

    - `param(int, default=15)`: 15 when the flag is absent;
    - `param(int, default=None)`: None when absent;
    - `param(str, choices=["fast", "exact"])`: required, one of the choices.
    """
    try:
        t = param_type(type)
    except ValueError as e:
        raise SpecError(f"param(): {e}") from None
    return Param(t, default, choices)


def _check_reserved(step: str, name: str) -> None:
    if name in _RESERVED:
        raise SpecError(f"{step}: {name!r} is reserved by obkit; choose another name")


class Spec:
    """What a module accepts: inputs, params and outputs, declared in any order.

    Start one with the module-level `schema()`, `inputs()`, `params()` or
    `outputs()`; each step adds to it and returns it; finish with `.parse()`.
    """

    def __init__(self) -> None:
        self._inputs: list[Input] = []
        self._params: list[tuple[str, Param]] = []
        self._outputs: list[str] = []
        self._input_source: str | None = None  # "schema()" or "inputs()"

    def _add_inputs(self, step: str, inputs: Sequence[Input]) -> Spec:
        # inputs come from one schema or from inputs() calls, never both: a
        # stage schema already lists every input ob passes to the module
        if step == "schema()" and self._input_source == step:
            raise SpecError("schema(): only one schema per module")
        if self._input_source not in (None, step):
            raise SpecError(
                f"{step}: inputs already come from {self._input_source}; "
                "declare inputs by hand or with schema(), not both"
            )
        self._input_source = step
        for i in inputs:
            _check_reserved(step, i.name)
        self._inputs.extend(inputs)
        return self

    def schema(self, path: str | Path) -> Spec:
        """Declare the inputs listed in a stage schema file."""
        try:
            inputs = read_schema(path)
        except ValueError as e:
            raise SpecError(f"schema(): {e}") from None
        return self._add_inputs("schema()", inputs)

    def inputs(self, *ids: str) -> Spec:
        """Declare input ids by hand; each is a required path `--<id>`."""
        return self._add_inputs("inputs()", [Input(i, f"--{i}") for i in ids])

    def params(self, **params: ParamType | Param) -> Spec:
        """Declare the entrypoint's params: `name=int` (required) or
        `name=param(...)`."""
        for name, p in params.items():
            _check_reserved("params()", name)
            if not isinstance(p, Param):
                try:
                    p = Param(param_type(p))
                except ValueError as e:
                    raise SpecError(f"params(): {name}: {e}") from None
            self._params.append((name, p))
        return self

    def outputs(self, *ids: str) -> Spec:
        """Declare the output ids the module writes (passed as `--output ID=PATH`)."""
        self._outputs.extend(ids)
        return self

    def parse(self, argv: Sequence[str] | None = None) -> argparse.Namespace:
        """Parse the command line (default: `sys.argv[1:]`). Returns one attribute
        per input (a `Path`) and per param, plus `outputs` (id -> `Path`) and
        `from_files` (the gather manifest, or None). Errors exit with status 2,
        like argparse."""
        return parse(self._inputs, self._params, self._outputs, argv)


def schema(path: str | Path) -> Spec:
    """Start a spec with the inputs listed in a stage schema file."""
    return Spec().schema(path)


def inputs(*ids: str) -> Spec:
    """Start a spec with input ids declared by hand."""
    return Spec().inputs(*ids)


def params(**params: ParamType | Param) -> Spec:
    """Start a spec with the entrypoint's params."""
    return Spec().params(**params)


def outputs(*ids: str) -> Spec:
    """Start a spec with the output ids the module writes."""
    return Spec().outputs(*ids)


__all__ = [
    "Param",
    "Spec",
    "SpecError",
    "inputs",
    "outputs",
    "param",
    "params",
    "schema",
]
