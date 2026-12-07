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

test_that("cli_param gives a default when the flag is absent", {
  ob <- cli_params(k = "integer",
                   n_iter = cli_param("integer", default = 15),
                   scale = cli_param("numeric", default = 2),
                   method = cli_param("character", default = "fast"))
  args <- cli_parse(ob, character())
  expect_identical(args$n_iter, 15L)
  expect_identical(args$scale, 2)
  expect_identical(args$method, "fast")
  expect_true(is.na(args$k))  # a bare type has no default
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
  expect_error(cli_parse(ob, c("--k", "7")), "--k must be one of: 5, 10")
  # absent and without a default: NA, as for a bare type
  expect_true(is.na(cli_parse(ob, character())$method))
})

test_that("cli_param checks its default and choices", {
  expect_error(cli_param("integer", default = 1.5), "default must be integer")
  expect_error(cli_param("integer", default = "a"), "default must be integer")
  expect_error(cli_param("character", choices = 1:2), "choices must be character")
  expect_error(cli_param("integer", default = c(1, 2)), "single value")
  expect_error(cli_param("integer", default = 3, choices = c(1, 2)),
               "default '3' is not one of the choices: 1, 2")
  expect_error(cli_param("logical", default = TRUE), "is a flag")
  expect_error(cli_param(c("integer", "numeric")), "single string")
})
