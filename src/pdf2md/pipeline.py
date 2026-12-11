"""The conversion pipeline: one PDF in, a set of Markdown artifacts out.

This is the library entry point. :mod:`pdf2md.cli` is a thin shell over it, so
anything the command line does is available programmatically.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from . import chunks as chunker
from .clean import clean
from .convert import to_markdown, to_text
from .probe import PdfInfo, probe
from .tokens import estimate, humanize, vision_tokens


@dataclass
class Options:
    """How to convert one or more PDFs.

    Attributes:
        output: Directory receiving the Markdown and any extra artifacts.
        mode: ``"md"`` for structured Markdown, ``"text"`` for the raw text layer.
        pages: Page selector passed through to the converter, e.g. ``"1-20"``.
        clean: Remove repeated headers/footers and page numbers.
        strip_supsub: Remove ``<sup>``/``<sub>`` tags while keeping their text.
        drop_references: Cut a trailing reference list.
        toc: Prepend a list of the document's headings.
        chunk: Write budget-sized pieces into a ``<name>_chunks/`` directory.
        budget: Token ceiling per chunk.
        digest: Write a headings-plus-first-sentences summary.
        package: Write an ``index.md`` describing the artifacts and their cost.
        force: Overwrite existing output.
        allow_fallback: Fall back to the plain text layer when the layout writer
            fails or discards too much text. Disable to insist on structure.
    """

    output: Path
    mode: str = "md"
    pages: str | None = None
    clean: bool = True
    strip_supsub: bool = True
    drop_references: bool = False
    toc: bool = False
    chunk: bool = False
    budget: int = 8000
    digest: bool = False
    package: bool = False
    force: bool = False
    allow_fallback: bool = True


@dataclass
class Report:
    """What happened to one file."""

    source: Path
    info: PdfInfo
    output: Path | None = None
    engine: str = ""
    markdown_tokens: int = 0
    seconds: float = 0.0
    chunks: int = 0
    skipped: bool = False
    error: str = ""

    @property
    def ok(self) -> bool:
        """True when the file was converted (not skipped, not failed)."""
        return not self.error and not self.skipped

    @property
    def image_tokens(self) -> int:
        """What this file would have cost sent to a vision model."""
        return vision_tokens(self.info.pages)


def output_path(source: Path, output_dir: Path) -> Path:
    """Where the full Markdown for ``source`` is written."""
    return output_dir / f"{source.stem}.md"


def _insert_toc(markdown: str) -> str:
    headings = [line for line in markdown.split("\n") if line.startswith("#")]
    if not headings:
        return markdown
    return "\n".join(headings) + "\n\n---\n\n" + markdown


def convert_file(source: Path, options: Options) -> Report:
    """Convert one PDF, writing the Markdown and any requested artifacts.

    Returns:
        A :class:`Report` describing the outcome. A skipped or failed file comes
        back as a report rather than an exception, except for errors raised
        while probing, which propagate.
    """
    started = time.time()
    info = probe(source)
    destination = output_path(source, options.output)

    if destination.exists() and not options.force:
        return Report(source=source, info=info, output=destination, skipped=True,
                      seconds=round(time.time() - started, 2))

    options.output.mkdir(parents=True, exist_ok=True)

    if options.mode == "text":
        body, engine = to_text(source, options.pages), "pymupdf-text"
    else:
        result = to_markdown(source, options.pages, allow_fallback=options.allow_fallback)
        body, engine = result.markdown, result.engine

    markdown = clean(
        body,
        strip_running_heads=options.clean,
        strip_supsub=options.strip_supsub,
        drop_references=options.drop_references,
    )
    if options.toc and options.mode == "md":
        markdown = _insert_toc(markdown)

    destination.write_text(markdown, encoding="utf-8")

    report = Report(
        source=source,
        info=info,
        output=destination,
        engine=engine,
        markdown_tokens=estimate(markdown),
        seconds=round(time.time() - started, 2),
    )

    if options.chunk:
        directory = options.output / f"{source.stem}_chunks"
        directory.mkdir(exist_ok=True)
        pieces = chunker.chunk(markdown, options.budget)
        for index, piece in enumerate(pieces, start=1):
            (directory / f"{source.stem}_p{index:02d}.md").write_text(piece, encoding="utf-8")
        report.chunks = len(pieces)

    if options.digest:
        (options.output / f"{source.stem}.digest.md").write_text(
            chunker.digest(markdown), encoding="utf-8"
        )

    if options.package:
        _write_manifest(options, destination, report)

    return report


def _write_manifest(options: Options, destination: Path, report: Report) -> None:
    """Write ``index.md``: what this folder holds, and what each artifact costs.

    The manifest is written for an agent to read first. It names the cheapest
    entry point and the token price of each artifact, so a model can decide what
    to open without probing the files itself.
    """
    stem = destination.stem
    lines = [
        f"# {stem}",
        "",
        f"Source: `{report.source.name}` — {report.info.pages} pages.",
        "",
        "## Cost of each artifact",
        "",
        "| Artifact | Tokens | Use when |",
        "|---|---|---|",
        f"| Pages as images | ~{humanize(report.image_tokens)} | never — most expensive |",
        f"| `{destination.name}` | ~{humanize(report.markdown_tokens)} | reading in full |",
    ]

    digest_path = options.output / f"{stem}.digest.md"
    if digest_path.exists():
        cost = estimate(digest_path.read_text(encoding="utf-8"))
        lines.append(f"| `{digest_path.name}` | ~{humanize(cost)} | deciding whether to read |")
    if report.chunks:
        lines.append(f"| `{stem}_chunks/` | {report.chunks} pieces | reading one section |")

    if report.info.needs_ocr:
        lines.extend([
            "",
            "> This file looks like a scan. Its text layer may be thin or missing,",
            "> so use an OCR pipeline instead (see docs/tool-selection.md).",
        ])

    (options.output / "index.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
