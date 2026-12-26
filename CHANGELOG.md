# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `add` and `complete` commands backed by the official Things MCP server (Things 3.26+)
  - `add` supports `--area`, `--project`, `--notes`, `--when`, and `--deadline`
  - `complete` refuses to change anything when several open to-dos match the title
- Shell completion and available-name hints for `add --area` and `add --project`
- `bin/things-cli` launcher to run the CLI from the checkout without installing it
