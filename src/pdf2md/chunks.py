"""Chunking and digests: read part of a document instead of all of it.

Two strategies let an agent stay cheap on long documents:

* :func:`digest` keeps headings and the first sentence of every paragraph, so a
  model can decide whether the document is worth reading at all.
* :func:`chunk` splits the body at heading boundaries into budget-sized pieces,
  so a model can fetch only the section it needs.
"""

from __future__ import annotations

import re

from .tokens import estimate

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
#: Sentence boundaries for CJK terminal punctuation and Latin terminators.
_SENTENCE_END = re.compile(r"(?<=[。！？；])|(?<=[.!?])\s+")


def sections(md: str) -> list[tuple[str, str]]:
    """Split Markdown into ``(heading, body)`` pairs at heading boundaries.

    The text before the first heading becomes a pair with an empty heading.
    """
    parts: list[tuple[str, str]] = []
    heading = ""
    body: list[str] = []
    for line in md.split("\n"):
        if _HEADING.match(line):
            if body or heading:
                parts.append((heading, "\n".join(body).strip()))
            heading = line.strip()
            body = []
        else:
            body.append(line)
    if body or heading:
        parts.append((heading, "\n".join(body).strip()))
    return [(h, b) for h, b in parts if h or b]


def digest(md: str) -> str:
    """Keep every heading and the first sentence of every paragraph."""
    out: list[str] = []
    for heading, body in sections(md):
        if heading:
            out.append(heading)
        for para in body.split("\n\n"):
            para = para.strip()
            if not para or para.startswith(("|", "```")):
                continue
            first = _SENTENCE_END.split(para, maxsplit=1)[0].strip()
            if first:
                out.append(first)
    return "\n\n".join(out)


def _split_oversized(text: str, budget: int) -> tuple[str, str]:
    """Split ``text`` at a paragraph boundary near ``budget`` tokens.

    Returns ``(head, tail)``; ``tail`` is empty when the text fits.
    """
    if estimate(text) <= budget:
        return text, ""
    acc: list[str] = []
    consumed = 0
    for para in text.split("\n\n"):
        cost = estimate(para)
        if acc and consumed + cost > budget:
            break
        acc.append(para)
        consumed += cost
    if not acc:
        return "", text
    head = "\n\n".join(acc)
    return head, text[len(head):].lstrip()


def chunk(md: str, budget: int = 8000) -> list[str]:
    """Split Markdown into pieces of at most ``budget`` estimated tokens.

    Cuts prefer heading boundaries; a single section larger than the budget is
    split further at paragraph boundaries, and a single paragraph larger than
    the budget is split by words as a last resort.

    Args:
        md: Markdown to split.
        budget: Soft token ceiling per piece. Must be positive.

    Returns:
        A list of non-empty Markdown pieces.
    """
    if budget <= 0:
        raise ValueError("budget must be positive")

    pieces: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            pieces.append(current.strip())
        current = ""

    for heading, body in sections(md):
        piece = f"{heading}\n{body}".strip() if heading else body.strip()
        if not piece:
            continue
        if current and estimate(current) + estimate(piece) > budget:
            flush()
        current = f"{current}\n\n{piece}".strip() if current else piece
        while estimate(current) > budget:
            head, tail = _split_oversized(current, budget)
            if head:
                pieces.append(head.strip())
            current = tail
    flush()
    return pieces
