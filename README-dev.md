# ipref-py (for Developers)

Developer guide for `ipref-py`.


## Development tools and tasks

- Use `uv` for package management, `ruff` for formatting and linting, `ty` for
  type checking, and `pytest` for testing.
- Use Google-style docstrings.
- Use `make` to run development tasks.

Copy `Makefile.example` to `Makefile` for local and DevContainer development.

Run formatting, linting, type checking, and tests with these tasks.

```sh
$ make format
$ make lint
$ make typecheck
$ make test
```

Apply formatting and automatic lint fixes with these tasks.

```sh
$ make format-fix
$ make lint-fix
```

Update the lockfile and regenerate the requirements files with these commands.

```sh
# Update dependencies in uv.lock.
$ uv lock --upgrade
# Regenerate requirements.txt and requirements-dev.txt.
$ make freeze
```

