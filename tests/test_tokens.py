"""Tests for token estimation."""

from __future__ import annotations

import pytest

from pdf2md.tokens import estimate, humanize, is_cjk, vision_tokens


class TestIsCjk:
    @pytest.mark.parametrize("char", ["中", "文", "あ", "ア", "한", "。", "，", "！"])
    def test_recognises_cjk(self, char: str) -> None:
        assert is_cjk(char) is True

    @pytest.mark.parametrize("char", ["a", "Z", "9", ".", " ", "-"])
    def test_rejects_latin(self, char: str) -> None:
        assert is_cjk(char) is False


class TestEstimate:
    def test_empty(self) -> None:
        assert estimate("") == 0

    def test_latin_is_about_one_token_per_three_and_a_half_chars(self) -> None:
        text = "a" * 360
        assert estimate(text) == 100

    def test_cjk_is_more_expensive_than_latin(self) -> None:
        # Same character count, very different token counts.
        assert estimate("中" * 100) > estimate("a" * 100)

    def test_mixed_text_sums_both_scripts(self) -> None:
        latin = "a" * 360          # 100 tokens
        cjk = "中" * 16            # 10 tokens
        assert estimate(latin + cjk) == 110


class TestVisionTokens:
    def test_scales_linearly_with_pages(self) -> None:
        assert vision_tokens(10) == 10 * vision_tokens(1)

    def test_one_page_is_plausible(self) -> None:
        # A 1224x1584 page is ~2.5k vision tokens at 28px patches.
        assert 2000 < vision_tokens(1) < 3000

    def test_zero_pages(self) -> None:
        assert vision_tokens(0) == 0

    def test_markdown_is_much_cheaper_than_pages(self) -> None:
        """The premise of the whole project, asserted so a regression fails loudly."""
        page = vision_tokens(1)
        # ~850 tokens of English Markdown is about one dense page of text.
        assert estimate("a" * 3060) < page / 2


class TestHumanize:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            (0, "0"),
            (999, "999"),
            (1000, "1.0k"),
            (18_400, "18.4k"),
            (2_500_000, "2.5M"),
        ],
    )
    def test_formats(self, value: int, expected: str) -> None:
        assert humanize(value) == expected
