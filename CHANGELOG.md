# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-26

### Added

- Full type hints across `convert.py`, enforced with mypy's `disallow_untyped_defs`.
- Unit tests for argument parsing, logging, Blender loading, camera rotation, folder cleanup, rendering, sprite sheet generation, and the main flow.
- uv, hatchling, ruff, coverage configuration, and expanded pre-commit hooks.
- GitHub Actions workflows for tests on Python 3.11 through 3.15, linting, pre-commit, CodeQL, and dependency auditing.
- Dependabot configuration for uv, GitHub Actions, and pre-commit.
- Coveralls coverage reporting.
- `VERSION` and `CHANGELOG.md`.

### Changed

- Migrated from pipenv, black, and pipenv-managed requirements to uv, ruff, mypy, and unittest.
- Python requirement is now `>=3.11`, with classifiers for Python 3.11 through 3.15.
- Updated `bpy` from 4.1.0 to 5.0.x on Python 3.11 and 5.1+ on Python 3.13 (the only Python versions for which `bpy` publishes wheels), Pillow to 13.0.0, and python-zerolog to 0.2.0.
- `bpy` is imported optionally so the module, CLI help, and test suite work on Python versions without `bpy` wheels, and rendering reports a clear error.
- The default `.python-version` is now 3.13, matching the latest `bpy` wheels.
- The CLI is now parsed in `main()` instead of at import time, and helper functions take explicit parameters.
- Commands in the README now use `uv run`.
- Dependency auditing ignores the unfixed Pillow advisory GHSA-rr9w-vmjp-9cg9 with `--ignore-until-fixed`.

### Fixed

- Output directories are created before clearing and rendering, so a fresh clone works without pre-existing `renders/` and `sprite_sheets/` directories.
- Sprite sheet image sorting no longer fails when the renders directory contains PNG files that do not match the expected naming pattern.
- Images are closed after resizing while building sprite sheets.
- The `--animation-file-path` help text now says "Animation file path".
- Fatal errors now always exit with a non-zero status, even if the logger is disabled.
- Running on a Python version without `bpy` now reports a clear error instead of crashing on import.

[0.1.0]: https://github.com/alexferl/3d-to-2d/releases/tag/v0.1.0
