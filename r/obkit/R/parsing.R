# Fallback for R < 4.4, where `%||%` is not in base.
`%||%` <- function(x, y) if (is.null(x)) y else x

# Map schema/user type names onto argparser types; `logical` becomes a flag.
.cli_type <- function(type) {
  type <- type %||% "character"
  switch(type,
    integer = "integer",
    number = , numeric = , double = "numeric",
    logical = "logical",
    "character")
}

.cli_add <- function(p, flag, type, help = "", default = NULL) {
  type <- .cli_type(type)
  if (type == "logical")
    argparser::add_argument(p, flag, help = help, flag = TRUE)
  else
    argparser::add_argument(p, flag, help = help, type = type, default = default)
}

# `x` as values of argparser type `type`, for cli_param()'s `default` and
# `choices`; stops if they are not of that type
.cli_values <- function(x, type, what) {
  ok <- length(x) > 0L && !anyNA(x) && switch(type,
    integer = is.numeric(x) && all(x == round(x)),
    numeric = is.numeric(x),
    is.character(x))
  if (!ok)
    stop(sprintf("cli_param(): %s must be %s values", what, type), call. = FALSE)
  switch(type, integer = as.integer(x), numeric = as.numeric(x), x)
}

# A CLI spec accumulates schema args, params and outputs; the argparser parser
# is only built at parse time, so the cli_*() steps can come in any order.
.new_cli <- function() {
  structure(list(description = NULL, args = list(), outputs = character()),
            class = "obkit_cli")
}

# Split `...` into the spec (the first element if it is an obkit_cli, else a
# new one) and the remaining arguments, preserving names.
.split_cli <- function(...) {
  dots <- list(...)
  if (length(dots) && inherits(dots[[1L]], "obkit_cli"))
    list(ob = dots[[1L]], rest = dots[-1L])
  else
    list(ob = .new_cli(), rest = dots)
}

#' Add arguments from a JSON schema
#'
#' Reads the `args` array of a JSON schema file and adds each entry to the
#' command-line spec. Each entry needs a `flag`, and may have a `help` string
#' and a `type` (`"integer"`, `"number"` or `"string"`; anything else is
#' treated as a string).
#'
#' The `cli_*()` functions ([cli_schema()], [cli_params()], [cli_outputs()])
#' can be called in any order, and any of them can start a pipeline. Nothing
#' is parsed until [cli_parse()].
#'
#' @param ... Optionally an `obkit_cli` object (supplied automatically when
#'   piping), followed by the path to a JSON schema file.
#' @param description Description shown in the help text. Defaults to the
#'   `stage` field of the first schema, or its file name if there is none.
#'
#' @return An `obkit_cli` object.
#'
#' @examples
#' \dontrun{
#' args <- cli_schema("src/common/schema/one-data.json") |>
#'   cli_params(dataset_name = "character", n_comp = "integer") |>
#'   cli_outputs("rawdata_h5ad", "properties_info") |>
#'   cli_parse()
#'
#' # Any order works
#' args <- cli_outputs("rawdata_h5ad") |>
#'   cli_params(n_comp = "integer") |>
#'   cli_schema("src/common/schema/one-data.json") |>
#'   cli_parse()
#' }
#'
#' @export
cli_schema <- function(..., description = NULL) {
  x <- .split_cli(...)
  ob <- x$ob
  path <- x$rest
  if (length(path) != 1L || !is.character(path[[1L]]) || length(path[[1L]]) != 1L)
    stop("cli_schema() needs a single schema path", call. = FALSE)
  path <- path[[1L]]
  if (!file.exists(path))
    stop(sprintf("schema not found: %s", path), call. = FALSE)
  schema <- jsonlite::fromJSON(path, simplifyDataFrame = FALSE)
  if (is.null(ob$description))
    ob$description <- description %||% schema$stage %||%
      tools::file_path_sans_ext(basename(path))
  for (a in schema$args)
    ob$args[[length(ob$args) + 1L]] <-
      list(flag = a$flag, type = a$type, help = a$help %||% "")
  ob
}

#' Declare a param with a default, choices, or both
#'
#' For use in [cli_params()], where a bare type string declares a param
#' with neither.
#'
#' @param type One of `"character"`, `"integer"` or `"numeric"` (or the
#'   aliases `"string"` and `"number"`). A `"logical"` param is a flag
#'   (`TRUE` when present, `FALSE` when absent), so it takes neither a
#'   default nor choices.
#' @param default The value when the flag is absent. Without one, an absent
#'   param is `NA`.
#' @param choices The allowed values. A default must be one of them.
#'
#' @return An `obkit_cli_param` object.
#'
#' @examples
#' \dontrun{
#' args <- cli_params(
#'   k      = "integer",                                       # NA when absent
#'   n_iter = cli_param("integer", default = 15),              # 15 when absent
#'   method = cli_param("character", choices = c("fast", "exact"))
#' ) |>
#'   cli_parse()
#' }
#'
#' @export
cli_param <- function(type, default = NULL, choices = NULL) {
  if (!is.character(type) || length(type) != 1L)
    stop("cli_param(): type must be a single string, e.g. \"integer\"", call. = FALSE)
  t <- .cli_type(type)
  if (t == "logical" && (!is.null(default) || !is.null(choices)))
    stop("cli_param(): a logical param is a flag (FALSE when absent); ",
         "it takes no default or choices", call. = FALSE)
  if (!is.null(choices)) choices <- .cli_values(choices, t, "choices")
  if (!is.null(default)) {
    default <- .cli_values(default, t, "default")
    if (length(default) != 1L)
      stop("cli_param(): default must be a single value", call. = FALSE)
    if (!is.null(choices) && !default %in% choices)
      stop(sprintf("cli_param(): default '%s' is not one of the choices: %s",
                   default, paste(choices, collapse = ", ")), call. = FALSE)
  }
  structure(list(type = type, default = default, choices = choices),
            class = "obkit_cli_param")
}

#' Declare additional parameters
#'
#' Adds one `--<name>` argument per named argument in `...`, on top of those
#' from any schema. May be called more than once, in any order relative to
#' the other `cli_*()` functions.
#'
#' @param ... Optionally an `obkit_cli` object (supplied automatically when
#'   piping), followed by named arguments `name = "type"`, where type is one
#'   of `"character"`, `"integer"`, `"numeric"` or `"logical"` (a flag that
#'   is `TRUE` when present), or `name = cli_param(...)` for a param with a
#'   default, choices, or both. `"string"` and `"number"` are accepted as
#'   aliases of `"character"` and `"numeric"`.
#'
#' @return An `obkit_cli` object.
#'
#' @inherit cli_schema examples
#' @export
cli_params <- function(...) {
  x <- .split_cli(...)
  ob <- x$ob
  params <- x$rest
  if (length(params) &&
      (is.null(names(params)) || any(names(params) == "")))
    stop("all parameters must be named, e.g. n_comp = \"integer\"", call. = FALSE)
  for (nm in names(params)) {
    p <- params[[nm]]
    if (!inherits(p, "obkit_cli_param")) p <- cli_param(p)
    ob$args[[length(ob$args) + 1L]] <-
      list(flag = paste0("--", nm), type = p$type, help = "",
           default = p$default, choices = p$choices)
  }
  ob
}

#' Declare the expected outputs
#'
#' Declares the output IDs the script produces. At parse time, outputs are
#' given on the command line as `--output ID=PATH` (or `--output=ID=PATH`),
#' repeated once per output. Only the first `=` splits ID from PATH, so paths
#' may contain `=`.
#'
#' @param ... Optionally an `obkit_cli` object (supplied automatically when
#'   piping), followed by output IDs as character strings. May be called
#'   more than once, in any order relative to the other `cli_*()` functions.
#'
#' @return An `obkit_cli` object.
#'
#' @inherit cli_schema examples
#' @export
cli_outputs <- function(...) {
  x <- .split_cli(...)
  ob <- x$ob
  ids <- unlist(x$rest, use.names = FALSE)
  if (length(ids) && !is.character(ids))
    stop("output IDs must be character strings", call. = FALSE)
  ob$outputs <- unique(c(ob$outputs, ids))
  ob
}

#' Parse the command line
#'
#' Final step of the `cli_*()` pipeline. Builds the argparser parser from
#' everything declared so far, extracts the `--output ID=PATH` pairs, then
#' parses the rest with [argparser::parse_args()]. Output IDs not declared
#' with [cli_outputs()] are an error; declared outputs that are not supplied
#' are simply absent from `outputs`. A param value outside the param's
#' `choices` (see [cli_param()]) is an error.
#'
#' @param ob An `obkit_cli` object.
#' @param argv Character vector of arguments. Defaults to
#'   `commandArgs(trailingOnly = TRUE)`.
#'
#' @return The parsed arguments as a list, with an additional `outputs`
#'   element: a named list mapping each output ID to its path (empty if no
#'   `--output` was given).
#'
#' @inherit cli_schema examples
#' @export
cli_parse <- function(ob, argv = commandArgs(trailingOnly = TRUE)) {
  if (!inherits(ob, "obkit_cli"))
    stop("expected an object created by cli_schema(), cli_params() or cli_outputs()",
         call. = FALSE)
  p <- argparser::arg_parser(ob$description %||% "")
  for (a in ob$args) {
    help <- a$help
    if (!is.null(a$choices))
      help <- trimws(paste(help, sprintf("(one of: %s)",
                                         paste(a$choices, collapse = ", "))))
    p <- .cli_add(p, a$flag, a$type, help, a$default)
  }

  outputs <- list()
  rest <- character()
  i <- 1L
  while (i <= length(argv)) {
    a <- argv[[i]]
    if (a == "--output" || startsWith(a, "--output=")) {
      pair <- if (a == "--output") argv[i + 1L] else sub("^--output=", "", a)
      i <- i + if (a == "--output") 2L else 1L
      if (is.na(pair) || !grepl("^[^=]+=.+", pair))
        stop(sprintf("--output wants ID=PATH, got '%s'", pair), call. = FALSE)
      eq <- regexpr("=", pair, fixed = TRUE)
      id <- substr(pair, 1L, eq - 1L)
      if (!id %in% ob$outputs)
        stop(sprintf("unknown output '%s'; expected one of: %s", id,
                     paste(ob$outputs, collapse = ", ")), call. = FALSE)
      outputs[[id]] <- substring(pair, eq + 1L)
      next
    }
    rest <- c(rest, a)
    i <- i + 1L
  }
  args <- argparser::parse_args(p, argv = rest)
  for (a in ob$args) {
    if (is.null(a$choices)) next
    v <- args[[gsub("-", "_", sub("^-+", "", a$flag))]]
    if (!is.na(v) && !v %in% a$choices)
      stop(sprintf("%s must be one of: %s; got '%s'", a$flag,
                   paste(a$choices, collapse = ", "), v), call. = FALSE)
  }
  args$outputs <- outputs
  args
}

#' Print the full command line
#'
#' Prints the command line on a single `Full command: ...` line. For an
#' entrypoint script, the default captures the `Rscript` invocation,
#' including the script path.
#'
#' @param command Character vector of command-line tokens.
#'
#' @return `command`, invisibly.
#'
#' @examples
#' print_cmdline(c("Rscript", "run.R", "--name", "osca"))
#'
#' @export
print_cmdline <- function(command = commandArgs(trailingOnly = FALSE)) {
  cat(sprintf("Full command: %s\n", paste(command, collapse = " ")))
  invisible(command)
}

#' Print named values (e.g. parsed arguments) to stdout
#'
#' Prints a named list (or vector) as a framed block, one `name: value` line
#' per element. Elements that are themselves named lists are printed one line
#' per entry with the element's name as a tag, e.g. `[outputs] key: path`.
#' Intended for the result of [parse_args_outputs()], but works for any named
#' values such as parameters, settings or timings.
#'
#' Vectors are printed comma-separated and `NULL` as `NULL`.
#'
#' @param x A named list or named vector.
#' @param title Optional title printed as `LOG: <title>`.
#' @param width Width of the separator lines.
#'
#' @return `x`, invisibly, so it can be used in a pipe.
#'
#' @examples
#' print_args(list(name = "osca", n_comp = 50L,
#'                 outputs = list(pca = "out/pca.tsv")),
#'            title = "command line args")
#'
#' print_args(c(load = 1.2, cluster = 8.4), title = "timings (s)")
#'
#' @export
print_args <- function(x, title = NULL, width = 34) {
  fmt <- function(v) {
    if (is.null(v)) return("NULL")
    if (is.list(v)) v <- unlist(v)
    paste(as.character(v), collapse = ", ")
  }
  nms <- names(x)
  if (is.null(nms)) nms <- rep("", length(x))
  nms[nms == ""] <- as.character(which(nms == ""))
  rule <- strrep("-", width)

  if (!is.null(title)) cat(sprintf("LOG: %s\n", title))
  cat(rule, "\n", sep = "")

  nested <- vapply(seq_along(x), function(i)
    is.list(x[[i]]) && !is.null(names(x[[i]])), logical(1))

  for (i in which(!nested)) {
    cat(sprintf("  %s: %s\n", nms[i], fmt(x[[i]])))
  }
  for (i in which(nested)) {
    sub <- x[[i]]
    for (k in names(sub)) {
      cat(sprintf("[%s] %s: %s\n", nms[i], k, fmt(sub[[k]])))
    }
  }

  cat(rule, "\n", sep = "")
  invisible(x)
}

#' Print a text message to stdout
#'
#' Prints a single line as `LOG: <msg>`, matching the style of
#' [print_args()].
#'
#' @param msg A character vector; elements are pasted together with no
#'   separator.
#'
#' @return `msg`, invisibly.
#'
#' @examples
#' print_message("loading data")
#'
#' @export
print_message <- function(msg) {
  cat(sprintf("LOG: %s\n", paste(msg, collapse = "")))
  invisible(msg)
}
