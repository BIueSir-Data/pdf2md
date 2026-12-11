"""pdf2md: turn PDFs into token-efficient Markdown for AI reading.

Why this exists: a page rendered as an image costs a vision model roughly 2.5k
tokens, while the same page as Markdown costs about 850. Conversion alone barely
changes that ratio; deleting running heads, image placeholders, and reference
lists is what actually saves tokens.

Library use::

    from pathlib import Path

    from pdf2md import Options, convert_file

    options = Options(output=Path("out"), digest=True, chunk=True)
    report = convert_file(Path("paper.pdf"), options)
    print(report.markdown_tokens, "tokens")

For a directory, call :func:`convert_file` per file, or use the ``pdf2md``
command.
"""

from __future__ import annotations

__version__ = "0.1.0"

from .chunks import chunk, digest
from .clean import clean, strip_references
from .convert import ConversionResult, to_markdown, to_text
from .pipeline import Options, Report, convert_file
from .probe import PdfInfo, collect, probe
from .tokens import estimate, vision_tokens

__all__ = [
    "__version__",
    "ConversionResult",
    "Options",
    "PdfInfo",
    "Report",
    "chunk",
    "clean",
    "collect",
    "convert_file",
    "digest",
    "estimate",
    "probe",
    "strip_references",
    "to_markdown",
    "to_text",
    "vision_tokens",
]
