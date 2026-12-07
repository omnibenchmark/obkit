import os
import tempfile
from pathlib import Path

import pytest

from obkit.logger import _state, emit, init_logger


def test_init_logger_creates_missing_directory_and_returns_log_path():
    with tempfile.TemporaryDirectory() as base:
        d = os.path.join(base, "new-subdir")
        assert not os.path.exists(d)
        p = init_logger(dir=d)
        assert os.path.isdir(d)
        assert os.path.basename(p) == "obkit-events.jsonl"


def test_init_logger_accepts_path_object():
    with tempfile.TemporaryDirectory() as base:
        d = Path(base) / "path-subdir"
        assert not d.exists()
        p = init_logger(dir=d)
        assert d.is_dir()
        assert os.path.basename(p) == "obkit-events.jsonl"


def test_init_logger_file_writes_to_that_file():
    with tempfile.TemporaryDirectory() as base:
        f = Path(base) / "new-subdir" / "events.jsonl"
        p = init_logger(file=f)
        assert p == os.path.join(os.path.realpath(f.parent), "events.jsonl")
        assert f.read_text() == ""  # created at init, before any event
        emit("align", "start")
        assert f.read_text().count("\n") == 1


def test_init_logger_creates_the_log_and_keeps_existing_events():
    with tempfile.TemporaryDirectory() as base:
        p = Path(init_logger(dir=base))
        assert p.read_text() == ""  # created at init, before any event
        emit("align", "start")
        init_logger(dir=base)  # again: appends, does not empty the log
        assert p.read_text().count("\n") == 1


def test_init_logger_file_rejects_a_directory_and_both_forms():
    with tempfile.TemporaryDirectory() as base:
        with pytest.raises(ValueError, match="is a directory"):
            init_logger(file=base)
        with pytest.raises(ValueError, match="not both"):
            init_logger(dir=base, file=Path(base) / "e.jsonl")
        with pytest.raises(ValueError):
            init_logger(file="")


def test_init_logger_rejects_bad_input():
    with pytest.raises(ValueError, match="non-empty"):
        init_logger(dir="")
    with pytest.raises((ValueError, TypeError)):
        init_logger(dir=["a", "b"])  # a type checker flags this before it runs
    with pytest.raises(ValueError, match="give 'dir' or 'file'"):
        init_logger()


def test_init_logger_takes_dir_and_file_by_name_only():
    with pytest.raises(TypeError):
        init_logger("/tmp/logs")


def test_emit_without_init_warns_once_and_noops(capsys):
    _state["log_file"] = None
    _state["warned_uninit"] = False

    result = emit("x", "start")
    captured = capsys.readouterr()
    assert "before init_logger" in captured.err
    assert result is False

    emit("x", "end")
    captured2 = capsys.readouterr()
    assert captured2.err == ""
