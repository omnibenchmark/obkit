make_schema <- function() {
  path <- tempfile(fileext = ".json")
  writeLines('{"stage": "demo", "args": [
    {"flag": "--label", "type": "string", "help": "Label"},
    {"flag": "--n_comp", "type": "integer"}]}', path)
  path
}

test_that("cli pipeline parses schema args, params and outputs", {
  ob <- cli_schema(make_schema()) |>
    cli_params(dataset_name = "character", scale = "numeric", verbose = "logical") |>
    cli_outputs("a", "b")
  args <- cli_parse(ob, c("--label", "x", "--n_comp", "5",
                          "--dataset_name", "d", "--scale", "1.5", "--verbose",
                          "--output", "a=out/a.tsv", "--output=b=dir/x=y.tsv"))
  expect_equal(args$label, "x")
  expect_equal(args$n_comp, 5L)
  expect_equal(args$dataset_name, "d")
  expect_equal(args$scale, 1.5)
  expect_true(args$verbose)
  expect_equal(args$outputs, list(a = "out/a.tsv", b = "dir/x=y.tsv"))
})

test_that("outputs are empty when none supplied", {
  ob <- cli_schema(make_schema()) |> cli_outputs("a")
  expect_equal(cli_parse(ob, c("--label", "x", "--n_comp", "5"))$outputs, list())
})

test_that("errors are informative", {
  expect_error(cli_schema("nope.json"), "schema not found")
  ob <- cli_schema(make_schema()) |> cli_outputs("a")
  expect_error(cli_parse(ob, c("--output", "zzz=p")), "unknown output 'zzz'")
  expect_error(cli_parse(ob, c("--output", "bad")), "ID=PATH")
  expect_error(cli_params(ob, "character"), "must be named")
  expect_error(cli_schema(ob, "a", "b"), "single schema path")
  expect_error(cli_parse(list()), "expected an object")
})

test_that("steps can be chained in any order", {
  argv <- c("--label", "x", "--n_comp", "5", "--dataset_name", "d",
            "--output", "a=out/a.tsv")
  expected <- cli_schema(make_schema()) |>
    cli_params(dataset_name = "character") |>
    cli_outputs("a") |>
    cli_parse(argv)
  s <- make_schema()
  orders <- list(
    cli_outputs("a") |> cli_params(dataset_name = "character") |> cli_schema(s),
    cli_params(dataset_name = "character") |> cli_outputs("a") |> cli_schema(s),
    cli_params(dataset_name = "character") |> cli_schema(s) |> cli_outputs("a")
  )
  # Element order follows declaration order, so compare by name
  for (ob in orders) {
    got <- cli_parse(ob, argv)
    keep <- setdiff(names(expected), "")
    expect_setequal(setdiff(names(got), ""), keep)
    expect_equal(got[keep], expected[keep])
  }
})

test_that("cli_param gives a default when the flag is absent", {
  ob <- cli_params(n_iter = cli_param("integer", default = 15),
                   scale = cli_param("numeric", default = 2),
                   method = cli_param("character", default = "fast"))
  args <- cli_parse(ob, character())
  expect_identical(args$n_iter, 15L)
  expect_identical(args$scale, 2)
  expect_identical(args$method, "fast")
  args <- cli_parse(ob, c("--n_iter", "3", "--method", "exact"))
  expect_identical(args$n_iter, 3L)
  expect_identical(args$method, "exact")
})

test_that("cli_param limits a param to its choices", {
  ob <- cli_params(method = cli_param("character", choices = c("fast", "exact")),
                   k = cli_param("integer", default = 5, choices = c(5, 10)))
  args <- cli_parse(ob, c("--method", "exact"))
  expect_identical(args$method, "exact")
  expect_identical(args$k, 5L)
  expect_error(cli_parse(ob, c("--method", "slow")),
               "--method must be one of: fast, exact; got 'slow'")
  expect_error(cli_parse(ob, c("--method", "exact", "--k", "7")),
               "--k must be one of: 5, 10")
  # without a default, a param with choices is required
  expect_error(cli_parse(ob, character()), "required: --method")
})

test_that("a param without a default is required, as in Python", {
  ob <- cli_schema(make_schema()) |>
    cli_params(k = "integer",
               method = cli_param("character"),
               seed = cli_param("integer", default = NULL),
               verbose = "logical")
  # all missing ones are reported together, a logical one included
  expect_error(cli_parse(ob, c("--label", "x")),
               "the following arguments are required: --n_comp, --k, --method, --verbose")
  args <- cli_parse(ob, c("--label", "x", "--n_comp", "5", "--k", "3",
                          "--method", "m", "--verbose", "False"))
  expect_identical(args$k, 3L)
  expect_false(args$verbose)
  # default = NULL: optional, NULL when absent
  expect_true("seed" %in% names(args))
  expect_null(args$seed)
  args <- cli_parse(ob, c("--label", "x", "--n_comp", "5", "--k", "3",
                          "--method", "m", "--verbose", "--seed", "42"))
  expect_identical(args$seed, 42L)
})

test_that("a logical param takes both forms ob writes", {
  ob <- cli_params(verbose = "logical", k = "integer") |> cli_outputs("a")
  # true: a bare flag, last or followed by another option
  expect_true(cli_parse(ob, c("--k", "1", "--verbose"))$verbose)
  expect_true(cli_parse(ob, c("--verbose", "--k", "1"))$verbose)
  expect_true(cli_parse(ob, c("--k", "1", "--verbose", "--output", "a=p"))$verbose)
  # false: --flag False; any spelling as.logical() reads
  expect_false(cli_parse(ob, c("--verbose", "False", "--k", "1"))$verbose)
  expect_false(cli_parse(ob, c("--verbose", "false", "--k", "1"))$verbose)
  expect_true(cli_parse(ob, c("--verbose", "TRUE", "--k", "1"))$verbose)
  expect_error(cli_parse(ob, c("--verbose", "maybe", "--k", "1")),
               "--verbose: invalid logical value")
})

test_that("a logical param can have a default", {
  ob <- cli_params(verbose = cli_param("logical", default = FALSE),
                   strict = cli_param("logical", default = TRUE),
                   dry = cli_param("logical", default = NULL))
  args <- cli_parse(ob, character())
  expect_false(args$verbose)
  expect_true(args$strict)
  expect_null(args$dry)
  args <- cli_parse(ob, c("--verbose", "--strict", "False", "--dry"))
  expect_true(args$verbose)
  expect_false(args$strict)
  expect_true(args$dry)
})

test_that("from_files is ob's gather manifest, NULL outside a gather", {
  ob <- cli_params(k = "integer")
  args <- cli_parse(ob, c("--k", "1"))
  expect_true("from_files" %in% names(args))
  expect_null(args$from_files)
  expect_equal(cli_parse(ob, c("--from-files", "m.json", "--k", "1"))$from_files,
               "m.json")
  expect_equal(cli_parse(ob, c("--k", "1", "--from-files=m.json"))$from_files,
               "m.json")
  expect_error(cli_parse(ob, c("--k", "1", "--from-files")), "wants a path")
})

test_that("cli_param checks its default and choices", {
  expect_error(cli_param("integer", default = 1.5), "default must be integer")
  expect_error(cli_param("integer", default = Inf), "default must be integer")
  expect_error(cli_param("integer", default = 2^31), "default must be integer")
  expect_error(cli_param("numeric", default = NaN), "default must be numeric")
  expect_error(cli_param("integer", default = "a"), "default must be integer")
  expect_error(cli_param("character", choices = 1:2), "choices must be character")
  expect_error(cli_param("integer", default = c(1, 2)), "single value")
  expect_error(cli_param("integer", default = 3, choices = c(1, 2)),
               "default '3' is not one of the choices: 1, 2")
  expect_error(cli_param("logical", default = "yes"), "default must be logical")
  expect_error(cli_param(c("integer", "numeric")), "single string")
})

test_that("ob's --name and --output_dir are skipped and cannot be declared", {
  ob <- cli_params(k = "integer")
  args <- cli_parse(ob, c("--output_dir", "out/x", "--name", "m", "--k", "1",
                          "--name=m"))
  expect_identical(args$k, 1L)
  expect_false(any(c("name", "output_dir") %in% names(args)))
  # ob passes them until api 0.10, so a module cannot declare them yet
  expect_error(cli_params(name = "character"),
               "cli_params\\(\\): 'name' is reserved by obkit")
  expect_error(cli_params(output_dir = cli_param("character", default = NULL)),
               "'output_dir' is reserved")
  path <- tempfile(fileext = ".json")
  writeLines('{"args": [{"flag": "--name", "type": "string"}]}', path)
  expect_error(cli_schema(path), "cli_schema\\(\\): 'name' is reserved by obkit")
})

test_that("schema entries for --output and --from-files are skipped", {
  path <- tempfile(fileext = ".json")
  writeLines('{"stage": "GATHER", "args": [
    {"flag": "--from-files", "type": "path"},
    {"flag": "--output", "type": "string"},
    {"flag": "--truth_tsv", "type": "path"}]}', path)
  ob <- cli_schema(path) |> cli_outputs("table_tsv")
  args <- cli_parse(ob, c("--output_dir", "d", "--name", "m",
                          "--from-files", "m.json", "--truth_tsv", "t.tsv",
                          "--output", "table_tsv=o.tsv"))
  expect_equal(args$from_files, "m.json")
  expect_equal(args$truth_tsv, "t.tsv")
  expect_equal(args$outputs, list(table_tsv = "o.tsv"))
  expect_false(any(c("name", "output_dir", "output") %in% names(args)))
  # none of them is a required arg; the stage's own input still is
  expect_null(cli_parse(ob, c("--truth_tsv", "t.tsv"))$from_files)
  expect_error(cli_parse(ob, c("--from-files", "m.json")),
               "arguments are required: --truth_tsv$")
})
