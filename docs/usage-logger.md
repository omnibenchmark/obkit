# logger — usage

Structured JSONL lifecycle event logger. Wire format: [spec-logger.md](spec-logger.md).

Two calls cover the full API: initialise once, emit at phase boundaries.

---

## Python

`logger` is a submodule of `obkit`. Zero dependencies (pure stdlib).

### Install

```bash
pip install obkit
```

### API

```python
from obkit.logger import init_logger, emit

init_logger(dir="/path/to/logs")
```

`init_logger(dir=...)` creates the directory if needed and sets the output
file to `<dir>/obkit-events.jsonl`. Must be called before any `emit`.

To write to a file of your choosing instead, such as the path omnibenchmark
passes for an events output (`--output events=PATH`), pass it as `file`:

```python
init_logger(file=args.outputs["events"])
```

Give either `dir` or `file`, by name, not both. Missing directories are created, and
so is the log file (empty), so it exists even if nothing is emitted. A `file`
that is an existing directory is an error.

```python
emit("align", "start")
# … do work …
emit("align", "end")
```

`emit(event, phase, attrs=None)` appends one JSONL record with a UTC
timestamp, PID, and hostname.

| argument | type | notes |
|----------|------|-------|
| `event`  | `str` | caller-supplied phase name, e.g. `"align"` |
| `phase`  | `str` | `"start"` or `"end"` |
| `attrs`  | `dict` | optional extra scalar fields |

Returns `True` on success, `False` on I/O failure (never raises on I/O).
Raises `ValueError` on bad arguments.

### Example

```python
from obkit.logger import init_logger, emit

init_logger(dir="/data/logs/run42")

emit("download", "start")
fetch_data()
emit("download", "end")

emit("align", "start", attrs={"ref": "hg38", "threads": 8})
run_aligner()
emit("align", "end")
```

---

## R

`obkit` is a single package. Logger functions use the `logger_` prefix.
One dependency: `jsonlite`.

### Install

```r
# from source
devtools::install("r/obkit")
```

### API

```r
library(obkit)

logger_init(dir = ...)
```

`logger_init(dir = ...)` creates the directory if needed and configures the
output file to `<dir>/obkit-events.jsonl`. Returns the resolved
path invisibly.

`logger_init(file = ...)` writes to that file instead, such as the path
omnibenchmark passes for an events output (`--output events=PATH`). Give
either `dir` or `file`, by name, not both. Either way the log file is created at
init.

```r
logger_emit(event, phase, attrs = NULL)
```

`logger_emit()` appends one JSONL record. Returns `TRUE` invisibly on
success, `FALSE` on I/O failure (never stops on I/O). Stops on bad
arguments.

| argument | type | notes |
|----------|------|-------|
| `event`  | character(1) | caller-supplied phase name |
| `phase`  | character(1) | `"start"` or `"end"` |
| `attrs`  | named list   | optional extra scalar fields |

### Example

```r
library(obkit)

logger_init(dir = "/data/logs/run42")

logger_emit("download", "start")
fetch_data()
logger_emit("download", "end")

logger_emit("align", "start", attrs = list(ref = "hg38", threads = 8L))
run_aligner()
logger_emit("align", "end")
```
