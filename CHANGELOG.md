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
- **A one-line PDF converted to an empty file.** The layout-loss guard skipped
  documents below its token threshold, so a single line of text slipped through
  and shipped nothing. Empty layout output now always falls back when the text
  layer is non-empty. Caught by the CI wheel smoke test, not by local runs.
- **Tests depended on undeclared Pillow.** The scanned-page fixture imported
  Pillow, which happened to be installed on the development machine and is
  absent in a clean environment. The fixture now encodes its PNG with the
  standard library, and CI fails loudly when an undeclared dependency is
  importable.
- **The package claimed Python 3.10 support it did not have.** `pymupdf` 2.x
  requires Python 3.11+, so installing on 3.10 failed with an unresolvable
  dependency rather than a clear message. `requires-python` is now `>=3.11` and
  the CI matrix starts at 3.11.
- `python scripts/run.py` (formerly `scripts/pdf2md.py`) no longer shadows the
  package it is trying to import.

### Notes

- OCR is intentionally disabled. Scanned documents are detected and flagged, not
  silently converted into empty files.
- Structured Markdown can be *larger* than the raw text layer; the token savings
  come from skipping images and from cleanup, not from conversion.
