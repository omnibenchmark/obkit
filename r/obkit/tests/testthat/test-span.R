read_span_events <- function(log_file) {
  lapply(readLines(log_file, warn = FALSE), jsonlite::fromJSON,
         simplifyVector = FALSE)
}

fresh_log <- function(name) {
  d <- file.path(tempdir(), paste0(name, "-", as.integer(Sys.time())))
  logger_init(file = file.path(d, "events.jsonl"))
}

test_that("logger_span writes a start and an end event and returns the value", {
  log_file <- fresh_log("ob-span")
  value <- logger_span("pca", {
    x <- 41
    x + 1
  })
  expect_equal(value, 42)
  expect_equal(x, 41)  # the block runs in the caller's environment
  ev <- read_span_events(log_file)
  expect_equal(vapply(ev, `[[`, "", "event"), c("pca", "pca"))
  expect_equal(vapply(ev, `[[`, "", "phase"), c("start", "end"))
  expect_null(ev[[2]]$attrs)
})

test_that("attrs are evaluated after the block and go on the end event", {
  log_file <- fresh_log("ob-span-attrs")
  logger_span("align", {
    reads <- 12345
  }, attrs = list(reads = reads))
  ev <- read_span_events(log_file)
  expect_null(ev[[1]]$attrs)
  expect_equal(ev[[2]]$attrs, list(reads = 12345))
})

test_that("logger_span nests, each span with its own attrs", {
  log_file <- fresh_log("ob-span-nest")
  logger_span("cluster", {
    logger_span("leiden", runs <- 7, attrs = list(num_runs = runs))
  }, attrs = list(done = TRUE))
  ev <- read_span_events(log_file)
  expect_equal(vapply(ev, function(e) paste(e$event, e$phase), ""),
               c("cluster start", "leiden start", "leiden end", "cluster end"))
  expect_equal(ev[[3]]$attrs, list(num_runs = 7))
  expect_equal(ev[[4]]$attrs, list(done = TRUE))
})

test_that("a failed step is marked, keeps the attrs it can, and re-signals", {
  log_file <- fresh_log("ob-span-err")
  expect_error(logger_span("load", {
    n_cells <- 10
    stop("boom")
  }, attrs = list(n_cells = n_cells)), "boom")
  end <- read_span_events(log_file)[[2]]
  expect_equal(end$phase, "end")
  expect_equal(end$attrs, list(n_cells = 10, error = TRUE))
})

test_that("attrs that cannot be evaluated after a failure leave only error", {
  log_file <- fresh_log("ob-span-err2")
  expect_error(logger_span("load", {
    stop("boom")
    never_set <- 1
  }, attrs = list(n = never_set)), "boom")
  expect_equal(read_span_events(log_file)[[2]]$attrs, list(error = TRUE))
})
