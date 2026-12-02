"""The declaration side: `Spec`, `Param`, and the stage schema reader."""

from __future__ import annotations

import enum
import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from ._types import ParamT, ParamType, Value, check_value, param_type

if TYPE_CHECKING:
    from ._parse import Args

# ob's id rule for stages, modules and outputs; it also keeps every input and
# param name usable as an attribute of the result (`args.k`)
_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# names an input or param cannot take: result fields (`outputs`, `from_files`)
# and the dests of the flags obkit owns
_RESERVED = frozenset({"outputs", "from_files", "output", "output_dir", "name", "help"})

# schema entries obkit handles itself
_SCHEMA_SKIP = frozenset({"--output_dir", "--name", "--from-files"})


class SpecError(ValueError):
    """A declaration error: raised by the step that makes it, before parsing."""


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
    required: bool = True
    default: Value | None = None
    choices: tuple[Value, ...] | None = None


def param(
    type: type[ParamT],
    /,
    *,
    default: ParamT | None | _Unset = _UNSET,
    required: bool | None = None,
    choices: Sequence[ParamT] | None = None,
) -> Param:
    """A param with a default, an optional one, or one limited to `choices`.

    - `param(int)`: required (same as the bare type `int`);
    - `param(int, default=15)`: 15 when the flag is absent;
    - `param(int, required=False)` (or `default=None`): None when absent;
    - `choices`: the allowed values; a default must be one of them.
    """
    try:
        t = param_type(type)
    except ValueError as e:
        raise SpecError(f"param(): {e}") from None

    # a real value, as opposed to no default or default=None
    has_default = default is not _UNSET and default is not None
    if required is None:
        required = default is _UNSET
    if required and has_default:
        raise SpecError("param(): a required param cannot have a default")
    if required and default is None:
        raise SpecError(
            "param(): default=None makes a param optional; drop required=True"
        )

    value: Value | None = None
    if has_default:
        try:
            value = check_value(default, t)
        except ValueError as e:
            raise SpecError(f"param(): default {e}") from None

    allowed: tuple[Value, ...] | None = None
    if choices is not None:
        if isinstance(choices, str) or len(choices) == 0:
            raise SpecError("param(): choices must be a non-empty sequence of values")
        try:
            allowed = tuple(check_value(c, t) for c in choices)
        except ValueError as e:
            raise SpecError(f"param(): choice {e}") from None
        if value is not None and value not in allowed:
            raise SpecError(
                f"param(): default {value!r} is not one of the choices {list(allowed)}"
            )

    return Param(type=t, required=required, default=value, choices=allowed)


@dataclass(frozen=True)
class Input:
    """One declared input: always a required path."""

    name: str  # attribute name in the result
    flag: str  # option on the command line
    help: str = ""


@dataclass(frozen=True)
class Schema:
    """The parts of a stage schema file obkit uses."""

    path: Path
    stage: str | None
    inputs: tuple[Input, ...]


def _schema_name(flag: str) -> str:
    """The attribute name for a schema flag without `dest`: `--scores.tsv` ->
    `scores_tsv` (the convention of the existing schema helpers)."""
    return flag.lstrip("-").replace(".", "_").replace("-", "_")


def read_schema(path: str | Path) -> Schema:
    """Read a stage schema file (`{"stage": ..., "args": [{"flag", "dest"?,
    "help"?, "type"?}]}`). Every entry is an input path; `type` is ignored;
    `--output_dir`, `--name` and `--from-files` entries are skipped."""
    p = Path(path)
    where = f"schema(): {p}"
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SpecError(f"{where}: file not found") from None
    except (OSError, json.JSONDecodeError) as e:
        raise SpecError(f"{where}: cannot read: {e}") from None

    if not isinstance(doc, dict) or not isinstance(doc.get("args", []), list):
        raise SpecError(f'{where}: expected an object with an "args" list')
    stage = doc.get("stage")
    inputs: list[Input] = []
    for i, entry in enumerate(doc.get("args", [])):
        flag = entry.get("flag") if isinstance(entry, dict) else None
        if not isinstance(flag, str) or not flag.startswith("--") or len(flag) < 3:
            raise SpecError(f'{where}: args[{i}] needs a "flag" such as "--input_h5"')
        if flag in _SCHEMA_SKIP:
            continue
        name = entry.get("dest") or _schema_name(flag)
        help_ = entry.get("help", "")
        if not isinstance(name, str) or not isinstance(help_, str):
            raise SpecError(f'{where}: args[{i}]: "dest" and "help" must be strings')
        inputs.append(Input(name=name, flag=flag, help=help_))
    return Schema(
        path=p, stage=stage if isinstance(stage, str) else None, inputs=tuple(inputs)
    )


InputSource = Literal["schema", "hand"]


@dataclass(frozen=True)
class Spec:
    """What a module accepts: inputs, params and outputs, declared in any order.

    Immutable: each step returns a new `Spec`. Start one with the module-level
    `schema()`, `inputs()`, `params()` or `outputs()`; finish with `.parse()`.
    """

    input_source: InputSource | None = None
    schema_file: Schema | None = None
    declared_inputs: tuple[Input, ...] = ()
    declared_params: tuple[tuple[str, Param], ...] = ()
    declared_outputs: tuple[str, ...] = ()
    # every input and param name so far: they share the flat result, so a name
    # may appear only once across schema(), inputs() and params()
    _names: frozenset[str] = field(default=frozenset(), repr=False)

    def _claim(self, step: str, names: Sequence[str]) -> frozenset[str]:
        """The names taken after adding `names`; SpecError on a clash."""
        taken = set(self._names)
        for n in names:
            if not _ID.match(n):
                raise SpecError(
                    f"{step}: {n!r} is not a valid name (letters, digits, _)"
                )
            if n in _RESERVED:
                raise SpecError(
                    f"{step}: {n!r} is reserved by obkit; choose another name"
                )
            if n in taken:
                raise SpecError(f"{step}: {n!r} is declared more than once")
            taken.add(n)
        return frozenset(taken)

    def _check_inputs_once(self, step: str, source: InputSource) -> None:
        """Inputs come from one schema or from inputs() calls, never both: a stage
        schema already lists every input ob passes to the module."""
        if self.input_source == "schema" and source == "schema":
            raise SpecError(f"{step}: only one schema per module")
        if self.input_source is not None and self.input_source != source:
            raise SpecError(
                f"{step}: inputs already come from "
                f"{'a schema' if self.input_source == 'schema' else 'inputs()'}; "
                "declare inputs by hand or with schema(), not both"
            )

    def schema(self, path: str | Path) -> Spec:
        """Declare the inputs listed in a stage schema file."""
        self._check_inputs_once("schema()", "schema")
        sch = read_schema(path)
        names = self._claim(f"schema(): {sch.path}", [i.name for i in sch.inputs])
        return replace(
            self,
            input_source="schema",
            schema_file=sch,
            declared_inputs=self.declared_inputs + sch.inputs,
            _names=names,
        )

    def inputs(self, *ids: str) -> Spec:
        """Declare input ids by hand; each is a required path `--<id>`."""
        if not ids:
            raise SpecError("inputs(): give at least one input id")
        if not all(isinstance(i, str) for i in ids):
            raise SpecError("inputs(): input ids must be strings")
        self._check_inputs_once("inputs()", "hand")
        names = self._claim("inputs()", ids)
        new = tuple(Input(name=i, flag=f"--{i}") for i in ids)
        return replace(
            self,
            input_source="hand",
            declared_inputs=self.declared_inputs + new,
            _names=names,
        )

    def params(self, **params: ParamType | Param) -> Spec:
        """Declare the entrypoint's params: `name=int` (required) or
        `name=param(...)`."""
        if not params:
            raise SpecError("params(): give at least one param, e.g. k=int")
        names = self._claim("params()", list(params))
        new: list[tuple[str, Param]] = []
        for n, p in params.items():
            if isinstance(p, Param):
                new.append((n, p))
                continue
            try:
                new.append((n, Param(type=param_type(p))))
            except ValueError as e:
                raise SpecError(f"params(): {n}: {e}") from None
        return replace(
            self, declared_params=self.declared_params + tuple(new), _names=names
        )

    def outputs(self, *ids: str) -> Spec:
        """Declare the output ids the module writes (passed as `--output ID=PATH`)."""
        if not ids:
            raise SpecError("outputs(): give at least one output id")
        seen = set(self.declared_outputs)
        for i in ids:
            if not isinstance(i, str) or not _ID.match(i):
                raise SpecError(
                    f"outputs(): {i!r} is not a valid output id (letters, digits, _)"
                )
            if i in seen:
                raise SpecError(f"outputs(): {i!r} is declared more than once")
            seen.add(i)
        return replace(self, declared_outputs=self.declared_outputs + tuple(ids))

    def parse(self, argv: Sequence[str] | None = None) -> Args:
        """Parse the command line (default: `sys.argv[1:]`). Exits with status 2
        and a usage line on an error, like argparse."""
        # imported here: _parse needs Spec for its type hints, so a top-level
        # import would be circular
        from ._parse import parse_spec

        return parse_spec(self, argv)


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
    "Input",
    "Param",
    "Schema",
    "Spec",
    "SpecError",
    "inputs",
    "outputs",
    "param",
    "params",
    "read_schema",
    "schema",
]
