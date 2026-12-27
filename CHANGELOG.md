# Changelog

## [0.2.1](https://github.com/omnibenchmark/obkit/compare/v0.2.0...v0.2.1) (2026-12-27)


### Bug Fixes

* **cli:** cli_schema() skips ob's own flags, as Python does ([#17](https://github.com/omnibenchmark/obkit/issues/17)) ([48c4db7](https://github.com/omnibenchmark/obkit/commit/48c4db7d3de4a03a7586b542c5a9c2deb9d5b554))

## [0.2.0](https://github.com/omnibenchmark/obkit/compare/v0.1.0...v0.2.0) (2026-12-08)


### ⚠ BREAKING CHANGES

* **cli:** R params follow Python's rules (defaults, choices, required, logical values) ([#12](https://github.com/omnibenchmark/obkit/issues/12))
* **logger:** the first argument of init_logger() / logger_init() is renamed from `path` to `dir`; positional calls are unchanged.

### Features

* **cli:** R params follow Python's rules (defaults, choices, required, logical values) ([#12](https://github.com/omnibenchmark/obkit/issues/12)) ([a176ae5](https://github.com/omnibenchmark/obkit/commit/a176ae59310b32b6879ec9a67a82752d14a2c464))
* **logger:** log to a directory or a given file ([#7](https://github.com/omnibenchmark/obkit/issues/7)) ([4c47b7f](https://github.com/omnibenchmark/obkit/commit/4c47b7f8d52a49b72f8c14381f5b109ce93317ec))
* **logger:** phase() and with_logger_phase() for one step of work ([#10](https://github.com/omnibenchmark/obkit/issues/10)) ([b927bd9](https://github.com/omnibenchmark/obkit/commit/b927bd9927799700b417c1da922e5e0fd8c32c6d))
* **logger:** type annotations ([#8](https://github.com/omnibenchmark/obkit/issues/8)) ([51d4729](https://github.com/omnibenchmark/obkit/commit/51d4729192d429f8d0b21bbec4c1f8140f482d69))

## [0.1.0](https://github.com/omnibenchmark/obkit/compare/v0.0.7...v0.1.0) (2026-12-02)


### Features

* python obkit.parse: the counterpart of the R cli_*() pipe ([#3](https://github.com/omnibenchmark/obkit/issues/3)) ([4971466](https://github.com/omnibenchmark/obkit/commit/497146623bcf1c4b63fc5d675afb79808b3a9745))
