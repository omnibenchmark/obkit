# parse: usage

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
`cli_params()`, `cli_outputs()` and `cli_parse()`.

---

## Python: `obkit.parse`

Standard library only; typed (`py.typed`).

### With a stage schema

```python
from obkit import parse

args = (
    parse.schema("src/common/schema/transform.json")
    .params(k="integer", method="character")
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
    parse.inputs("matrix_h5", "labels_tsv")
    .params(offset="integer", k="integer")
    .outputs("result_tsv", "summary_json")
    .parse()
)
```

### Any order

`schema()`, `inputs()`, `params()` and `outputs()` each start a chain and are
also methods on it; every step returns a new, immutable `Spec`, and nothing is
parsed until `.parse()`:

```python
args = (
    parse.outputs("result_tsv", "summary_json")
    .params(k="integer")
    .schema("src/common/schema/transform.json")
    .parse()
)
```

### A gather

```python
args = parse.inputs("labels_tsv").outputs("summary_tsv").parse()
args.from_files                 # pathlib.Path to the gather manifest
```

### Params

Types use R's names, with aliases, in both languages
([spec/types.json](../spec/types.json)):

| type          | aliases                | Python value |
| ------------- | ---------------------- | ------------ |
| `"character"` | `"string"`             | `str`        |
| `"integer"`   |                        | `int`        |
| `"numeric"`   | `"number"`, `"double"` | `float`      |
| `"logical"`   | `"boolean"`            | `bool`       |

A logical param accepts both forms ob writes: a bare `--scale` (True) and
`--scale False`. A bare type string declares a required param; `param()`
covers the rest:

```python
parse.params(
    k="integer",                                              # required
    n_iter=parse.param("integer", default=15),                # 15 when absent
    seed=parse.param("integer", required=False),              # None when absent
    method=parse.param("character", default="fast", choices=["fast", "exact"]),
)
```

### The result

`.parse(argv=None)` reads `sys.argv[1:]` by default and returns a read-only
`Args`:

| attribute     | type                                     |
| ------------- | ---------------------------------------- |
| one per input | `pathlib.Path`                           |
| one per param | `str`, `int`, `float`, `bool`, or `None` |
| `outputs`     | `Mapping[str, Path]`                     |
| `from_files`  | `Path \| None`                           |

`iter(args)` gives the input and param names; `args.as_dict()` gives
everything as a dict.

### Checks

When a step runs, a `SpecError` is raised for:

- `schema()` together with `inputs()`, or a second `schema()`;
- a name declared twice, or one that is not a plain identifier;
- a reserved name (`outputs`, `from_files`, `output`, `output_dir`, `name`,
  `help`);
- an unknown type name (also a type error for mypy, since the names are a
  `Literal`);
- a bad `param()`: a default of the wrong type or outside `choices`, or a
  required param with a default.

When parsing, the module exits with status 2 and a usage line for:

- a missing input or required param, or an undeclared flag;
- a value of the wrong type or outside `choices`;
- an `--output` id the module did not declare, or given twice;
- an input that does not exist, a `--from-files` that is not a file, or an
  output whose directory does not exist (all reported together);
- a list or string value the shell split into words (with a hint: ob passes
  values unquoted).

A declared output that ob did not pass raises a `MissingOutputWarning` and is
left out of `args.outputs`.

### Stage schema files

A schema lives in the module repo. `schema()` reads its `args` list: each
entry becomes an input named `dest`, or the flag with leading dashes stripped
and `.`/`-` turned into `_` (`--scores.tsv` becomes `scores_tsv`). `type` is
ignored; `help` shows in `--help`; `--output_dir`, `--name` and
`--from-files` entries are skipped.

```json
{
	"stage": "transform",
	"version": "0.1.0",
	"args": [{ "flag": "--matrix_h5", "type": "path", "help": "Input matrix (HDF5)" }]
}
```
