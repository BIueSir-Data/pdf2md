"""Tests for PDF inspection and conversion.

These run real PDFs built by ``fixtures.py``, so they exercise the PyMuPDF
integration rather than mocking it.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pdf2md.convert import to_markdown, to_text
from pdf2md.probe import collect, probe


class TestProbe:
    def test_counts_pages_and_text(self, simple: Path) -> None:
        info = probe(simple)
        assert info.pages == 2
        assert info.chars > 500
        assert info.chars_per_page > 100

    def test_text_pdf_is_not_flagged_as_scan(self, simple: Path) -> None:
        assert probe(simple).needs_ocr is False

    def test_image_only_pdf_is_flagged_as_scan(self, scanned: Path) -> None:
        info = probe(scanned)
        assert info.chars == 0
        assert info.needs_ocr is True

    def test_image_coverage_is_a_fraction(self, scanned: Path) -> None:
        coverage = probe(scanned).image_coverage
        assert 0.0 <= coverage <= 1.0
        assert coverage > 0.5

    def test_token_estimate_tracks_content(self, simple: Path, scanned: Path) -> None:
        assert probe(simple).tokens > 0
        assert probe(scanned).tokens == 0


class TestCollect:
    def test_single_file(self, simple: Path) -> None:
        assert collect(simple) == [simple]

    def test_directory_is_recursive(self, tmp_path: Path) -> None:
        nested = tmp_path / "a" / "b"
        nested.mkdir(parents=True)
        (nested / "x.pdf").write_bytes(b"%PDF-1.4")
        (tmp_path / "y.pdf").write_bytes(b"%PDF-1.4")
        (tmp_path / "z.txt").write_text("not a pdf")
        found = collect(tmp_path)
        assert [p.name for p in found] == ["x.pdf", "y.pdf"]

    def test_missing_path(self, tmp_path: Path) -> None:
        assert collect(tmp_path / "nope") == []

    def test_non_pdf_file(self, tmp_path: Path) -> None:
        other = tmp_path / "notes.txt"
        other.write_text("hello")
        assert collect(other) == []


class TestToMarkdown:
    def test_returns_structured_markdown(self, simple: Path) -> None:
        result = to_markdown(simple)
        assert result.engine == "pymupdf4llm"
        assert "Introduction" in result.markdown
        assert len(result.markdown) > 300

    def test_page_range_limits_output(self, simple: Path) -> None:
        everything = to_markdown(simple).markdown
        first_only = to_markdown(simple, pages="1-1").markdown
        assert len(first_only) < len(everything)

    def test_invalid_page_range(self, simple: Path) -> None:
        with pytest.raises(ValueError, match="invalid page range"):
            to_markdown(simple, pages="not-a-range")

    def test_empty_page_range(self, simple: Path) -> None:
        with pytest.raises(ValueError, match="empty page range"):
            to_markdown(simple, pages="5-9")

    def test_two_column_keeps_columns_apart(self, two_column: Path) -> None:
        """Interleaving the columns is the classic two-column extraction bug."""
        text = to_markdown(two_column).markdown
        first_left = text.find("Left column line 0")
        first_right = text.find("Right column line 0")
        assert first_left != -1 and first_right != -1
        # Whole left column should come before the right one, not alternate.
        assert text.count("Left column") == 6
        assert text.count("Right column") == 6
        last_left = text.rfind("Left column line 5")
        assert first_right > last_left

    def test_table_survives(self, table: Path) -> None:
        text = to_markdown(table).markdown
        assert "Baseline" in text and "44.3" in text


class TestLayoutLossFallback:
    """The layout writer can silently discard body text on sparse pages.

    Regression: converting a two-line PDF kept only the second line, a
    single-paragraph page produced an empty file, and a one-line PDF produced an
    empty file. All three are content loss, which is worse than losing
    structure, so the converter falls back to the raw text.

    The single-line case is why the guard checks for *empty output* before it
    compares sizes: a one-line page is only a few tokens, so a length-ratio
    threshold alone lets it slip through and ship an empty file.
    """

    def test_single_line_page_is_not_empty(self, one_line: Path) -> None:
        result = to_markdown(one_line)
        assert "Hello from the smoke test" in result.markdown

    def test_sparse_page_keeps_both_lines(self, sparse: Path) -> None:
        result = to_markdown(sparse)
        assert "Hello from the smoke test" in result.markdown
        assert "A second line of body text" in result.markdown

    def test_sparse_page_reports_fallback_engine(self, sparse: Path) -> None:
        assert to_markdown(sparse).engine.startswith("fallback-")

    def test_single_paragraph_page_is_not_empty(self, paragraph: Path) -> None:
        result = to_markdown(paragraph)
        assert result.markdown.strip()
        assert "word" in result.markdown

    def test_structured_document_does_not_fall_back(self, simple: Path) -> None:
        """The guard must not fire on ordinary documents."""
        assert to_markdown(simple).engine == "pymupdf4llm"

    def test_fallback_can_be_disabled(self, sparse: Path) -> None:
        result = to_markdown(sparse, allow_fallback=False)
        assert result.engine == "pymupdf4llm"


class TestToText:
    def test_extracts_plain_text(self, simple: Path) -> None:
        text = to_text(simple)
        assert "Introduction" in text
        assert "#" not in text.splitlines()[0]

    def test_scan_yields_nothing(self, scanned: Path) -> None:
        assert to_text(scanned).strip() == ""

    def test_page_range(self, simple: Path) -> None:
        first = to_text(simple, pages="1-1")
        assert "Introduction" in first
