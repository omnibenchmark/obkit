# cli: usage

Parses the command line omnibenchmark gives a module. ob (api 0.8) calls an
entrypoint as

```
<entrypoint> --output_dir DIR --name MODULE_ID \
  --output ID=PATH ...        # one per stage output
  [--from-files MANIFEST]     # gather stages only
  --<input_id> PATH ...       # one per stage input
  --<param> VALUE ...         # one parameter combination
```

The module declares what it accepts, in any order, then parses:

| what                    | declared with                                   | notes                        |
| ----------------------- | ----------------------------------------------- | ---------------------------- |
| inputs (files read)     | `schema(path)` **or** `inputs(...)`, never both | required paths               |
| params                  | `params(...)`                                   | always by hand               |
| outputs (files written) | `outputs(...)`                                  | passed as `--output ID=PATH` |

obkit handles the rest without any declaration: it drops `--output_dir` and
`--name` (ob stops passing them at api 0.10), collects `--output`, and reads
`--from-files` (`None` for a module that is not a gather).

The R package provides the same steps as `cli_schema()`, `cli_inputs()`,
`cli_params()`, `cli_outputs()` and `cli_parse()`, with `cli_param(type,
default, choices)` for a param with a default, choices, or both. The rule
is the same in both languages: a param without a default is required, and
`default = NULL` makes it optional.

---

## Python: `obkit.cli`

Standard library only; typed (`py.typed`).

### With a stage schema

```python
from obkit import cli

args = (
    cli.schema("src/common/schema/transform.json")
    .params(k=int, method=str)
    .outputs("result_tsv", "summary_json")
    .parse()
)

args.matrix_h5                  # pathlib.Path, from the schema
args.k                          # int
args.outputs["result_tsv"]      # pathlib.Path
args.from_files                 # None: not a gather
```

### Without a schema

```python
args = (
    cli.inputs("matrix_h5", "labels_tsv")
    .params(offset=int, k=int)
    .outputs("result_tsv", "summary_json")
    .parse()
)
```

### Any order

`schema()`, `inputs()`, `params()` and `outputs()` each start a chain and are
also methods on it; each step adds to the same `Spec` and returns it, and
nothing is parsed until `.parse()`:

```python
args = (
    cli.outputs("result_tsv", "summary_json")
    .params(k=int)
    .schema("src/common/schema/transform.json")
    .parse()
)
```

### A gather

```python
args = cli.inputs("labels_tsv").outputs("summary_tsv").parse()
args.from_files                 # pathlib.Path to the gather manifest
```

### Params

A param's type is one of Python's `str`, `int`, `float` or `bool`. A `bool`
param accepts both forms ob writes: a bare `--scale` (True) and
`--scale False`. A bare type declares a required param; `param()` covers the
rest:

```python
cli.params(
    k=int,                                                  # required
    n_iter=cli.param(int, default=15),                      # 15 when absent
    seed=cli.param(int, default=None),                      # None when absent
    method=cli.param(str, choices=["fast", "exact"]),       # required, one of these
)
```

A type checker (ty, mypy) checks that a default and the choices fit the
declared type.

### The result

`.parse(argv=None)` reads `sys.argv[1:]` by default and returns an
`argparse.Namespace`:

| attribute     | type                                     |
| ------------- | ---------------------------------------- |
| one per input | `pathlib.Path`                           |
| one per param | `str`, `int`, `float`, `bool`, or `None` |
| `outputs`     | `dict[str, Path]`                        |
| `from_files`  | `Path \| None`                           |

`vars(args)` gives everything as a dict.

### Checks

When a step runs, a `SpecError` is raised for:

- `schema()` together with `inputs()`, or a second `schema()` (a stage schema
  already lists every input ob passes);
- a reserved name (`outputs`, `from_files`, `output`, `output_dir`, `name`,
  `help`), which would clash with the result's own attributes or ob's flags;
- a param type other than `str`, `int`, `float` or `bool`;
- a schema entry without a `--flag`.

When parsing, the module exits with status 2 and a usage line (argparse) for:

- a missing input or required param, or an undeclared flag;
- a value of the wrong type or outside `choices`;
- an `--output` id the module did not declare;
- inputs that do not exist (all reported together).

A declared output that ob did not pass gives a warning and is left out of
`args.outputs`.

### Stage schema files

A schema lives in the module repo. `schema()` reads its `args` list: each
entry becomes an input named `dest`, or the flag with leading dashes stripped
and `.`/`-` turned into `_` (`--scores.tsv` becomes `scores_tsv`). `type` is
ignored; `help` shows in `--help`; `--output` and `--from-files` entries are
skipped, and an `--output_dir` or `--name` entry is an error (reserved until
api 0.10).

```json
{
	"stage": "transform",
	"version": "0.1.0",
	"args": [{ "flag": "--matrix_h5", "type": "path", "help": "Input matrix (HDF5)" }]
}
```
