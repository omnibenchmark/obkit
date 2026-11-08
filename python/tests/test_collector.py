import json

from obkit.collector import collect, read_manifest, write_tsv
from obkit.collector.__main__ import main


def _manifest(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps({"SI": 0.9, "n_cells": 10}))
    (tmp_path / "b.json").write_text(json.dumps({"SI": 0.8, "extra": {"k": 1}}))
    (tmp_path / "c.tsv").write_text("pc\tvalue\n1\t0.5\n2\t0.25\n")

    def member(module, files, value=None):
        m = {
            "node_id": module,
            "files": files,
            "lineage": [
                {"node_id": "d", "stage": "DATA", "module": "d1", "params": "aaaa"},
                {"node_id": module, "stage": "PCA", "module": module, "params": "bbbb"},
            ],
        }
        if value:
            m["value"] = value
        return m

    record = {
        "version": 2,
        "members": [
            member("pa", {"graph": str(tmp_path / "a.json")}),
            member("pb", {"graph": str(tmp_path / "b.json")}, {"sample": "s2"}),
            member("pc", {"table": str(tmp_path / "c.tsv")}),
        ],
    }
    path = tmp_path / "lineage.json"
    path.write_text(json.dumps(record))
    return path


def test_read_manifest_flattens_lineage(tmp_path):
    rows = read_manifest(_manifest(tmp_path))
    assert rows[1]["DATA"] == "d1" and rows[1]["PCA"] == "pb"
    assert rows[1]["PCA_params"] == "bbbb" and rows[1]["value_sample"] == "s2"
    assert rows[1]["output_id"] == "graph"


def test_collect_json_members_one_row_each(tmp_path):
    columns, rows = collect(_manifest(tmp_path), "graph")
    assert len(rows) == 2
    assert columns[:2] == ["DATA", "DATA_params"]
    assert {"SI", "n_cells", "extra"} <= set(columns)
    assert rows[1]["extra"] == '{"k": 1}'  # nested values kept as JSON text


def test_collect_tsv_member_keeps_every_row(tmp_path):
    _, rows = collect(_manifest(tmp_path), "table")
    assert [(r["pc"], r["PCA"]) for r in rows] == [("1", "pc"), ("2", "pc")]


def test_write_tsv_fills_missing_with_na(tmp_path):
    columns, rows = collect(_manifest(tmp_path), "graph")
    out = tmp_path / "out" / "t.tsv"
    write_tsv(columns, rows, out)
    lines = out.read_text().splitlines()
    assert lines[0].split("\t") == columns
    first = dict(zip(columns, lines[1].split("\t")))
    assert first["extra"] == "NA" and first["SI"] == "0.9"


def test_cli_writes_the_output_path(tmp_path):
    out = tmp_path / "table.tsv"
    main(
        [
            "--manifest",
            str(_manifest(tmp_path)),
            "--output",
            f"graph_table={out}",
            "--from",
            "graph",
            "--output_dir",
            str(tmp_path),
            "--name",
            "collect",
        ]
    )
    assert len(out.read_text().splitlines()) == 3


def test_cli_members_mode_lists_paths(tmp_path):
    out = tmp_path / "members.tsv"
    main(["--manifest", str(_manifest(tmp_path)), "--output", f"m={out}", "--from", "graph", "--mode", "members"])
    header, *rows = [line.split("\t") for line in out.read_text().splitlines()]
    assert header[-2:] == ["output_id", "path"] and len(rows) == 2
    assert rows[0][-1].endswith("a.json")
