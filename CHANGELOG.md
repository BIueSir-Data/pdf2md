# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] — 2026-12-11

First release.

### Added

- `pdf2md info` — reports pages, characters, estimated tokens, image coverage,
  and a `[scan?]` flag per PDF before you convert anything.
- `pdf2md md` / `pdf2md text` / `pdf2md batch` — conversion with cleaning.
- `--slim` preset that produces a full Markdown file, a headings-plus-first-
  sentences digest, and budget-sized chunks in one run.
- `--drop-refs`, `--digest`, `--chunk`, `--budget`, `--toc`, `--pages`,
  `--package`, `--no-fallback`, `--force`, `--quiet`.
- Library API: `Options`, `convert_file`, `to_markdown`, `to_text`, `probe`,
  `clean`, `chunk`, `digest`, `estimate`, `vision_tokens`.
- DSH skill bundle under `skills/pdf2md/` with a standalone runner that works
  without installing the package.
- Automatic fallback to the plain text layer when the layout writer discards too
  much text; the engine column reports `fallback-pymupdf (layout-lossy)`.
- `--slim` also writes `index.md` (the artifact manifest).
- 132 tests; Ruff-clean.

### Fixed

- **Reference stripping no longer deletes appendices.** Cutting from the
  reference heading to end-of-file silently removed any appendix that followed
  the references — on a real 26-page paper that was 16,355 characters of
  content. `strip_references()` now cuts only the list itself, up to the next
  top-level heading.
- **The layout writer could return an empty file.** On a single-paragraph page
  the layout path produced zero bytes, and on a two-line page it dropped the
  first line. The converter now compares against the raw text layer and falls
  back when the layout result keeps less than 70% of it.
- Reference headings that carry bold markup and a trailing space
  (`# **References** `, as the Markdown writer emits) are now recognised.
- Page numbers glued to the first line of a merged column are now stripped.
- `vision_tokens()` is now exactly linear in page count instead of rounding the
  whole document.
- `python scripts/run.py` (formerly `scripts/pdf2md.py`) no longer shadows the
  package it is trying to import.

### Notes

- OCR is intentionally disabled. Scanned documents are detected and flagged, not
  silently converted into empty files.
- Structured Markdown can be *larger* than the raw text layer; the token savings
  come from skipping images and from cleanup, not from conversion.
