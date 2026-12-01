import json
import subprocess
import sys
import warnings
from pathlib import Path
from typing import get_args

import pytest

from obkit import parse
from obkit.parse import Args, MissingOutputWarning, Param, Spec, SpecError
from obkit.parse._types import CANONICAL, CONVERTERS, Canonical

SCHEMAS = Path(__file__).parent / "fixtures" / "schemas"
REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def run(tmp_path):
    """A module run as ob sets it up: input files that exist, an output directory."""
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    matrix = inputs / "matrix.h5"
    matrix.write_text("")
    labels = inputs / "labels.tsv"
    labels.write_text("")
    out = tmp_path / "out"
    out.mkdir()
    return {"tmp": tmp_path, "out": out, "matrix": matrix, "labels": labels}


def ob_argv(run, *extra):
    """The command line ob passes to the module declared by `module_spec()`."""
    out = run["out"]
    return [
        "--output_dir", str(out),
        "--name", "method_a",
        "--output", f"result_tsv={out}/result.tsv",
        "--output", f"summary_json={out}/summary.json",
        "--matrix_h5", str(run["matrix"]),
        "--labels_tsv", str(run["labels"]),
        "--offset", "-2",
        "--k", "20",
        *extra,
    ]  # fmt: skip


def module_spec():
    return (
        parse.inputs("matrix_h5", "labels_tsv")
        .params(offset="integer", k="integer")
        .outputs("result_tsv", "summary_json")
    )


def replace_output(argv, out_id, value):
    """`argv` with the `--output out_id=...` pair set to `out_id=value`."""
    i = next(j for j, t in enumerate(argv) if t.startswith(f"{out_id}="))
    return [*argv[:i], f"{out_id}={value}", *argv[i + 1 :]]


def replace_value(argv, flag, value):
    i = argv.index(flag)
    return [*argv[: i + 1], value, *argv[i + 2 :]]


# --- the result ------------------------------------------------------------


def test_parse_without_schema(run):
    args = module_spec().parse(ob_argv(run))
    assert isinstance(args, Args)
    assert args.matrix_h5 == run["matrix"]
    assert isinstance(args.matrix_h5, Path)
    assert args.offset == -2
    assert args.k == 20
    assert args.outputs == {
        "result_tsv": run["out"] / "result.tsv",
        "summary_json": run["out"] / "summary.json",
    }
    assert args.from_files is None
    assert list(args) == ["matrix_h5", "labels_tsv", "offset", "k"]


def test_args_is_read_only(run):
    args = module_spec().parse(ob_argv(run))
    with pytest.raises(AttributeError):
        args.k = 3
    with pytest.raises(TypeError):
        args.outputs["x"] = Path("y")  # type: ignore[index]
    with pytest.raises(AttributeError, match="no input or param named 'nope'"):
        _ = args.nope


def test_as_dict_and_repr(run):
    args = module_spec().parse(ob_argv(run))
    d = args.as_dict()
    assert d["k"] == 20
    assert d["from_files"] is None
    assert set(d["outputs"]) == {"result_tsv", "summary_json"}
    assert repr(args).startswith("Args(matrix_h5=")


def test_steps_in_any_order_give_the_same_result(run):
    argv = ob_argv(run)
    a = module_spec().parse(argv)
    b = (
        parse.outputs("result_tsv", "summary_json")
        .params(k="integer")
        .inputs("matrix_h5", "labels_tsv")
        .params(offset="integer")
        .parse(argv)
    )
    assert a.as_dict() == {k: b.as_dict()[k] for k in a.as_dict()}


def test_spec_is_immutable():
    s = parse.params(k="integer")
    s2 = s.outputs("result_tsv")
    assert s.declared_outputs == ()
    assert s2.declared_outputs == ("result_tsv",)


# --- schema ----------------------------------------------------------------


def test_schema_inputs(run):
    out = run["out"]
    args = (
        parse.schema(SCHEMAS / "transform.json")
        .params(k="integer")
        .outputs("result_tsv")
        .parse(
            [
                "--matrix_h5", str(run["matrix"]),
                "--k", "30",
                "--output", f"result_tsv={out}/result.tsv",
            ]
        )
    )  # fmt: skip
    assert args.matrix_h5 == run["matrix"]
    assert args.k == 30


def test_schema_dest_and_flag_names(run):
    args = parse.schema(SCHEMAS / "dotted.json").parse(
        ["--scores.tsv", str(run["matrix"]), "--labels.tsv", str(run["labels"])]
    )
    assert args.scores == run["matrix"]  # from "dest"
    assert args.labels_tsv == run["labels"]  # from the flag


def test_schema_skips_ob_entries_and_ignores_type(tmp_path):
    # --output_dir and --name are obkit's own
    assert parse.schema(SCHEMAS / "reserved.json").declared_inputs == ()
    # --from-files is always read, so not an input
    sch = parse.schema(SCHEMAS / "gather.json")
    assert [i.name for i in sch.declared_inputs] == ["labels_tsv"]

    p = tmp_path / "typed.json"
    p.write_text(json.dumps({"args": [{"flag": "--n", "type": "integer"}]}))
    assert [i.name for i in parse.schema(p).declared_inputs] == ["n"]  # still an input


def test_schema_help_and_stage_reach_help(capsys):
    with pytest.raises(SystemExit):
        parse.schema(SCHEMAS / "transform.json").outputs("result_tsv").parse(["--help"])
    out = " ".join(capsys.readouterr().out.split())  # argparse wraps lines
    assert "stage transform" in out
    assert "Input matrix (HDF5)" in out
    assert "outputs: result_tsv" in out
    assert "--output_dir" not in out
    assert "--name" not in out


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "file not found"),
        ("{not json", "cannot read"),
        ('["a"]', 'expected an object with an "args" list'),
        ('{"args": [{"type": "path"}]}', 'needs a "flag"'),
        ('{"args": [{"flag": "x"}]}', 'needs a "flag"'),
        ('{"args": [{"flag": "--x", "dest": 3}]}', "must be strings"),
    ],
)
def test_bad_schema_files(tmp_path, content, message):
    p = tmp_path / "s.json"
    if content is not None:
        p.write_text(content)
    with pytest.raises(SpecError, match=message):
        parse.schema(p)


# --- declaration errors ----------------------------------------------------


def test_schema_and_inputs_are_exclusive():
    with pytest.raises(SpecError, match="not both"):
        parse.schema(SCHEMAS / "transform.json").inputs("extra_tsv")
    with pytest.raises(SpecError, match="not both"):
        parse.inputs("extra_tsv").schema(SCHEMAS / "transform.json")
    with pytest.raises(SpecError, match="only one schema"):
        parse.schema(SCHEMAS / "transform.json").schema(SCHEMAS / "other.json")


def test_inputs_by_hand_can_repeat():
    s = parse.inputs("a").inputs("b")
    assert [i.name for i in s.declared_inputs] == ["a", "b"]


@pytest.mark.parametrize(
    "name", ["outputs", "from_files", "output", "output_dir", "name", "help"]
)
def test_reserved_names(name):
    with pytest.raises(SpecError, match="reserved"):
        parse.inputs(name)
    with pytest.raises(SpecError, match="reserved"):
        parse.params(**{name: "integer"})


def test_duplicate_names():
    with pytest.raises(SpecError, match="more than once"):
        parse.inputs("a").params(a="integer")
    with pytest.raises(SpecError, match="more than once"):
        parse.params(a="integer").params(a="numeric")
    with pytest.raises(SpecError, match="more than once"):
        parse.outputs("x").outputs("x")
    with pytest.raises(SpecError, match="more than once"):
        parse.inputs("a", "a")


def test_bad_names_and_empty_steps():
    with pytest.raises(SpecError, match="not a valid name"):
        parse.inputs("bad-name")
    with pytest.raises(SpecError, match="not a valid output id"):
        parse.outputs("a=b")
    for step in (parse.inputs, parse.outputs):
        with pytest.raises(SpecError, match="at least one"):
            step()
    with pytest.raises(SpecError, match="at least one"):
        parse.params()


def test_unknown_type_name():
    with pytest.raises(SpecError, match="unknown type 'interger'"):
        parse.params(k="interger")  # type: ignore[arg-type]
    with pytest.raises(SpecError, match="unknown type"):
        parse.param("path")  # type: ignore[arg-type]


# --- types -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("type_name", "raw", "value"),
    [
        ("character", "a b", "a b"),
        ("string", "x", "x"),
        ("integer", "-4", -4),
        ("numeric", "-0.5", -0.5),
        ("number", "2", 2.0),
        ("double", "1e-3", 0.001),
        ("logical", "False", False),
        ("boolean", "true", True),
    ],
)
def test_type_names_and_aliases(type_name, raw, value):
    args = parse.params(v=type_name).parse(["--v", raw])
    assert args.v == value
    assert type(args.v) is type(value)


@pytest.mark.parametrize(
    ("type_name", "raw", "message"),
    [
        ("integer", "2.5", "invalid integer value: '2.5'"),
        ("integer", "abc", "invalid integer value"),
        ("numeric", "abc", "invalid numeric value"),
        ("logical", "maybe", "expected a logical"),
    ],
)
def test_bad_values(capsys, type_name, raw, message):
    with pytest.raises(SystemExit) as e:
        parse.params(v=type_name).parse(["--v", raw])
    assert e.value.code == 2
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    ("argv", "expected"),
    [(["--scale"], True), (["--scale", "False"], False), (["--scale=true"], True)],
)
def test_logical_forms(argv, expected):
    assert parse.params(scale="logical").parse(argv).scale is expected


def test_logical_bare_then_next_flag():
    args = parse.params(scale="logical", k="integer").parse(["--scale", "--k", "1"])
    assert args.scale is True
    assert args.k == 1


def test_every_type_has_a_converter():
    """A type added to spec/types.json needs a converter in _types.py."""
    assert set(CONVERTERS) == set(get_args(Canonical))


def test_generated_types_are_current():
    """python/obkit/parse/_types_gen.py matches spec/types.json (repo checkout only)."""
    script = REPO / "spec" / "generate.py"
    if not script.is_file():
        pytest.skip("spec/generate.py not found: not running from a repo checkout")
    result = subprocess.run(
        [sys.executable, str(script), "--check"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_types_match_the_shared_table():
    """spec/types.json is the reference for both packages. It sits outside the
    Python package, so this runs only in a repo checkout (CI), not from an sdist."""
    path = REPO / "spec" / "types.json"
    if not path.is_file():
        pytest.skip("spec/types.json not found: not running from a repo checkout")
    shared = json.loads(path.read_text())["types"]
    expected = {name: name for name in shared}
    for name, entry in shared.items():
        expected.update({alias: name for alias in entry["aliases"]})
    assert expected == CANONICAL
    samples = {"character": "x", "integer": "1", "numeric": "1", "logical": "true"}
    converted = {name: CONVERTERS[name](raw) for name, raw in samples.items()}
    assert {n: type(v).__name__ for n, v in converted.items()} == {
        n: e["python"] for n, e in shared.items()
    }


# --- params: required, default, optional, choices --------------------------


def test_param_forms():
    s = parse.params(
        k="integer",
        n_iter=parse.param("integer", default=15),
        seed=parse.param("integer", required=False),
        alpha=parse.param("numeric", default=None),
        method=parse.param("character", default="fast", choices=["fast", "exact"]),
    )
    args = s.parse(["--k", "3"])
    assert args.as_dict() == {
        "k": 3,
        "n_iter": 15,
        "seed": None,
        "alpha": None,
        "method": "fast",
        "outputs": {},
        "from_files": None,
    }
    args = s.parse(["--k", "3", "--n_iter", "30", "--seed", "1", "--method", "exact"])
    assert (args.n_iter, args.seed, args.method) == (30, 1, "exact")


def test_missing_required_param(capsys):
    with pytest.raises(SystemExit):
        parse.params(k="integer", n_iter="integer").parse(["--n_iter", "1"])
    assert "required: --k" in capsys.readouterr().err


def test_value_outside_choices(capsys):
    s = parse.params(method=parse.param("character", choices=["fast"]))
    with pytest.raises(SystemExit):
        s.parse(["--method", "exact"])
    assert "invalid choice: 'exact'" in capsys.readouterr().err


def test_numeric_default_and_choices_are_floats():
    p = parse.param("numeric", default=1, choices=[1, 2.5])
    assert p == Param(type="numeric", required=False, default=1.0, choices=(1.0, 2.5))
    assert parse.params(r=p).parse(["--r", "2.5"]).r == 2.5


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"default": 1, "required": True}, "cannot have a default"),
        ({"default": None, "required": True}, "default=None makes a param optional"),
        ({"default": "x"}, "is not a integer value"),
        ({"default": True}, "is not a integer value"),
        ({"choices": []}, "non-empty"),
        ({"choices": "abc"}, "non-empty"),
        ({"choices": [1, "a"]}, "choice 'a' is not a integer value"),
        ({"default": 3, "choices": [1, 2]}, "not one of the choices"),
    ],
)
def test_bad_param(kwargs, message):
    with pytest.raises(SpecError, match=message):
        parse.param("integer", **kwargs)


# --- ob's flags ------------------------------------------------------------


def test_reserved_flags_are_dropped(run):
    args = module_spec().parse(ob_argv(run))
    assert "output_dir" not in args.as_dict()
    assert "name" not in args.as_dict()


def test_from_files(run):
    manifest = run["tmp"] / "lineage.json"
    manifest.write_text("{}")
    args = module_spec().parse(ob_argv(run, "--from-files", str(manifest)))
    assert args.from_files == manifest


def test_unknown_output(capsys, run):
    with pytest.raises(SystemExit):
        module_spec().parse(ob_argv(run, "--output", f"extra={run['out']}/x"))
    assert "does not declare: extra" in capsys.readouterr().err


def test_duplicate_output(capsys, run):
    with pytest.raises(SystemExit):
        module_spec().parse(ob_argv(run, "--output", f"result_tsv={run['out']}/y"))
    assert "result_tsv given more than once" in capsys.readouterr().err


@pytest.mark.parametrize("bad", ["result_tsv", "=/p", "result_tsv="])
def test_malformed_output(capsys, run, bad):
    with pytest.raises(SystemExit):
        module_spec().parse(ob_argv(run, "--output", bad))
    assert "expected ID=PATH" in capsys.readouterr().err


def test_missing_output_warns(run):
    spec = module_spec().outputs("log_txt")
    with pytest.warns(MissingOutputWarning, match="not passed by --output: log_txt"):
        args = spec.parse(ob_argv(run))
    assert "log_txt" not in args.outputs


def test_no_warning_when_all_outputs_passed(run):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        module_spec().parse(ob_argv(run))


def test_missing_input(capsys, run):
    argv = ob_argv(run)
    i = argv.index("--matrix_h5")
    del argv[i : i + 2]
    with pytest.raises(SystemExit):
        module_spec().parse(argv)
    assert "required: --matrix_h5" in capsys.readouterr().err


def test_unknown_flag(capsys, run):
    with pytest.raises(SystemExit):
        module_spec().parse(ob_argv(run, "--n_iter", "15"))
    assert "unrecognized arguments: --n_iter 15" in capsys.readouterr().err


def test_no_prefix_matching(capsys, run):
    with pytest.raises(SystemExit):
        module_spec().parse(ob_argv(run, "--off", "3"))
    assert "unrecognized arguments: --off" in capsys.readouterr().err


def test_split_list_hint(capsys):
    with pytest.raises(SystemExit):
        parse.params(ks="character").parse(["--ks", "[1,", "2]"])
    assert "list value the shell split" in capsys.readouterr().err


def test_split_string_hint(capsys):
    with pytest.raises(SystemExit):
        parse.params(label="character").parse(["--label", "two", "words"])
    assert "arrives as several words" in capsys.readouterr().err


# --- path checks -----------------------------------------------------------


def test_input_must_exist(capsys, run):
    argv = replace_value(ob_argv(run), "--matrix_h5", str(run["tmp"] / "missing.h5"))
    with pytest.raises(SystemExit):
        module_spec().parse(argv)
    assert "input --matrix_h5:" in capsys.readouterr().err


def test_input_may_be_a_directory(run):
    argv = replace_value(ob_argv(run), "--matrix_h5", str(run["tmp"]))
    assert module_spec().parse(argv).matrix_h5 == run["tmp"]


def test_from_files_must_be_a_file(capsys, run):
    with pytest.raises(SystemExit):
        module_spec().parse(ob_argv(run, "--from-files", str(run["tmp"])))
    assert "--from-files:" in capsys.readouterr().err


def test_output_directory_must_exist(capsys, run):
    argv = replace_output(ob_argv(run), "result_tsv", run["tmp"] / "nowhere" / "r.tsv")
    with pytest.raises(SystemExit):
        module_spec().parse(argv)
    assert "output result_tsv: directory" in capsys.readouterr().err


def test_output_cannot_be_a_directory(capsys, run):
    argv = replace_output(ob_argv(run), "result_tsv", run["out"])
    with pytest.raises(SystemExit):
        module_spec().parse(argv)
    assert "is a directory" in capsys.readouterr().err


def test_path_problems_are_reported_together(capsys, run):
    argv = replace_value(ob_argv(run), "--matrix_h5", str(run["tmp"] / "a"))
    argv = replace_value(argv, "--labels_tsv", str(run["tmp"] / "b"))
    with pytest.raises(SystemExit):
        module_spec().parse(argv)
    err = capsys.readouterr().err
    assert "--matrix_h5" in err and "--labels_tsv" in err


# --- typing surface --------------------------------------------------------


def test_module_functions_start_a_spec():
    for spec in (
        parse.schema(SCHEMAS / "transform.json"),
        parse.inputs("a"),
        parse.params(a="integer"),
        parse.outputs("a"),
    ):
        assert isinstance(spec, Spec)
