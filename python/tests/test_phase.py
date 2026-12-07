import json

import pytest

from obkit.logger import init_logger, phase


def read_events(log_file):
    with open(log_file) as f:
        return [json.loads(line) for line in f if line.strip()]


def test_phase_writes_a_start_and_an_end_event(tmp_path):
    log_file = init_logger(dir=tmp_path)
    with phase("pca"):
        pass
    events = read_events(log_file)
    assert [(e["event"], e["phase"]) for e in events] == [
        ("pca", "start"),
        ("pca", "end"),
    ]
    assert "attrs" not in events[1]


def test_phase_attrs_go_on_the_end_event(tmp_path):
    log_file = init_logger(dir=tmp_path)
    with phase("align") as attrs:
        attrs["reads"] = 12345
    start, end = read_events(log_file)
    assert "attrs" not in start
    assert end["attrs"] == {"reads": 12345}


def test_phase_nests(tmp_path):
    log_file = init_logger(dir=tmp_path)
    with phase("cluster"), phase("leiden"):
        pass
    assert [(e["event"], e["phase"]) for e in read_events(log_file)] == [
        ("cluster", "start"),
        ("leiden", "start"),
        ("leiden", "end"),
        ("cluster", "end"),
    ]


def test_phase_marks_a_failed_step_and_reraises(tmp_path):
    log_file = init_logger(dir=tmp_path)
    with pytest.raises(RuntimeError, match="boom"), phase("load") as attrs:
        attrs["n_cells"] = 10
        raise RuntimeError("boom")
    end = read_events(log_file)[-1]
    assert (end["event"], end["phase"]) == ("load", "end")
    assert end["attrs"] == {"n_cells": 10, "error": True}
