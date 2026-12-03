from __future__ import annotations

import json
import os
import socket
import sys
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, TypedDict


class _State(TypedDict):
    log_file: str | None
    warned_uninit: bool


_state: _State = {
    "log_file": None,
    "warned_uninit": False,
}


def _non_empty(value: str | Path, name: str) -> None:
    if not str(value):
        raise ValueError(f"init_logger(): '{name}' must be a non-empty string or Path")


def init_logger(
    *, dir: str | Path | None = None, file: str | Path | None = None
) -> str:
    """Set where `emit()` appends events, create that file, and return its path.

    - `init_logger(dir=path)`: `<path>/obkit-events.jsonl`;
    - `init_logger(file=path)`: exactly `path`, e.g. the path ob passes for an
      events output (`--output events=PATH`).

    Give one of the two, by name. Missing directories are created, and so is the file
    (empty), so a declared events output exists even if nothing is emitted.
    """
    if dir is not None and file is not None:
        raise ValueError("init_logger(): give 'dir' or 'file', not both")
    if file is not None:
        _non_empty(file, "file")
        if os.path.isdir(file):
            raise ValueError(
                f"init_logger(): file {file} is a directory; pass it as 'dir'"
            )
        parent = os.path.dirname(os.path.abspath(file))
        os.makedirs(parent, exist_ok=True)
        log_file = os.path.join(os.path.realpath(parent), os.path.basename(file))
    elif dir is not None:
        _non_empty(dir, "dir")
        os.makedirs(dir, exist_ok=True)
        log_file = os.path.join(os.path.realpath(dir), "obkit-events.jsonl")
    else:
        raise ValueError("init_logger(): give 'dir' or 'file'")
    # append mode: an existing log keeps its events
    with open(log_file, "a", encoding="utf-8"):
        pass
    _state["log_file"] = log_file
    _state["warned_uninit"] = False
    return log_file


def _iso_ts() -> str:
    now = datetime.now(UTC)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def emit(
    event: str,
    phase: Literal["start", "end"],
    attrs: dict[str, Any] | None = None,
) -> bool:
    """Append one event to the log; True if it was written. Never raises on a
    failed write, only on bad arguments."""
    if not isinstance(event, str) or not event:
        raise ValueError("emit(): 'event' must be a non-empty string")
    if phase not in ("start", "end"):
        raise ValueError('emit(): \'phase\' must be "start" or "end"')

    log_file = _state["log_file"]
    if log_file is None:
        if not _state["warned_uninit"]:
            print(
                "obkit: emit() called before init_logger(); events discarded.",
                file=sys.stderr,
            )
            _state["warned_uninit"] = True
        return False

    rec: dict[str, Any] = {
        "ts": _iso_ts(),
        "event": event,
        "phase": phase,
        "pid": os.getpid(),
        "host": socket.gethostname(),
    }
    if attrs is not None:
        if not isinstance(attrs, dict):
            raise ValueError("emit(): 'attrs' must be a dict")
        rec["attrs"] = attrs

    try:
        line = json.dumps(rec, separators=(",", ":"))
        with open(log_file, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        return True
    except Exception as e:  # noqa: BLE001 -- logging must never crash the caller
        print(f"obkit: emit() write failed: {e}", file=sys.stderr)
        return False


@contextmanager
def phase(event: str) -> Generator[dict[str, Any], None, None]:
    """Mark the block as one step: a start event before it, an end event after.

        with phase("pca"):
            run_pca(...)

        with phase("align") as attrs:
            attrs["reads"] = align(...)

    The block may add to `attrs`, which go on the end event. The end event is
    written even if the block raises; it then also carries `error: True`, and
    the exception propagates.
    """
    attrs: dict[str, Any] = {}
    emit(event, "start")
    try:
        yield attrs
    except BaseException:
        attrs["error"] = True
        raise
    finally:
        emit(event, "end", attrs or None)


__all__ = ["emit", "init_logger", "phase"]
