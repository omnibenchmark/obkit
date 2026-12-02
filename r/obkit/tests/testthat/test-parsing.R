make_schema <- function() {
  path <- tempfile(fileext = ".json")
  writeLines('{"stage": "demo", "args": [
    {"flag": "--name", "type": "string", "help": "Name"},
    {"flag": "--n_comp", "type": "integer"}]}', path)
  path
}

test_that("cli pipeline parses schema args, params and outputs", {
  ob <- cli_schema(make_schema()) |>
    cli_params(dataset_name = "character", scale = "numeric", verbose = "logical") |>
    cli_outputs("a", "b")
  args <- cli_parse(ob, c("--name", "x", "--n_comp", "5",
                          "--dataset_name", "d", "--scale", "1.5", "--verbose",
                          "--output", "a=out/a.tsv", "--output=b=dir/x=y.tsv"))
  expect_equal(args$name, "x")
  expect_equal(args$n_comp, 5L)
  expect_equal(args$dataset_name, "d")
  expect_equal(args$scale, 1.5)
  expect_true(args$verbose)
  expect_equal(args$outputs, list(a = "out/a.tsv", b = "dir/x=y.tsv"))
})

test_that("outputs are empty when none supplied", {
  ob <- cli_schema(make_schema()) |> cli_outputs("a")
  expect_equal(cli_parse(ob, c("--name", "x"))$outputs, list())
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
  argv <- c("--name", "x", "--dataset_name", "d", "--output", "a=out/a.tsv")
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
