# obkit

[![obkit status badge](https://omnibenchmark.r-universe.dev/obkit/badges/version)](https://omnibenchmark.r-universe.dev/obkit)
[![PyPI](https://img.shields.io/pypi/v/obkit)](https://pypi.org/project/obkit/)

Utility toolkit for [omnibenchmark](https://omnibenchmark.org) modules and
snakemake workflows. Available for Python and R. Zero or near-zero
dependencies.

## Modules

| module   | purpose |
|----------|---------|
| `logger` | Structured JSONL lifecycle event logging — drop phase-boundary anchors into a log file so downstream tooling can attribute profiler samples to named phases of a rule. [Wire format spec.](docs/spec-logger.md) |
| `cli`    | Parse the command line omnibenchmark gives a module: inputs (from a stage schema or by hand), typed params and `--output ID=PATH` outputs, in one chain. [Usage.](docs/usage-cli.md) |
| `prof`   | Parse and align profiler output (denet, Snakemake bench files) with logger events for per-phase resource attribution. *(in progress)* |

## Language implementations

### Python

`logger` and `prof` are submodules of the `obkit` package:

```python
from obkit.logger import init_logger, emit, phase
from obkit.prof import ...       # coming soon
```

Zero dependencies — pure stdlib.

```bash
pip install obkit
```

### R

`obkit` is a single package. Modules map to function-prefix groups:
`logger_init()` / `logger_emit()` for logger, `prof_*()` for prof.
This is idiomatic R — there are no submodule namespaces, but the
prefix makes the grouping explicit. Functions that run a block of code
follow the `with_*()` convention (as in withr) with the module name after it:
`with_logger_phase()`.

```r
library(obkit)
logger_init(dir = "/path/to/logs")      # or logger_init(file = "/path/to/events.jsonl")

with_logger_phase("align", {
  reads <- align()
}, attrs = list(reads = reads))   # optional: details for the end event
# or explicitly: logger_emit("align", "start") ... logger_emit("align", "end")
```

One dependency: `jsonlite`.

```r
devtools::install("r/obkit")
```

## Documentation

- [CLI usage](docs/usage-cli.md)
- [Logger usage](docs/usage-logger.md)
- [Prof usage](docs/usage-prof.md)
- [Logger wire format spec](docs/spec-logger.md)

## Repository layout

```
python/obkit/
  logger/      # submodule: init_logger, emit
  prof/        # submodule: (in progress)
r/obkit/
  R/
    logger.R   # logger_init, logger_emit
    prof.R     # prof_* (in progress)
docs/
  spec-logger.md
  usage-logger.md
  usage-prof.md
```
