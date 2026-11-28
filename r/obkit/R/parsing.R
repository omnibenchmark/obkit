#' Parse the command line of a benchmark entrypoint
#'
#' Parses every `--key value` (or `--key=value`) pair on the command line
#' into a named list. No arguments need to be declared.
#'
#' Rules:
#' * `--key value` and `--key=value` both set `key`; dashes in the key become
#'   underscores (`--n-comp` gives `n_comp`).
#' * A `--key` followed by another `--key`, or by nothing, is a flag and is
#'   `TRUE`.
#' * A key given more than once collects its values into a vector.
#' * `--output key=path` may be repeated; the pairs are collected into a
#'   named list in `$output` (for example `args$output$methods_pca`).
#'   `$output` is always present, possibly as an empty list.
#' * With `convert = TRUE`, values are converted with
#'   [utils::type.convert()], so `"50"` becomes `50L`, `"0.5"` becomes `0.5`
#'   and `"TRUE"` becomes `TRUE`. Output paths are never converted.
#'
#' @param args Character vector of command-line tokens. Defaults to the
#'   script's own arguments; pass a vector to test interactively.
#' @param convert Convert values to numbers or logicals where possible.
#'
#' @return A named list of parsed arguments, with `output` as a named list of
#'   paths.
#'
#' @examples
#' args <- parse_entrypoint_args(c(
#'   "--name", "osca", "--n_comp", "50",
#'   "--output", "methods_pca=out/pca.tsv",
#'   "--output", "methods_hvgs=out/hvgs.tsv"
#' ))
#' args$name
#' args$n_comp
#' args$output$methods_pca
#'
#' @importFrom utils type.convert
#' @export
parse_entrypoint_args <- function(args = commandArgs(trailingOnly = TRUE),
                                  convert = TRUE) {
  out <- list()
  i <- 1
  while (i <= length(args)) {
    tok <- args[i]
    if (!startsWith(tok, "--"))
      stop("unexpected command-line argument: ", tok, call. = FALSE)
    key <- sub("^--", "", tok)
    if (grepl("=", key, fixed = TRUE)) {
      val <- sub("^[^=]*=", "", key)
      key <- sub("=.*$", "", key)
    } else if (i < length(args) && !startsWith(args[i + 1], "--")) {
      val <- args[i + 1]
      i <- i + 1
    } else {
      val <- "TRUE"
    }
    key <- gsub("-", "_", key)
    out[[key]] <- c(out[[key]], val)
    i <- i + 1
  }

  if (convert) {
    for (nm in setdiff(names(out), "output")) {
      out[[nm]] <- type.convert(out[[nm]], as.is = TRUE)
    }
  }

  outputs <- out$output
  bad <- !grepl("=", outputs, fixed = TRUE)
  if (any(bad))
    stop("--output must be key=path; got: ", paste(outputs[bad], collapse = ", "),
         call. = FALSE)
  keys <- sub("=.*$", "", outputs)
  if (anyDuplicated(keys))
    stop("duplicate --output key: ",
         paste(unique(keys[duplicated(keys)]), collapse = ", "), call. = FALSE)
  out$output <- stats::setNames(as.list(sub("^[^=]*=", "", outputs)), keys)

  out
}


#' Log named values to stdout
#'
#' Prints a named list (or vector) as a framed block, one `name: value` line
#' per element. Elements that are themselves named lists are printed one line
#' per entry with the element's name as a tag, e.g. `[output] key: path`.
#' Works for parsed command-line arguments, but also for parameters,
#' settings, timings or any other named values.
#'
#' Vectors are printed comma-separated and `NULL` as `NULL`.
#'
#' @param x A named list or named vector.
#' @param title Optional title printed as `LOG: <title>`.
#' @param command Optional command line, printed first as
#'   `Full command: ...`. For an entrypoint, pass
#'   `commandArgs(trailingOnly = FALSE)`.
#' @param width Width of the separator lines.
#'
#' @return `x`, invisibly, so it can be used in a pipe.
#'
#' @examples
#' log_values(list(name = "osca", n_comp = 50L,
#'               output = list(pca = "out/pca.tsv")),
#'            title = "command line args")
#'
#' log_values(c(load = 1.2, cluster = 8.4), title = "timings (s)")
#'
#' @export
log_values <- function(x, title = NULL, command = NULL, width = 34) {
  fmt <- function(v) {
    if (is.null(v)) return("NULL")
    if (is.list(v)) v <- unlist(v)
    paste(as.character(v), collapse = ", ")
  }
  nms <- names(x)
  if (is.null(nms)) nms <- rep("", length(x))
  nms[nms == ""] <- as.character(which(nms == ""))
  rule <- strrep("-", width)

  if (!is.null(command))
    cat(sprintf("Full command: %s\n", paste(command, collapse = " ")))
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


