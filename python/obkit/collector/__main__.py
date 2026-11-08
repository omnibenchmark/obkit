#!/usr/bin/env python3
"""omnibenchmark gather entrypoint: collect every member into one TSV.

    collector --manifest lineage.json --output <id>=table.tsv [--from <output id>]

Also accepts and ignores the runtime's --output_dir / --name. Runs from a
checkout without installing obkit (the module repo is this repo).
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from obkit.collector import collect, write_tsv  # noqa: E402


def main(argv=None):
    p = argparse.ArgumentParser(prog="obkit.collector", allow_abbrev=False)
    p.add_argument("--manifest", required=True)
    p.add_argument("--output", action="append", default=[], metavar="ID=PATH")
    p.add_argument("--from", dest="from_id", help="collect only this output id")
    p.add_argument("--output_dir")
    p.add_argument("--name")
    args = p.parse_args(argv)
    if len(args.output) != 1 or "=" not in args.output[0]:
        p.error("expected exactly one --output ID=PATH")
    path = args.output[0].split("=", 1)[1]
    columns, rows = collect(args.manifest, args.from_id)
    write_tsv(columns, rows, path)
    print(f"obkit.collector: wrote {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()
