# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.0] - 2026-12-28

### Added

- `add` and `complete` commands backed by the official Things MCP server (Things 3.26+)
  - `add` supports `--area`, `--project`, `--notes`, `--when`, `--deadline`, and `--dry-run`
  - `complete` accepts a title or `--id UUID`, supports `--dry-run`, and refuses to change anything when several open to-dos match the title
- Shell completion and available-name hints for `add --area` and `add --project`, plus completion for `--area`, `--project`, and `--tag` filters
- Global filters accept area/project titles or UUIDs
- `bin/things-cli` launcher to run the CLI from the checkout without installing it
- `pyproject.toml` with hatchling packaging, `uv.lock`, and a dev dependency group
- Public Homebrew tap at `thingsapi/homebrew-tap`
- Ruff and ty checks, a Python 3.11-3.15 CI matrix, Dependabot, and pinned GitHub Actions
- Pytest test suite with a dynamic fixture date and branch coverage reporting
- Task notes in text/Markdown output (#21)
- `logbook --date YYYY-MM-DD` and `logyesterday` (#9)
- `anytime` lists only to-dos, not projects or headings (#11)

[Unreleased]: https://github.com/thingsapi/things-cli/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/thingsapi/things-cli/compare/v0.2.1...v0.3.0
