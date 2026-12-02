"""The parsing side: build an argparse parser from a `Spec`, handle the flags ob
owns, check paths, and return the flat `Args`."""

from __future__ import annotations

import argparse
import sys
import warnings
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from ._types import CONVERTERS

if TYPE_CHECKING:
    from ._spec import Spec

# argparse dests of the flags obkit owns; never part of the result
_OUTPUT = "_obkit_output"
_FROM_FILES = "_obkit_from_files"
_OUTPUT_DIR = "_obkit_output_dir"
_NAME = "_obkit_name"


class MissingOutputWarning(UserWarning):
    """A declared output that ob did not pass (`--output ID=PATH`)."""


class Args:
    """The parsed command line, flat: one attribute per input (`Path`) and per
    param (typed, or None), plus `outputs` and `from_files`. Read-only."""

    # __setattr__ refuses every assignment, so __init__ goes through
    # object.__setattr__; inputs and params live in _values and are served by
    # __getattr__
    __slots__ = ("_values", "from_files", "outputs")

    outputs: Mapping[str, Path]
    from_files: Path | None

    def __init__(
        self,
        values: Mapping[str, Any],
        outputs: Mapping[str, Path],
        from_files: Path | None,
    ) -> None:
        object.__setattr__(self, "_values", MappingProxyType(dict(values)))
        object.__setattr__(self, "outputs", MappingProxyType(dict(outputs)))
        object.__setattr__(self, "from_files", from_files)

    # returns Any so that `args.k` type-checks in module code; the values carry
    # their real types (Path, int, ...) at run time
    def __getattr__(self, name: str) -> Any:
        values: Mapping[str, Any] = object.__getattribute__(self, "_values")
        try:
            return values[name]
        except KeyError:
            raise AttributeError(f"no input or param named {name!r}") from None

    def __setattr__(self, name: str, value: object) -> None:
        raise AttributeError("Args is read-only")

    def __delattr__(self, name: str) -> None:
        raise AttributeError("Args is read-only")

    def __iter__(self) -> Iterator[str]:
        """The input and param names, in declaration order."""
        return iter(self._values)

    def as_dict(self) -> dict[str, Any]:
        """Inputs and params, plus `outputs` and `from_files`, as a plain dict."""
        return {
            **self._values,
            "outputs": dict(self.outputs),
            "from_files": self.from_files,
        }

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Args) and self.as_dict() == other.as_dict()

    # compared by value, so not hashable (like the dicts it holds)
    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        inner = ", ".join(f"{k}={v!r}" for k, v in self.as_dict().items())
        return f"Args({inner})"


def _output_pair(value: str) -> tuple[str, Path]:
    oid, sep, path = value.partition("=")
    if not sep or not oid or not path:
        raise argparse.ArgumentTypeError(f"expected ID=PATH, got {value!r}")
    return oid, Path(path)


def _split_list_hint(tokens: Sequence[str]) -> str | None:
    """A value ob passed unquoted, so the shell split it ('[1,' '2]')."""
    for tok in tokens:
        if tok.startswith("[") and not tok.endswith("]"):
            return (
                f"{tok!r} looks like a list value the shell split into words: "
                "ob passes parameter values unquoted, so give it a value without spaces"
            )
    return None


def _build_parser(spec: Spec) -> argparse.ArgumentParser:
    """An argparse parser for the declared inputs and params plus the flags ob
    owns, grouped that way in `--help`."""
    stage = spec.schema_file.stage if spec.schema_file else None
    p = argparse.ArgumentParser(
        description=f"omnibenchmark module, stage {stage}" if stage else None,
        # no prefix matching: `--off` must not count as `--offset`, nor
        # `--output` as `--output_dir`
        allow_abbrev=False,
    )

    if spec.declared_inputs:
        g = p.add_argument_group("inputs")
        for i in spec.declared_inputs:
            g.add_argument(
                i.flag,
                dest=i.name,
                metavar="PATH",
                type=Path,
                required=True,
                help=i.help,
            )

    if spec.declared_params:
        g = p.add_argument_group("params")
        for name, prm in spec.declared_params:
            kwargs: dict[str, Any] = {
                "dest": name,
                "type": CONVERTERS[prm.type],
                "required": prm.required,
                "default": prm.default,
                "help": prm.type.__name__
                + ("" if prm.required else f" (default: {prm.default})"),
            }
            if prm.choices is not None:
                kwargs["choices"] = prm.choices
            if prm.type is bool:
                # ob writes a true bool as a bare --flag, a false one as --flag False
                kwargs.update(nargs="?", const=True, metavar="BOOL")
            g.add_argument(f"--{name}", **kwargs)

    g = p.add_argument_group("omnibenchmark")
    outs = ", ".join(spec.declared_outputs) or "none declared"
    g.add_argument(
        "--output",
        dest=_OUTPUT,
        metavar="ID=PATH",
        type=_output_pair,
        action="append",
        default=[],
        help=f"where to write each output (repeated); outputs: {outs}",
    )
    g.add_argument(
        "--from-files",
        dest=_FROM_FILES,
        metavar="MANIFEST",
        type=Path,
        default=None,
        help="gather manifest (gather modules only)",
    )
    # still passed by ob at api 0.8, dropped at 0.10; paths come from --output
    g.add_argument("--output_dir", dest=_OUTPUT_DIR, help=argparse.SUPPRESS)
    g.add_argument("--name", dest=_NAME, help=argparse.SUPPRESS)
    return p


def _path_problems(
    inputs: Mapping[str, Path], from_files: Path | None, outputs: Mapping[str, Path]
) -> list[str]:
    """Every path that cannot work, so one run reports them all: inputs must
    exist, the manifest must be a file, and each output needs an existing
    directory (ob creates it) and must not be a directory itself."""
    problems = [
        f"input --{n}: {p} does not exist" for n, p in inputs.items() if not p.exists()
    ]
    if from_files is not None and not from_files.is_file():
        problems.append(f"--from-files: {from_files} is not a file")
    for oid, p in outputs.items():
        if p.is_dir():
            problems.append(f"output {oid}: {p} is a directory")
        elif not p.parent.is_dir():
            problems.append(f"output {oid}: directory {p.parent} does not exist")
    return problems


def parse_spec(spec: Spec, argv: Sequence[str] | None) -> Args:
    """`Spec.parse()`: errors exit through `parser.error()` (status 2, usage line)."""
    parser = _build_parser(spec)
    tokens = list(sys.argv[1:] if argv is None else argv)

    hint = _split_list_hint(tokens)
    if hint is not None:
        parser.error(hint)

    # parse_known_args rather than parse_args, to explain leftover words below
    ns, extra = parser.parse_known_args(tokens)
    if extra:
        msg = f"unrecognized arguments: {' '.join(extra)}"
        if any(not t.startswith("-") for t in extra):
            msg += " (ob passes values unquoted, so a value with spaces arrives as several words)"
        parser.error(msg)

    pairs: list[tuple[str, Path]] = getattr(ns, _OUTPUT)
    outputs: dict[str, Path] = {}
    for oid, path in pairs:
        if oid in outputs:
            parser.error(f"--output {oid} given more than once")
        outputs[oid] = path

    declared = set(spec.declared_outputs)
    unknown = [o for o in outputs if o not in declared]
    if unknown:
        parser.error(
            f"--output for ids this module does not declare: {', '.join(unknown)}"
        )
    missing = [o for o in spec.declared_outputs if o not in outputs]
    if missing:
        warnings.warn(
            f"declared output(s) not passed by --output: {', '.join(missing)}",
            MissingOutputWarning,
            stacklevel=3,  # point at the module's .parse() call
        )

    from_files: Path | None = getattr(ns, _FROM_FILES)
    inputs: dict[str, Path] = {
        i.name: getattr(ns, i.name) for i in spec.declared_inputs
    }

    problems = _path_problems(inputs, from_files, outputs)
    if problems:
        parser.error("; ".join(problems))

    values: dict[str, Any] = dict(inputs)
    for name, _ in spec.declared_params:
        values[name] = getattr(ns, name)
    return Args(values, outputs, from_files)
