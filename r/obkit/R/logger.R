.obkit_state <- new.env(parent = emptyenv())
.obkit_state$log_file <- NULL
.obkit_state$warned_uninit <- FALSE

.iso_ts <- function(t = Sys.time()) {
  ms <- sprintf("%03d", as.integer((as.numeric(t) %% 1) * 1000))
  paste0(format(t, "%Y-%m-%dT%H:%M:%S", tz = "UTC"), ".", ms, "Z")
}

#' Initialize the event logger.
#'
#' Configures subsequent `logger_emit()` calls to append to
#' `<dir>/obkit-events.jsonl`, or to exactly `file` (e.g. the path ob
#' passes for an events output, `--output events=PATH`). Give one of the
#' two, by name. Missing directories are created, and so is the file
#' (empty), so a declared events output exists even if nothing is emitted.
#'
#' @param ... Must be empty: `dir` and `file` are given by name.
#' @param dir Directory that will hold `obkit-events.jsonl`.
#' @param file Path of the event log file itself.
#' @return The resolved log file path, invisibly.
#' @export
logger_init <- function(..., dir = NULL, file = NULL) {
  if (...length() > 0L) {
    stop("logger_init(): name the argument, as dir = ... or file = ...")
  }
  if (!is.null(dir) && !is.null(file)) {
    stop("logger_init(): give 'dir' or 'file', not both")
  }
  if (is.null(dir) && is.null(file)) {
    stop("logger_init(): give 'dir' or 'file'")
  }
  if (is.null(file)) {
    if (!is.character(dir) || length(dir) != 1L || !nzchar(dir)) {
      stop("logger_init(): 'dir' must be a non-empty string")
    }
    dir.create(dir, showWarnings = FALSE, recursive = TRUE)
    log_file <- file.path(normalizePath(dir, mustWork = TRUE),
                          "obkit-events.jsonl")
  } else {
    if (!is.character(file) || length(file) != 1L || !nzchar(file)) {
      stop("logger_init(): 'file' must be a non-empty string")
    }
    # logger_emit() never fails, so writing to a directory would lose every
    # event silently
    if (dir.exists(file)) {
      stop(sprintf("logger_init(): file %s is a directory; pass it as 'dir'", file))
    }
    dir.create(dirname(file), showWarnings = FALSE, recursive = TRUE)
    log_file <- file.path(normalizePath(dirname(file), mustWork = TRUE),
                          basename(file))
  }
  # file.create() would empty an existing log, so only create a missing one
  if (!file.exists(log_file)) file.create(log_file)
  .obkit_state$log_file <- log_file
  .obkit_state$warned_uninit <- FALSE
  invisible(log_file)
}

#' Emit a lifecycle event.
#'
#' Appends a single JSON-lines record to the configured log file. See
#' `SPEC.md` (obkit-events 0.1) for the wire format.
#'
#' @param event Caller-supplied event name.
#' @param phase Either `"start"` or `"end"`.
#' @param attrs Optional named list of scalar attributes.
#' @return `TRUE` if written, `FALSE` if the logger was not initialized
#'   or the write failed. Returned invisibly.
#' @export
logger_emit <- function(event, phase, attrs = NULL) {
  if (!is.character(event) || length(event) != 1L || !nzchar(event)) {
    stop("logger_emit(): 'event' must be a non-empty string")
  }
  if (!identical(phase, "start") && !identical(phase, "end")) {
    stop("logger_emit(): 'phase' must be \"start\" or \"end\"")
  }
  log_file <- .obkit_state$log_file
  if (is.null(log_file)) {
    if (!isTRUE(.obkit_state$warned_uninit)) {
      warning("obkit: logger_emit() called before logger_init(); events discarded.")
      .obkit_state$warned_uninit <- TRUE
    }
    return(invisible(FALSE))
  }

  rec <- list(
    ts    = .iso_ts(),
    event = event,
    phase = phase,
    pid   = Sys.getpid(),
    host  = as.character(Sys.info()[["nodename"]])
  )
  if (!is.null(attrs)) {
    if (!is.list(attrs) || (length(attrs) > 0 && is.null(names(attrs)))) {
      stop("logger_emit(): 'attrs' must be a named list")
    }
    rec$attrs <- attrs
  }

  line <- jsonlite::toJSON(rec, auto_unbox = TRUE, null = "null")
  ok <- tryCatch({
    con <- file(log_file, open = "a")
    on.exit(close(con), add = TRUE)
    writeLines(line, con, sep = "\n", useBytes = TRUE)
    TRUE
  }, error = function(e) {
    message("obkit: logger_emit() write failed: ", conditionMessage(e))
    FALSE
  })
  invisible(ok)
}

#' Mark a block of code as one step.
#'
#' Emits a start event, evaluates `expr`, then emits the end event. `attrs`
#' is evaluated lazily, only after `expr` has run, so it can refer to
#' variables the block created. The end event is also written when `expr`
#' (or `attrs`) fails: it then carries whatever `attrs` could be evaluated
#' plus `error = TRUE`, and the error propagates. Phases can be nested.
#'
#' @param event Caller-supplied step name.
#' @param expr The code of the step; it runs in the caller's environment.
#' @param attrs Optional named list of details for the end event.
#' @return The value of `expr`, invisibly.
#' @examples
#' \dontrun{
#' with_logger_phase("pca", {
#'   pca <- run_pca(x)
#' })
#'
#' with_logger_phase("align", {
#'   reads <- align()
#' }, attrs = list(reads = reads))
#' }
#' @export
with_logger_phase <- function(event, expr, attrs = NULL) {
  logger_emit(event, "start")
  emitted <- FALSE
  on.exit(if (!emitted) {
    # expr (or attrs) failed: attrs may refer to what the block never created
    a <- tryCatch(attrs, error = function(e) NULL)
    logger_emit(event, "end", c(if (is.list(a)) a, list(error = TRUE)))
  }, add = TRUE)
  value <- expr
  logger_emit(event, "end", attrs)  # attrs is evaluated only now, after expr
  emitted <- TRUE
  invisible(value)
}
