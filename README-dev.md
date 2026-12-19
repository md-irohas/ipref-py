# ipref-py (for Developers)

This is a README for developers.
It describes the technology stack, how to set up the development environment,
coding conventions, and other development-specific documentation.

For how to contribute (bug reports, feature requests, and pull requests), see
[CONTRIBUTING.md](CONTRIBUTING.md).


## Development tools

- Language: Python 3.10 or later
- Package manager: `uv` (https://docs.astral.sh/uv/)
- Formatter: `ruff` (https://docs.astral.sh/ruff/)
- Linter: `ruff` (https://docs.astral.sh/ruff/)
- Type checker: `ty` (https://docs.astral.sh/ty/)
- Test framework: `pytest` (https://docs.pytest.org/en/stable/index.html)
    - pytest extensions: `pytest-cov`, `pytest-mock`
- CI/CD framework: GitHub Actions


## Coding conventions

Follow whatever `ruff` (formatter and linter) and `ty` (type checker) accept.
The settings are in `pyproject.toml`; see there for the details.

Only the conventions that the tools do not check are worth writing down here:

- Docstrings: Google-style comments.
    - Google Python Style Guide: https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings
- Type hints: Use type hints available in Python 3.10.


## Directory structure

This project uses the flat layout.

- `ipref/`: Main package (`__main__.py` is the CLI, `web.py` is the Flask app)
- `tests/`: Test scripts
- `etc/`: Configuration file templates for deployment (systemd, nginx)


## Development environment

Set up the development environment with the following steps.

The following two environments are supported:

- Local environment:
    - Develop and run tests on your local machine.
- DevContainer environment (w/ VSCode):
    - Develop and run tests inside a docker container.

In both environments, the development tasks are defined in `Makefile.example`.


### Local environment

`uv` is used as the package manager, so install it first:

https://docs.astral.sh/uv/getting-started/installation/

Create a `Makefile`:

```sh
$ cp -vi Makefile.example Makefile
```

Install the libraries for development with `uv`:

```sh
$ make install-dev
```


### DevContainer environment

Install VSCode and the Dev Containers extension of VSCode.

Create a `devcontainer.json` and a `Makefile`:

```sh
# Copy the DevContainer configuration and edit it for your environment if
# necessary. devcontainer.json is not tracked by git.
$ cp -vi .devcontainer/devcontainer.example.json .devcontainer/devcontainer.json

$ cp -vi Makefile.example Makefile
```

Run "Dev Containers: Rebuild and Reopen in Container" from the command
palette of VSCode.

The libraries for development are installed automatically
(`uv sync --all-extras --all-groups`).

The container installs the packages into `.venv-container/` instead of the
conventional `.venv/`. The workspace is bind-mounted, so both would otherwise
share one directory, and a virtual environment symlinks the interpreter it was
created with: the container's interpreter does not exist on the host and vice
versa, so each side keeps rebuilding the environment of the other.


## Tasks

### Build

The build basically runs on GitHub Actions (CI/CD environment), so you do not
need to run it locally.

To build the package manually, use the following command:

```sh
$ make build
```

To update `requirements.txt` and `requirements-dev.txt`, run the following
command:

```sh
$ make freeze
```


### Formatter / Linter / Type checker

`ruff` is used as the formatter and the linter, and `ty` is used as the type
checker.

To run them manually, use the following commands:

```sh
# Check the format
$ make format

# Apply the formatter
$ make format-fix

# Check the lint
$ make lint

# Apply lint fixes
$ make lint-fix

# Type check
$ make typecheck
```


### Unit tests

`pytest` is used for unit tests.

To run them manually, use the following command:

```sh
$ make test
```

Some tests use MaxMind's test databases in `tests/maxmind/`.


### Development server (web interface)

To run the Flask development server for the web interface, use the following
command:

```sh
# Set the IPREF_CONF environment variable to your configuration file if
# necessary.
$ make serve
```

The server listens on http://localhost:5001/ by default. Override the port with
`make serve SERVE_PORT=8080` if 5001 is taken.

Port 5000 is avoided on purpose: on macOS the AirPlay Receiver occupies it and
answers requests to `localhost:5000` with a 403, which looks like the server
never started. Inside the DevContainer the port is reached through the
`forwardPorts` entry in `.devcontainer/devcontainer.json`, so keep the two in
sync when changing it.

Do NOT use this server in production (see README.md for production
deployment with gunicorn).


## CI/CD

Tests and packaging are automated with GitHub Actions.


### Tests

The test workflow is [.github/workflows/test.yml](.github/workflows/test.yml).

CI tests Python 3.10 through 3.14 on pushes and pull requests to `main`,
`develop`, and `release/v*`. It also runs weekly and can be started manually
from the Actions tab.
The following tasks are executed:

- `ruff`: formatter
- `ruff`: linter
- `ty`: type checker
- Check that `--help` and `--version` work
- `pytest`


### Dependency updates (Dependabot)

The Dependabot configuration is [.github/dependabot.yml](.github/dependabot.yml).

It checks the dependencies of GitHub Actions and `uv` weekly, and creates
pull requests against the `develop` branch.


### Version update

To update the package version, use the following commands:

```sh
# You can check the result with --dry-run.
$ uv version --bump major   # X in X.Y.Z
$ uv version --bump minor   # Y in X.Y.Z
$ uv version --bump patch   # Z in X.Y.Z
```

Note that rc (release candidate) versions are not used in this project
because the version string formats of PEP and Semantic Versioning differ and
the build workflows do not work with the PEP format.

**Note**: The version number is managed only in the `project.version` field in
`pyproject.toml`. `ipref.__version__` is resolved at runtime from the package
metadata.


### Packaging

The packaging workflow is [.github/workflows/release.yml](.github/workflows/release.yml).

Use **Squash and merge** for contributions to `develop`. For a release,
open a PR from `develop` to `main` or a `release/v*` branch and select
**Create a merge commit**.

Every push to these branches triggers the workflow, including direct pushes
and PR merges. You can also run it manually on the same branches.

1. Fail if the version is not in the `X.Y.Z` format, and skip versions that
   already have a GitHub release.
2. Build the wheel and source distribution with `uv build`.
3. Create and push an annotated tag if the version is not already tagged.
4. Attach the built files to a GitHub release with GoReleaser.
5. Publish the same files to PyPI using Trusted Publishing.

If only PyPI publishing fails, check which files reached PyPI and re-run
the failed job from the original run. A fresh run skips the existing GitHub
release.
