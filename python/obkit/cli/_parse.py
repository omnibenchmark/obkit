"""Parse the command line: build an argparse parser for the declared inputs and
params plus ob's own flags, then check what ob passed."""

from __future__ import annotations

import argparse
import warnings
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from ._types import STR_TO

if TYPE_CHECKING:
    from ._schema import Input
    from ._spec import Param


def _output_pair(value: str) -> tuple[str, Path]:
    oid, sep, path = value.partition("=")
    if not sep or not oid or not path:
        raise argparse.ArgumentTypeError(f"expected ID=PATH, got {value!r}")
    return oid, Path(path)


def _add_param(p: argparse.ArgumentParser, name: str, prm: Param) -> None:
    kwargs: dict[str, Any] = {
        "type": STR_TO[prm.type],
        "choices": prm.choices,
        "help": prm.type.__name__,
    }
    if prm.required:
        kwargs["required"] = True
    else:
        kwargs["default"] = prm.default
    if prm.type is bool:
        # ob writes a true bool as a bare --flag, a false one as --flag False
        kwargs.update(nargs="?", const=True)
    p.add_argument(f"--{name}", dest=name, **kwargs)


def _build_parser(
    inputs: Sequence[Input], params: Sequence[tuple[str, Param]]
) -> argparse.ArgumentParser:
    # no prefix matching: `--output` must not count as `--output_dir`
    p = argparse.ArgumentParser(allow_abbrev=False)
    for i in inputs:
        p.add_argument(i.flag, dest=i.name, type=Path, required=True, help=i.help)
    for name, prm in params:
        _add_param(p, name, prm)
    # ob's own flags
    p.add_argument("--output", type=_output_pair, action="append", default=[])
    p.add_argument("--from-files", dest="from_files", type=Path)
    # still passed by ob at api 0.8, dropped at 0.10; paths come from --output
    p.add_argument("--output_dir", help=argparse.SUPPRESS)
    p.add_argument("--name", help=argparse.SUPPRESS)
    return p


def parse(
    inputs: Sequence[Input],
    params: Sequence[tuple[str, Param]],
    outputs: Sequence[str],
    argv: Sequence[str] | None,
) -> argparse.Namespace:
    """The parsed command line, flat: one attribute per input and param, plus
    `outputs` (id -> path) and `from_files`. Errors exit through argparse."""
    p = _build_parser(inputs, params)
    args = p.parse_args(argv)
    passed: dict[str, Path] = dict(args.output)
    del args.output, args.output_dir, args.name

    unknown = [o for o in passed if o not in outputs]
    if unknown:
        p.error(f"--output for ids this module does not declare: {', '.join(unknown)}")
    missing_inputs = [
        f"{i.flag} {getattr(args, i.name)}"
        for i in inputs
        if not getattr(args, i.name).exists()
    ]
    if missing_inputs:
        p.error(f"input(s) do not exist: {', '.join(missing_inputs)}")
    not_passed = [o for o in outputs if o not in passed]
    if not_passed:
        warnings.warn(
            f"declared output(s) not passed by --output: {', '.join(not_passed)}",
            stacklevel=3,  # point at the module's .parse() call
        )

    args.outputs = passed
    return args


__all__ = ["parse"]
