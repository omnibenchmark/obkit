# logger — usage

Structured JSONL lifecycle event logger. Wire format: [spec-logger.md](spec-logger.md).

Initialise once, then mark each step of the work with a start and an end
event.

---

## Python

`logger` is a submodule of `obkit`. Zero dependencies (pure stdlib).

### Install

```bash
pip install obkit
```

### API

```python
from obkit.logger import emit, init_logger, phase

init_logger(dir="/path/to/logs")       # or init_logger(file=...)

with phase("download"):             # a start event, then an end event
    fetch_data()
```

The same two events, written explicitly:

```python
emit("download", "start")
fetch_data()
emit("download", "end")
```

#### `init_logger(dir=...)` / `init_logger(file=...)`

Sets where events go; call it once, before any `phase` or `emit`.
`init_logger(dir=...)` writes to `<dir>/obkit-events.jsonl`. `init_logger(file=...)`
writes to exactly that file, such as the path omnibenchmark passes for an
events output:

```python
init_logger(file=args.outputs["events"])
```

Give either `dir` or `file`, by name, not both. Missing directories are
created, and so is the log file (empty), so it exists even if nothing is emitted. A `file` that
is an existing directory is an error.

#### `phase(event)`

Marks a block as one step: the start event before it, the end event after it.
Phases can be nested.

```python
with phase("cluster"):
    with phase("leiden"):
        run_leiden()
```

The block gets an empty dict it may add to; it goes on the end event as
`attrs` (see below for what belongs there):

```python
with phase("align") as attrs:
    attrs["reads"] = align()
```

The end event is written even if the block raises; its `attrs` then also
carry `"error": true`, and the exception propagates.

#### `emit(event, phase, attrs=None)`

Writes a single event, for steps that do not fit a block: a step that starts
and ends in different places (functions, callbacks), or steps that overlap
rather than nest. Each record has a UTC timestamp, PID and
hostname.

| argument | type | notes |
|----------|------|-------|
| `event`  | `str` | the step's name, e.g. `"align"` |
| `phase`  | `str` | `"start"` or `"end"` |
| `attrs`  | `dict` | optional extra fields on this event (see below) |

Returns `True` on success, `False` on I/O failure (never raises on I/O).
Raises `ValueError` on bad arguments.

`attrs` are written as the record's `"attrs"` object; the spec prefers scalar
values (strings, numbers, booleans):

```python
emit("align", "end", attrs={"reads": 12345})
```

```json
{"ts":"…","event":"align","phase":"end","pid":4021,"host":"node7","attrs":{"reads":12345}}
```

### Events record timing, outputs record results

The events say which step ran, when it started and ended, and whether it
failed. What a step produced or found out (the resolution a search settled on,
the number of clustering runs, the cells left after filtering) belongs in the
module's own outputs, next to its other results. Parameters and configuration
are recorded by omnibenchmark in each run's lineage. So we recommend `attrs`
only for details that belong to the event itself and have no better home.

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
with_logger_phase(event, expr, attrs = NULL)
```

`with_logger_phase()` marks a block of code as one step: it emits the start event,
runs `expr` (in the caller's environment), then emits the end event, and
returns `expr`'s value invisibly. `attrs`, a named list of details for the end
event, is evaluated only after `expr` has run, so it can refer to variables
the block created. The end event is written even if `expr` fails; it then
carries whatever `attrs` could be evaluated plus `error = TRUE`, and the error
propagates. Phases can be nested.

```r
logger_emit(event, phase, attrs = NULL)
```

`logger_emit()` writes a single event, for steps that do not fit a block.
It appends one JSONL record. Returns `TRUE` invisibly on
success, `FALSE` on I/O failure (never stops on I/O). Stops on bad
arguments.

| argument | type | notes |
|----------|------|-------|
| `event`  | character(1) | the step's name, e.g. `"align"` |
| `phase`  | character(1) | `"start"` or `"end"` |
| `attrs`  | named list   | optional extra fields on this event, written as the record's `"attrs"` object |

### Example

```r
library(obkit)

logger_init(dir = "/data/logs/run42")    # or logger_init(file = ...)

with_logger_phase("download", {
  fetch_data()
})

with_logger_phase("align", {
  reads <- align()
}, attrs = list(reads = reads))

# the same two events for download, written explicitly
logger_emit("download", "start")
fetch_data()
logger_emit("download", "end")
```
