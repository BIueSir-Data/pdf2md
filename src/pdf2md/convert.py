"""PDF to Markdown conversion.

The default engine is PyMuPDF's layout-aware Markdown writer. It needs no model
download: the ONNX layout and table models ship inside the ``pymupdf`` wheel, so
conversion works offline and on a CPU at roughly 0.2-0.5 s per page.

OCR is deliberately disabled. Handing OCR to the converter buys nothing for
born-digital PDFs and, in testing, ``rapidocr`` raised
``TypeError: 'NoneType' object is not iterable`` on pages it found nothing to
recognise. Scanned documents belong in a dedicated OCR pipeline (MinerU,
Marker, Docling); see ``docs/tool-selection.md``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

_PAGE_RANGE = re.compile(r"^\s*(\d+)\s*-\s*(\d+)\s*$")

#: When layout Markdown keeps less than this fraction of the raw text layer,
#: the layout model has probably discarded real content (sparse pages, single
#: paragraphs) and the plain text layer is the safer output.
#:
#: Calibrated on real papers: normal cleanup (running heads, page numbers) keeps
#: 87-100% of text tokens, while the failure mode drops to ~53%. 0.7 separates
#: those regimes with margin on both sides.
LAYOUT_KEEP_FLOOR = 0.7
#: ...but only when the discarded body was big enough to matter. Two short
#: lines are ~15 tokens; anything smaller is not worth a fallback.
LAYOUT_FLOOR_MIN_TOKENS = 12


@dataclass(frozen=True)
class ConversionResult:
    """Markdown plus the engine that produced it."""

    markdown: str
    engine: str


def _parse_pages(pages: str | int | Iterable[int] | None, total: int) -> object:
    """Normalise a page selector into what PyMuPDF4LLM accepts (0-based list)."""
    if pages is None:
        return None
    if isinstance(pages, int):
        return [pages] if 0 <= pages < total else []
    if isinstance(pages, str):
        match = _PAGE_RANGE.match(pages)
        if not match:
            raise ValueError(f"invalid page range: {pages!r} (expected e.g. '1-20')")
        start = max(1, int(match.group(1)))
        end = min(total, int(match.group(2)))
        if start > end:
            raise ValueError(f"empty page range: {pages!r} for a {total}-page document")
        return list(range(start - 1, end))
    return [p for p in pages if 0 <= p < total]


def to_markdown(
    path: str | Path,
    pages: str | int | Iterable[int] | None = None,
    *,
    allow_fallback: bool = True,
) -> ConversionResult:
    """Convert a PDF to structured Markdown.

    Args:
        path: PDF to convert.
        pages: Optional page selector: ``None`` for all pages, ``"1-20"`` for a
            range (1-based, inclusive), or a zero-based iterable of indices.
        allow_fallback: Fall back to the plain text layer when the layout writer
            fails or keeps too little text. Disable when structured output
            matters more than completeness.

    Returns:
        The Markdown and the engine name. When the layout writer fails or loses
        too much text, the engine name is prefixed ``fallback-``, so callers can
        tell a degraded result from a clean one.
    """
    import pymupdf

    path = Path(path)
    doc = pymupdf.open(str(path))
    try:
        selected = _parse_pages(pages, len(doc))
        plain = "\n".join(page.get_text() for page in _slice(doc, selected))

        try:
            import pymupdf4llm

            md = pymupdf4llm.to_markdown(
                doc,
                pages=selected,
                use_ocr=False,          # see module docstring
                write_images=False,
                embed_images=False,     # image links are pure token overhead
                header=False,
                footer=False,
                show_progress=False,
            )
        except Exception as exc:  # noqa: BLE001 - degrade instead of failing the batch
            if not allow_fallback:
                raise
            return ConversionResult(
                markdown=plain,
                engine=f"fallback-pymupdf ({type(exc).__name__})",
            )

        if allow_fallback and _layout_lost_content(md, plain):
            return ConversionResult(
                markdown=plain,
                engine="fallback-pymupdf (layout-lossy)",
            )
        return ConversionResult(markdown=md, engine="pymupdf4llm")
    finally:
        doc.close()


def _slice(doc, selected: list[int] | None):
    """Iterate the selected pages of ``doc``."""
    if selected is None:
        return list(doc)
    return [doc[i] for i in selected]


def _layout_lost_content(markdown: str, plain: str) -> bool:
    """True when the layout writer kept too little of the text layer.

    The layout model classifies text as body, header, footer, caption, and so
    on, and discards what it labels non-body. On sparse or unusual pages it can
    over-trigger and return nothing at all, or keep one of several lines.

    Two rules, in order of importance:

    1. **Empty layout output is always a failure** when the text layer has any
       text. A one-line page produced an empty file this way; length-based
       thresholds cannot catch it because the lost content is itself tiny.
    2. Otherwise, compare sizes: the layout result must keep a reasonable share
       of the text layer. The floor only applies to documents big enough for the
       ratio to be meaningful.
    """
    from .tokens import estimate

    has_layout = bool(markdown.strip())
    has_plain = bool(plain.strip())
    if has_plain and not has_layout:
        return True

    plain_tokens = estimate(plain)
    if plain_tokens < LAYOUT_FLOOR_MIN_TOKENS:
        return False
    return estimate(markdown) < plain_tokens * LAYOUT_KEEP_FLOOR


def to_text(path: str | Path, pages: str | int | Iterable[int] | None = None) -> str:
    """Extract the raw text layer, skipping layout analysis entirely."""
    import pymupdf

    path = Path(path)
    doc = pymupdf.open(str(path))
    try:
        selected = _parse_pages(pages, len(doc))
        if selected is None:
            return "\n".join(page.get_text() for page in doc)
        if not selected:
            return ""
        return "\n".join(doc[i].get_text() for i in selected)
    finally:
        doc.close()
