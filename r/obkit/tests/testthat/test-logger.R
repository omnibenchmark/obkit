read_events <- function(log_file) {
  lines <- readLines(log_file, warn = FALSE)
  lapply(lines, jsonlite::fromJSON, simplifyVector = FALSE)
}

test_that("logger_init creates missing directory and returns log path", {
  d <- file.path(tempdir(), paste0("ob-init-", as.integer(Sys.time())))
  on.exit(unlink(d, recursive = TRUE), add = TRUE)
  expect_false(dir.exists(d))
  p <- logger_init(dir = d)
  expect_true(dir.exists(d))
  expect_equal(basename(p), "obkit-events.jsonl")
})

test_that("logger_init(file =) writes to that file", {
  d <- file.path(tempdir(), paste0("ob-file-", as.integer(Sys.time())))
  on.exit(unlink(d, recursive = TRUE), add = TRUE)
  f <- file.path(d, "sub", "events.jsonl")
  p <- logger_init(file = f)
  expect_equal(basename(p), "events.jsonl")
  expect_true(file.exists(f))  # created at init, before any event
  logger_emit("align", "start")
  expect_length(read_events(f), 1)
})

test_that("logger_init creates the log and keeps existing events", {
  d <- file.path(tempdir(), paste0("ob-keep-", as.integer(Sys.time())))
  on.exit(unlink(d, recursive = TRUE), add = TRUE)
  p <- logger_init(dir = d)
  expect_true(file.exists(p))
  expect_length(readLines(p), 0)
  logger_emit("align", "start")
  logger_init(dir = d)  # again: appends, does not empty the log
  expect_length(read_events(p), 1)
})

test_that("logger_init(file =) rejects a directory and both forms", {
  d <- tempdir()
  expect_error(logger_init(file = d), "is a directory")
  expect_error(logger_init(dir = d, file = file.path(d, "e.jsonl")), "not both")
  expect_error(logger_init(file = ""), "non-empty")
})

test_that("logger_init rejects bad input", {
  expect_error(logger_init(dir = ""), "non-empty")
  expect_error(logger_init(dir = c("a", "b")), "non-empty")
  expect_error(logger_init(), "give 'dir' or 'file'")
})

test_that("logger_init takes dir and file by name only", {
  expect_error(logger_init(tempdir()), "name the argument")
})

test_that("logger_emit without init warns once and no-ops", {
  st <- get(".obkit_state", envir = asNamespace("obkit"))
  st$log_file <- NULL
  st$warned_uninit <- FALSE
  expect_warning(out <- logger_emit("x", "start"), "before logger_init")
  expect_false(out)
  expect_silent(logger_emit("x", "end"))
})

test_that("logger_emit writes required fields in JSONL", {
  d <- file.path(tempdir(), paste0("ob-emit-", as.integer(Sys.time())))
  on.exit(unlink(d, recursive = TRUE), add = TRUE)
  log_file <- logger_init(dir = d)

  logger_emit("align", "start")
  logger_emit("align", "end", attrs = list(nreads = 12345, ok = TRUE))

  ev <- read_events(log_file)
  expect_length(ev, 2)

  for (e in ev) {
    expect_true(all(c("ts", "event", "phase", "pid", "host") %in% names(e)))
    expect_match(e$ts, "^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}\\.\\d{3}Z$")
    expect_equal(e$event, "align")
  }
  expect_equal(ev[[1]]$phase, "start")
  expect_equal(ev[[2]]$phase, "end")
  expect_equal(ev[[2]]$attrs$nreads, 12345)
  expect_true(ev[[2]]$attrs$ok)
})

test_that("logger_emit validates phase", {
  d <- file.path(tempdir(), paste0("ob-phase-", as.integer(Sys.time())))
  on.exit(unlink(d, recursive = TRUE), add = TRUE)
  logger_init(dir = d)
  expect_error(logger_emit("x", "begin"), "start.*end")
  expect_error(logger_emit("", "start"), "non-empty")
})

test_that("logger_emit appends across calls (does not truncate)", {
  d <- file.path(tempdir(), paste0("ob-append-", as.integer(Sys.time())))
  on.exit(unlink(d, recursive = TRUE), add = TRUE)
  log_file <- logger_init(dir = d)
  for (i in 1:5) logger_emit(paste0("e", i), "start")
  expect_length(readLines(log_file), 5)
})
