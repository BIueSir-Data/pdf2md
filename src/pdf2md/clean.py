"""Markdown cleanup: the part that actually removes tokens.

Converting a born-digital PDF to Markdown barely changes its token count. On a
26-page paper the structured Markdown came out ~3% *larger* than the raw text
layer, because formulas, ``<sup>`` tags, and image placeholders are pure
overhead. What saves tokens is what we delete afterwards:

* repeated page headers and footers, which a two-column paper repeats on every
  page (a 26-page paper wastes ~26 copies of its own running head)
* bare page numbers
* image placeholders and picture-text comments, which the model cannot use
* ``<sup>``/``<sub>`` markup
* the reference list, which is typically 20-40% of an academic PDF and almost
  never needed to understand the argument
"""

from __future__ import annotations

import re
from collections import Counter

_MD_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
_PICTURE_TEXT = re.compile(r"<!--\s*(?:Start|End) of picture text\s*-->", re.IGNORECASE)
_BR = re.compile(r"<br\s*/?>", re.IGNORECASE)
_SUPSUB = re.compile(r"</?su[pb]>", re.IGNORECASE)
_PAGE_NUMBER = re.compile(r"^\s*(?:page\s*)?[-–—]?\s*\d{1,4}\s*[-–—]?\s*$", re.IGNORECASE)
_NUMERIC_PREFIX = re.compile(r"^\s*[-–—]?\s*\d{1,4}\s*(.+)$")
_HTML_TABLE = re.compile(r"<table\b[^>]*>(.*?)</table>", re.DOTALL | re.IGNORECASE)
_ROW = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.DOTALL | re.IGNORECASE)
_CELL = re.compile(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", re.DOTALL | re.IGNORECASE)
_TAG = re.compile(r"<[^>]+>")

#: Headings that start a reference list, in the languages we care about.
#: Trailing whitespace is tolerated on purpose: the Markdown writer emits
#: ``# **References** `` with a trailing space, which a stricter pattern misses.
REFERENCE_HEADING = re.compile(
    r"^[ \t]*#{1,6}[ \t]*\**[ \t]*"
    r"(?:references?|bibliography|works[ \t]+cited|literature[ \t]+cited|"
    r"参考文献|引用文献|参考资料)"
    r"[ \t]*\**[ \t]*$",
    re.IGNORECASE | re.MULTILINE,
)

#: Any H1 heading, used to decide whether a reference list is really trailing.
_TOP_LEVEL_HEADING = re.compile(r"^#\s+\S", re.MULTILINE)

#: Lines starting with these are structural and must never be treated as running heads.
_STRUCTURE_PREFIXES = ("#", "|", "-", "*", ">", "```", "    ")


def strip_references(md: str) -> str:
    """Remove the reference list, keeping anything that follows it.

    Only the list itself is cut: from the reference heading up to the next
    top-level heading, or to the end of the document when the list is last.
    Papers often put an appendix *after* the references, and cutting "from the
    reference heading to the end of the file" silently deletes that appendix.

    When the document has several reference-looking headings, the last one wins,
    so a paper that discusses related references in its body keeps that
    discussion.
    """
    candidates = list(REFERENCE_HEADING.finditer(md))
    if not candidates:
        return md

    candidate = candidates[-1]
    following = _TOP_LEVEL_HEADING.search(md, candidate.end())
    end = following.start() if following else len(md)
    kept = (md[: candidate.start()] + "\n\n" + md[end:]).strip()
    return re.sub(r"\n{3,}", "\n\n", kept)


def html_tables_to_pipe(md: str) -> str:
    """Rewrite HTML tables as pipe tables.

    ``<td>``-heavy tables cost two to three times the tokens of the equivalent
    pipe table and most models read the pipe form just as well.
    """

    def convert(match: re.Match[str]) -> str:
        rows = _ROW.findall(match.group(1))
        grid: list[list[str]] = []
        for row in rows:
            cells = [
                _TAG.sub("", cell).strip().replace("|", r"\|")
                for cell in _CELL.findall(row)
            ]
            if any(cells):
                grid.append(cells)
        if not grid:
            return ""
        width = max(len(row) for row in grid)
        grid = [row + [""] * (width - len(row)) for row in grid]
        lines = [
            "| " + " | ".join(grid[0]) + " |",
            "| " + " | ".join(["---"] * width) + " |",
        ]
        lines.extend("| " + " | ".join(row) + " |" for row in grid[1:])
        return "\n".join(lines)

    return _HTML_TABLE.sub(convert, md)


def _drop_repeated_lines(lines: list[str]) -> list[str]:
    """Drop short lines that repeat many times, i.e. running headers and footers."""
    stripped = [line.strip() for line in lines]
    counts = Counter(line for line in stripped if 3 <= len(line) <= 120)
    repeated = {
        line
        for line, count in counts.items()
        if count >= 3
        and not line.startswith(_STRUCTURE_PREFIXES)
        and not re.match(r"^\d+\.\s", line)   # numbered list items
        and not line.startswith(("**", "![", "_"))
    }
    if not repeated:
        return lines
    return [
        raw
        for raw, line in zip(lines, stripped, strict=False)
        if line not in repeated and not (line and _PAGE_NUMBER.match(line))
    ]


def _strip_leading_page_number(lines: list[str]) -> list[str]:
    """Remove a page number glued to the front of the first line after a break.

    Two-column pages get merged into one paragraph, where the previous page's
    folio ends up as the first token: ``12 The second column starts here``.
    """
    out: list[str] = []
    previous_blank = True
    for line in lines:
        stripped = line.strip()
        if not stripped:
            previous_blank = True
            out.append(line)
            continue
        if previous_blank and not stripped.startswith(_STRUCTURE_PREFIXES):
            match = _NUMERIC_PREFIX.match(stripped)
            if match and not re.match(r"^\d{1,4}[.)]\s", stripped):
                stripped = match.group(1).lstrip()
        previous_blank = False
        out.append(stripped)
    return out


def clean(
    md: str,
    *,
    strip_running_heads: bool = True,
    strip_supsub: bool = True,
    drop_references: bool = False,
) -> str:
    """Clean up converted Markdown for token efficiency.

    Args:
        md: Markdown produced by the converter.
        strip_running_heads: Remove repeated headers/footers and page numbers.
        strip_supsub: Remove ``<sup>``/``<sub>`` tags while keeping their text.
        drop_references: Also cut a trailing reference list.

    Returns:
        The cleaned Markdown.
    """
    md = md.replace("\r\n", "\n").replace("\r", "\n")
    md = _MD_IMAGE.sub("", md)
    md = _HTML_IMAGE.sub("", md)
    md = _PICTURE_TEXT.sub("", md)
    md = _BR.sub(" ", md)
    if strip_supsub:
        md = _SUPSUB.sub("", md)

    lines = md.split("\n")
    if strip_running_heads:
        lines = _strip_leading_page_number(_drop_repeated_lines(lines))

    out: list[str] = []
    blank = 0
    for line in lines:
        line = line.rstrip()
        if line:
            blank = 0
            out.append(line)
        else:
            blank += 1
            if blank <= 1:
                out.append("")

    text = html_tables_to_pipe("\n".join(out).strip())
    text = re.sub(r"\n{3,}", "\n\n", text)
    if drop_references:
        text = strip_references(text)
    return text
