"""Fan-in helpers: read an omnibenchmark gather manifest, collect members into a table.

omnibenchmark (api >= 0.8.0) hands a gather module one file, `--manifest`
(lineage.json v2): every member with its files by output id and its lineage.
ob does not read member contents, because that depends on the format. This
module does, for the simple formats:

- ``.tsv`` / ``.csv``: every row of every member;
- ``.json``: a flat object is one row, a list of flat objects is one row each;
  nested values are kept as JSON text.

Each collected row is prefixed with the member's lineage: one column per stage
(the module id), ``<stage>_params`` (parameter hash), and ``value_<name>`` for
a foreach value. Pure stdlib.
"""

import csv
import json
import os

__all__ = ["read_manifest", "collect", "write_tsv"]


def read_manifest(path):
    """One dict per (member, output id): lineage columns plus ``output_id`` and ``path``."""
    with open(path) as fh:
        manifest = json.load(fh)
    rows = []
    for member in manifest["members"]:
        lineage = {}
        for step in member.get("lineage", []):
            lineage[step["stage"]] = step["module"]
            lineage[f"{step['stage']}_params"] = step["params"]
        for name, value in (member.get("value") or {}).items():
            lineage[f"value_{name}"] = value
        for output_id, file in member["files"].items():
            rows.append({**lineage, "output_id": output_id, "path": file})
    return rows


def _read_member(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".tsv", ".csv"):
        with open(path, newline="") as fh:
            return list(csv.DictReader(fh, delimiter="\t" if ext == ".tsv" else ","))
    if ext == ".json":
        with open(path) as fh:
            data = json.load(fh)
        records = data if isinstance(data, list) else [data]
        return [
            {
                k: json.dumps(v) if isinstance(v, (dict, list)) else v
                for k, v in record.items()
            }
            for record in records
        ]
    raise ValueError(f"obkit.collector: unsupported member format: {path}")


def collect(manifest_path, output_id=None):
    """Rows of every member file (of ``output_id``, or all), lineage first.

    Returns ``(columns, rows)``: lineage columns in order of first appearance,
    then the members' own columns in order of first appearance.
    """
    lineage_cols, data_cols, rows = {}, {}, []
    for entry in read_manifest(manifest_path):
        if output_id is not None and entry["output_id"] != output_id:
            continue
        lineage = {k: v for k, v in entry.items() if k != "path"}
        lineage_cols.update(dict.fromkeys(lineage))
        for record in _read_member(entry["path"]):
            data_cols.update(dict.fromkeys(k for k in record if k not in lineage))
            rows.append({**record, **lineage})
    return list(lineage_cols) + [c for c in data_cols if c not in lineage_cols], rows


def write_tsv(columns, rows, path):
    """Write ``rows`` as TSV; a missing value is written as ``NA``."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(
            fh, columns, delimiter="\t", restval="NA", lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)
