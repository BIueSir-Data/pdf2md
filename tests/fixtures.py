"""Buildable PDF fixtures.

Fixtures are generated at test time rather than committed as binaries. That
keeps the repository small, avoids licensing questions about redistributing
someone else's paper, and makes each fixture's content visible in the test that
uses it.

All fixture text is ASCII on purpose. PyMuPDF's built-in Helvetica has no CJK
glyphs, so Chinese text inserted with it would be silently dropped; CJK handling
is covered by unit tests on the cleaners instead.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf

PAGE_W, PAGE_H = 595, 842          # A4 in points
MARGIN = 56

BODY = (
    "Object detection models usually predict boxes indirectly, defining "
    "surrogate regression problems over proposals and anchors. This paper "
    "removes those proxies and predicts the final set directly."
)

PARAGRAPHS = [
    "The first paragraph explains the problem setting and why the usual "
    "pipeline is indirect. Modern detectors depend on post-processing to "
    "collapse near-duplicate predictions.",
    "The second paragraph introduces the matching loss. A bipartite matching "
    "assigns each prediction to a distinct ground-truth object, which makes "
    "the loss permutation invariant.",
    "The third paragraph reports results on a standard benchmark. The model "
    "is competitive on large objects and weaker on small ones.",
    "The fourth paragraph discusses training stability. Longer schedules and "
    "auxiliary decoding losses turn out to be necessary.",
]


def _write_lines(page: pymupdf.Page, lines: list[tuple[str, float, bool]], x: float, y: float) -> float:
    """Write ``(text, size, bold)`` lines downward; return the final y."""
    for text, size, bold in lines:
        font = "hebo" if bold else "helv"
        page.insert_text((x, y), text, fontname=font, fontsize=size)
        y += size * 1.45
    return y


def simple_pdf(path: Path) -> Path:
    """A two-page paper-like PDF with headings and body text."""
    doc = pymupdf.open()
    for page_number in (1, 2):
        page = doc.new_page(width=PAGE_W, height=PAGE_H)
        y = MARGIN + 20
        if page_number == 1:
            y = _write_lines(page, [("A Direct Approach to Set Prediction", 16, True)], MARGIN, y)
            y += 10
            y = _write_lines(page, [("1 Introduction", 12, True)], MARGIN, y)
            y += 4
            y = _write_lines(page, [(BODY, 10, False)], MARGIN, y)
            y += 12
            y = _write_lines(page, [("2 Method", 12, True)], MARGIN, y)
            y += 4
        for para in PARAGRAPHS:
            if y > PAGE_H - MARGIN - 60:
                break
            y = _write_lines(page, [(para, 10, False)], MARGIN, y)
            y += 8
    doc.save(str(path))
    doc.close()
    return path


def two_column_pdf(path: Path) -> Path:
    """A one-page PDF whose left and right columns must not be interleaved."""
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    col_w = (PAGE_W - 2 * MARGIN) // 2
    for index in range(6):
        page.insert_text(
            (MARGIN, MARGIN + 20 + index * 16),
            f"Left column line {index}: the quick brown fox jumps over the lazy dog.",
            fontname="helv", fontsize=9,
        )
        page.insert_text(
            (MARGIN + col_w + 20, MARGIN + 20 + index * 16),
            f"Right column line {index}: a completely different sentence sits here.",
            fontname="helv", fontsize=9,
        )
    doc.save(str(path))
    doc.close()
    return path


def header_footer_pdf(path: Path, pages: int = 4) -> Path:
    """A PDF that repeats a running head and a page number on every page."""
    doc = pymupdf.open()
    for page_index in range(pages):
        page = doc.new_page(width=PAGE_W, height=PAGE_H)
        page.insert_text((MARGIN, 30), "Journal of Repetitive Layouts, Vol. 7",
                         fontname="helv", fontsize=8)
        page.insert_text((MARGIN, 120), f"Body text unique to page {page_index + 1}.",
                         fontname="helv", fontsize=10)
        page.insert_text((PAGE_W / 2, PAGE_H - 30), str(page_index + 1),
                         fontname="helv", fontsize=9)
    doc.save(str(path))
    doc.close()
    return path


def references_pdf(path: Path) -> Path:
    """A PDF whose last section is a long reference list."""
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    y = _write_lines(page, [("4 Conclusion", 12, True)], MARGIN, MARGIN + 20)
    y = _write_lines(page, [("The method is simple and effective.", 10, False)], MARGIN, y + 8)
    y = _write_lines(page, [("References", 12, True)], MARGIN, y + 30)
    for index in range(1, 16):
        y = _write_lines(
            page,
            [(f"[{index}] A. Author. A paper title that nobody reads. Proceedings, 20{index:02d}.", 8, False)],
            MARGIN,
            y,
        )
    doc.save(str(path))
    doc.close()
    return path


def _grey_png_bytes(width: int, height: int, bands: int = 12) -> bytes:
    """Build a small greyscale PNG with horizontal bands, using only stdlib.

    A PNG is a signature, an IHDR chunk, an IDAT chunk holding zlib-compressed
    scanlines (each prefixed with a filter byte), and IEND. Encoding one by hand
    keeps the test suite free of Pillow, which is not a project dependency —
    importing it here made these tests pass on a developer machine and fail in
    CI.
    """
    import struct
    import zlib

    raw = bytearray()
    band_height = max(1, height // (bands * 2))
    for y in range(height):
        raw.append(0)                       # filter type: none
        dark = (y // band_height) % 2 == 0
        for _ in range(width):
            value = 40 if dark else 248
            raw.extend((value, value, value))

    def chunk(tag: bytes, payload: bytes) -> bytes:
        body = tag + payload
        return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)   # 8-bit truecolour
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )


def scanned_pdf(path: Path) -> Path:
    """A PDF whose page is one embedded raster image with no text layer.

    This is what a real scan looks like: pixels, not vector art. Drawing a
    rectangle instead would not exercise the image-detection path, because
    PyMuPDF reports vector drawings separately from image blocks.
    """
    png = _grey_png_bytes(600, 800)

    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_image(page.rect, stream=png)
    doc.save(str(path))
    doc.close()
    return path


def table_pdf(path: Path) -> Path:
    """A PDF containing a ruled table."""
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    rows = [
        ["Model", "Params", "Score"],
        ["Baseline", "41M", "42.0"],
        ["Ours", "43M", "44.3"],
    ]
    x0, y0, cell_w, cell_h = MARGIN, MARGIN + 40, 160, 24
    for row_index, row in enumerate(rows):
        for col_index, value in enumerate(row):
            x = x0 + col_index * cell_w
            y = y0 + row_index * cell_h
            page.draw_rect(pymupdf.Rect(x, y, x + cell_w, y + cell_h), width=0.7)
            page.insert_text((x + 4, y + 16), value, fontname="helv", fontsize=9)
    doc.save(str(path))
    doc.close()
    return path


def sparse_pdf(path: Path) -> Path:
    """A page with only two short lines.

    The layout model tends to classify sparse pages badly: in testing it kept
    only the second line and dropped the first. This fixture pins that case so
    the fallback guard stays in place.
    """
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_text((72, 72), "Hello from the smoke test.", fontname="helv", fontsize=12)
    page.insert_text((72, 100), "A second line of body text.", fontname="helv", fontsize=12)
    doc.save(str(path))
    doc.close()
    return path


def one_line_pdf(path: Path) -> Path:
    """A page with a single line of text.

    The layout model returned an empty document for this, which is how the CI
    wheel smoke test caught a real bug.
    """
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page.insert_text((72, 72), "Hello from the smoke test.", fontname="helv", fontsize=12)
    doc.save(str(path))
    doc.close()
    return path


def paragraph_pdf(path: Path) -> Path:
    """A page holding a single flowing paragraph with no heading."""
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    text = " ".join(["word"] * 60)
    page.insert_textbox(
        pymupdf.Rect(MARGIN, MARGIN, PAGE_W - MARGIN, PAGE_H - MARGIN),
        text, fontname="helv", fontsize=11,
    )
    doc.save(str(path))
    doc.close()
    return path
