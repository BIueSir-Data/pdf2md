"""PDF reconnaissance: how big is this document, and is it even text?"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .tokens import estimate

#: Below this many characters per page, a document is suspiciously empty.
EMPTY_PAGE_CHARS = 200
#: Above this fraction of page area covered by images, a document is suspiciously visual.
VISUAL_PAGE_COVERAGE = 0.30


@dataclass(frozen=True)
class PdfInfo:
    """What we learned about one PDF before converting it."""

    path: Path
    pages: int
    chars: int
    tokens: int
    chars_per_page: int
    image_coverage: float

    @property
    def needs_ocr(self) -> bool:
        """True when the file looks like scans or screenshots rather than a text layer.

        Both signals must agree: a slide deck exported to PDF can be mostly
        image *and* still carry a text layer, and a sparse text page can be
        image-free. Requiring both keeps the flag honest.
        """
        return (
            self.chars_per_page < EMPTY_PAGE_CHARS
            and self.image_coverage > VISUAL_PAGE_COVERAGE
        )


def probe(path: Path) -> PdfInfo:
    """Inspect ``path`` without converting it."""
    import pymupdf

    doc = pymupdf.open(str(path))
    try:
        pages = len(doc)
        texts: list[str] = []
        image_area = 0.0
        page_area = 0.0

        for page in doc:
            texts.append(page.get_text())
            page_area += page.rect.width * page.rect.height
            for block in page.get_text("dict")["blocks"]:
                if block.get("type") != 1:
                    continue
                x0, y0, x1, y1 = block["bbox"]
                image_area += max(0.0, x1 - x0) * max(0.0, y1 - y0)
    finally:
        doc.close()

    text = "".join(texts)
    coverage = min(1.0, image_area / page_area) if page_area else 0.0
    return PdfInfo(
        path=path,
        pages=pages,
        chars=len(text),
        tokens=estimate(text),
        chars_per_page=round(len(text) / pages) if pages else 0,
        image_coverage=round(coverage, 3),
    )


def collect(target: Path) -> list[Path]:
    """Expand a file-or-directory argument into a sorted list of PDFs."""
    if target.is_file():
        return [target] if target.suffix.lower() == ".pdf" else []
    if not target.is_dir():
        return []
    return sorted(p for p in target.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")
