"""Tests for chunking and digests."""

from __future__ import annotations

import pytest

from pdf2md.chunks import chunk, digest, sections
from pdf2md.tokens import estimate

LONG_DOC = "\n\n".join(
    f"# Section {i}\n\n" + ("This paragraph talks about the subject in some detail. " * 20)
    for i in range(1, 9)
)


class TestSections:
    def test_splits_at_headings(self) -> None:
        parts = sections("# A\n\nbody a\n\n# B\n\nbody b")
        assert [h for h, _ in parts] == ["# A", "# B"]
        assert parts[0][1] == "body a"

    def test_keeps_preamble(self) -> None:
        parts = sections("intro text\n\n# A\n\nbody")
        assert parts[0] == ("", "intro text")

    def test_empty_input(self) -> None:
        assert sections("") == []


class TestChunk:
    def test_respects_budget(self) -> None:
        pieces = chunk(LONG_DOC, budget=200)
        assert pieces
        for piece in pieces:
            # One paragraph larger than the budget is allowed to overshoot, but
            # whole sections must not.
            assert estimate(piece) <= 400

    def test_joins_wipe_nothing(self) -> None:
        pieces = chunk(LONG_DOC, budget=500)
        combined = "".join(pieces)
        for marker in ("Section 1", "Section 4", "Section 8"):
            assert marker in combined

    def test_single_small_section_stays_one_piece(self) -> None:
        assert len(chunk("# A\n\nshort body", budget=10_000)) == 1

    def test_empty_input_yields_no_pieces(self) -> None:
        assert chunk("", budget=100) == []

    def test_rejects_non_positive_budget(self) -> None:
        with pytest.raises(ValueError, match="budget must be positive"):
            chunk("text", budget=0)

    def test_prefers_heading_boundaries(self) -> None:
        # Sections must be big enough that joining them exceeds the budget.
        doc = "# Alpha\n\n" + "alpha " * 60 + "\n\n# Beta\n\n" + "beta " * 60
        pieces = chunk(doc, budget=80)
        assert any(piece.startswith("# Beta") for piece in pieces)

    def test_oversized_single_section_is_split(self) -> None:
        one_section = "# Huge\n\n" + "\n\n".join("word " * 60 for _ in range(10))
        pieces = chunk(one_section, budget=100)
        assert len(pieces) > 1


class TestDigest:
    def test_keeps_headings(self) -> None:
        out = digest("# A\n\nfirst. second.\n\n# B\n\nthird. fourth.")
        assert "# A" in out and "# B" in out

    def test_keeps_first_sentence_only(self) -> None:
        out = digest("# A\n\nfirst sentence here. second sentence here.")
        assert "first sentence here." in out
        assert "second sentence here." not in out

    def test_is_shorter_than_the_source(self) -> None:
        assert estimate(digest(LONG_DOC)) < estimate(LONG_DOC)

    def test_skips_table_rows(self) -> None:
        out = digest("# A\n\n| a | b |\n\nreal sentence.")
        assert "| a | b |" not in out
        assert "real sentence." in out

    def test_handles_chinese_sentences(self) -> None:
        out = digest("# 一\n\n这是第一句。这是第二句。")
        assert "这是第一句。" in out
        assert "这是第二句。" not in out

    def test_empty_input(self) -> None:
        assert digest("") == ""
