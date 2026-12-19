# CONTRIBUTING.md

This file describes how to contribute to this project (bug reports, feature
requests, and pull requests).

For the development environment and coding conventions, see
[README-dev.md](README-dev.md).


## Bug reports and feature requests

Bug reports and feature requests are accepted via GitHub Issues. Choose the
issue template (bug report or feature request) which fits your purpose, and
fill in what you can.


## Pull requests

Create pull requests with the following policy:

- Target the `develop` branch (the `main` branch is for releases).
- Write commit messages in English in the
  [Conventional Commits](https://www.conventionalcommits.org/) format.
- Make sure that the CI (formatter / linter / type checker / tests) passes.
    - See [README-dev.md](README-dev.md) for how to run them locally.

Maintainers use **Squash and merge** for contributions to `develop` after
CI passes. For release PRs from `develop` to `main` or a `release/v*` branch,
maintainers use **Create a merge commit** to preserve the commit history.
