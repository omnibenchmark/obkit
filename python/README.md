# obkit

Utility toolkit for [omnibenchmark](https://omnibenchmark.org) modules and
Snakemake workflows. Pure stdlib, zero runtime dependencies.

The R implementation lives in the same repository under `r/obkit`.

## Install

```bash
pip install obkit
```

## Modules

| module         | purpose                                                                                                                                                                |
| -------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `obkit.cli`    | Parse the command line arguments omnibenchmark gives a module: inputs (from a stage schema or by hand), typed params and `--output ID=PATH` outputs, in one chain.     |
| `obkit.logger` | Structured JSONL lifecycle event logging — drop phase-boundary anchors into a log file so downstream tooling can attribute profiler samples to named phases of a rule. |
| `obkit.prof`   | Parse and align profiler output (denet, Snakemake bench files) with logger events for per-phase resource attribution. _(in progress)_                                  |

## Usage

### Command line parsing

```python
from obkit import cli

args = (
    cli.schema("src/common/schema/transform.json")    # or cli.inputs("matrix_h5", ...)
    .params(k=int, n_iter=cli.param(int, default=15))
    .outputs("result_tsv", "summary_json")
    .parse()
)
args.matrix_h5              # pathlib.Path
args.k                      # int
args.outputs["result_tsv"]  # pathlib.Path
args.from_files             # pathlib.Path, or None outside a gather
```

See the [usage guide](https://github.com/omnibenchmark/obkit/blob/main/docs/usage-cli.md)
for params, schema files and the checks.

### Logging

Mark each step with a start and an end event, either around a block with
`phase()`:

```python
from obkit.logger import emit, init_logger, phase

init_logger(dir="/path/to/logdir")              # <dir>/obkit-events.jsonl
# or a file of your choosing, e.g. the path ob passes for an events output:
# init_logger(file="/path/to/events.jsonl")

with phase("align") as attrs:
    attrs["reads"] = align()       # optional: details for the end event
```

or explicitly with `emit()`:

```python
emit("align", "start")
reads = align()
emit("align", "end", attrs={"reads": reads})
```

Both write the same two events, the end one with `"attrs": {"reads": …}`.
`phase()` is the tidy choice for a block, and also writes the end event if the
block raises, marked with `error: true`. `emit()` fits less structured cases:
a step that starts and ends in different places (functions, callbacks), or
steps that overlap rather than nest.

See the [wire format spec](https://github.com/omnibenchmark/obkit/blob/main/docs/spec-logger.md)
for the record schema.

## Status

v0.1, pre-release. Wire format is stable; API may still shift.

## License

MIT — see [LICENSE](LICENSE).
