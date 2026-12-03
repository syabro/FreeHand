set positional-arguments

# List the available commands.
default:
    @just --list

# Build the checked-out CLI in .venv without replacing the installed command.
dev-build:
    uv sync --locked --extra dev --no-editable --reinstall-package freehand-ai

# Run the dev CLI; with no arguments, resume the latest session in this folder.
dev *args: dev-build
    @if [ "$#" -eq 0 ]; then set -- -c; fi; exec uv run --no-sync freehand "$@"

# Check Python source and tests.
lint:
    uv run --locked --extra dev pyflakes src tests

# Run the offline tests without Chromium; accepts pytest paths and filters.
test *args:
    uv run --locked --extra dev pytest -q --suite=core "$@"

# Build a wheel for the checked-out code in dist/.
wheel:
    uv build --wheel
