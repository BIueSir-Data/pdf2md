"""Tests for Markdown cleanup.

These run on hand-written Markdown rather than converted PDFs so the expected
behaviour is spelled out in the test itself.
"""

from __future__ import annotations

from pdf2md.clean import (
    REFERENCE_HEADING,
    clean,
    html_tables_to_pipe,
    strip_references,
)


class TestReferenceHeadings:
    def test_detects_common_english_headings(self) -> None:
        for heading in ("# References", "## Bibliography", "# Works Cited", "# Literature Cited"):
            assert REFERENCE_HEADING.search(heading + "\n"), heading

    def test_detects_chinese_headings(self) -> None:
        for heading in ("# 参考文献", "## 引用文献", "# 参考资料"):
            assert REFERENCE_HEADING.search(heading + "\n"), heading

    def test_tolerates_trailing_space_and_bold(self) -> None:
        """The Markdown writer emits '# **References** ' with a trailing space."""
        assert REFERENCE_HEADING.search("# **References** \n")
        # Bold without a heading marker is a paragraph, not a heading.
        assert not REFERENCE_HEADING.search("**REFERENCES**  \n")

    def test_ignores_inline_mentions(self) -> None:
        assert not REFERENCE_HEADING.search("We compare against references in Section 2.\n")


class TestStripReferences:
    def test_cuts_trailing_list(self) -> None:
        md = "# Conclusion\n\nAll good.\n\n# References\n\n[1] Someone. Something. 2020.\n"
        out = strip_references(md)
        assert "[1]" not in out
        assert "All good." in out

    def test_keeps_appendix_after_references(self) -> None:
        """Papers commonly put appendices after the reference list."""
        md = (
            "# Conclusion\n\nDone.\n\n"
            "# References\n\n[1] Someone. Something. 2020.\n\n"
            "# A Appendix\n\nExtra proofs live here.\n"
        )
        out = strip_references(md)
        assert "[1]" not in out
        assert "A Appendix" in out
        assert "Extra proofs live here." in out

    def test_multiple_heading_levels_do_not_end_the_list(self) -> None:
        md = "# References\n\n[1] A.\n\n## Subsection\n\n[2] B.\n"
        out = strip_references(md)
        assert "[1]" not in out and "[2]" not in out

    def test_noop_without_references(self) -> None:
        md = "# Intro\n\nJust text.\n"
        assert strip_references(md) == md

    def test_keeps_a_body_discussion_that_mentions_references(self) -> None:
        md = "# 2 Related work\n\nWe follow the references in [3].\n\n# 3 Method\n\nOurs.\n"
        assert strip_references(md) == md

    def test_last_heading_wins(self) -> None:
        md = (
            "# References\n\n[1] Early list.\n\n"
            "# Appendix\n\nStuff.\n\n"
            "# References\n\n[9] Late list.\n"
        )
        out = strip_references(md)
        assert "[9]" not in out
        assert out.count("References") == 1


class TestHtmlTables:
    def test_converts_to_pipe_table(self) -> None:
        html = "<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>"
        out = html_tables_to_pipe(html)
        assert "| A | B |" in out
        assert "| --- | --- |" in out
        assert "| 1 | 2 |" in out

    def test_escapes_pipes_inside_cells(self) -> None:
        html = "<table><tr><td>a|b</td></tr></table>"
        assert r"a\|b" in html_tables_to_pipe(html)

    def test_ragged_rows_are_padded(self) -> None:
        html = "<table><tr><td>a</td><td>b</td></tr><tr><td>c</td></tr></table>"
        out = html_tables_to_pipe(html)
        assert out.splitlines()[-1] == "| c |  |"

    def test_empty_table_disappears(self) -> None:
        assert html_tables_to_pipe("<table></table>") == ""


class TestClean:
    def test_removes_image_placeholders(self) -> None:
        md = "Text\n\n![](images/fig1.png)\n\nMore text\n"
        assert "images/fig1.png" not in clean(md)

    def test_removes_picture_text_markers(self) -> None:
        md = "<!-- Start of picture text -->\n1 2 3\n<!-- End of picture text -->\nBody\n"
        out = clean(md)
        assert "picture text" not in out
        assert "Body" in out

    def test_removes_supsub_tags_but_keeps_text(self) -> None:
        assert clean("E = mc<sup>2</sup>") == "E = mc2"

    def test_can_keep_supsub(self) -> None:
        md = "E = mc<sup>2</sup>"
        assert "<sup>" in clean(md, strip_supsub=False)

    def test_collapses_blank_runs(self) -> None:
        assert clean("a\n\n\n\n\nb") == "a\n\nb"

    def test_drops_repeated_running_head(self) -> None:
        page = "Journal of Repetitive Layouts, Vol. 7\n\nBody {}\n"
        md = "\n".join(page.format(i) for i in range(5))
        out = clean(md)
        assert "Journal of Repetitive" not in out
        assert out.count("Body") == 5

    def test_drops_bare_page_numbers(self) -> None:
        md = "Text one\n\n12\n\nText two\n\n13\n"
        out = clean(md)
        assert "\n12\n" not in out
        assert "\n13\n" not in out
        assert "Text one" in out and "Text two" in out

    def test_strips_page_number_glued_to_a_paragraph(self) -> None:
        """Two-column merges leave the folio as the paragraph's first token."""
        md = "First column text.\n\n12 The second column continues the sentence.\n"
        out = clean(md)
        assert out.split("\n\n")[-1].startswith("The second column")

    def test_keeps_numbered_list_items(self) -> None:
        md = "Steps:\n\n1. First step\n\n2. Second step\n\n3. Third step\n"
        out = clean(md)
        assert "1. First step" in out
        assert "2. Second step" in out

    def test_keeps_headings_even_when_repeated(self) -> None:
        """A repeated line that starts with '#' is structure, not a running head."""
        md = "# 1 Introduction\n\nBody\n\n# 1 Introduction\n\nBody\n\n# 1 Introduction\n\nBody\n"
        assert clean(md).count("# 1 Introduction") == 3

    def test_can_disable_running_head_removal(self) -> None:
        md = "Running head\n\nBody\n\n" * 4
        assert "Running head" in clean(md, strip_running_heads=False)

    def test_drop_references_flag(self) -> None:
        md = "# Body\n\nText.\n\n# References\n\n[1] A.\n"
        assert "[1]" not in clean(md, drop_references=True)
        assert "[1]" in clean(md, drop_references=False)

    def test_handles_crlf(self) -> None:
        assert clean("a\r\n\r\nb") == "a\n\nb"
