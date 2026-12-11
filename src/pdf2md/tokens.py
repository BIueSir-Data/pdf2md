"""Token estimation.

The numbers this module produces are heuristics for *decisions* (should I read
this chunk?) and for *reporting*, not billing figures. They are calibrated
against two observations measured on real papers:

* Latin prose (English academic papers) runs ~3.6 characters per token.
* CJK text runs ~1.6 characters per token.

A page rendered as an image and fed to a vision model is estimated with the
28-pixel patch convention shared by current multimodal APIs, which works out to
roughly 1.3k-2.5k tokens per page depending on resolution.
"""

from __future__ import annotations

#: Characters per token for CJK text.
CJK_CHARS_PER_TOKEN = 1.6
#: Characters per token for Latin-script text.
LATIN_CHARS_PER_TOKEN = 3.6
#: Patch size used by multimodal vision tokenizers.
VISION_PATCH_PX = 28


def is_cjk(ch: str) -> bool:
    """Return True for characters that tokenize at roughly a token each.

    Covers CJK ideographs, Japanese kana, Hangul, CJK punctuation, and the
    fullwidth forms that often appear in Chinese and Japanese text. Excluded
    deliberately: Latin, Greek, Cyrillic, and digits, which tokenize at the
    cheaper Latin rate.
    """
    o = ord(ch)
    return (
        0x3000 <= o <= 0x303F      # CJK punctuation
        or 0x3040 <= o <= 0x30FF   # Hiragana + Katakana
        or 0x3130 <= o <= 0x318F   # Hangul compatibility Jamo
        or 0x3400 <= o <= 0x4DBF   # CJK Unified Ideographs Extension A
        or 0x4E00 <= o <= 0x9FFF   # CJK Unified Ideographs
        or 0xAC00 <= o <= 0xD7AF   # Hangul syllables
        or 0xF900 <= o <= 0xFAFF   # CJK Compatibility Ideographs
        or 0xFF00 <= o <= 0xFFEF   # Halfwidth and Fullwidth forms
        or 0x20000 <= o <= 0x2FA1F  # CJK Extension B-F
    )


def estimate(text: str) -> int:
    """Estimate the token count of ``text``.

    Counts CJK and non-CJK characters separately because a single character of
    Chinese costs about 2.25x as many tokens as a character of English.
    """
    if not text:
        return 0
    cjk = sum(1 for c in text if is_cjk(c))
    latin = len(text) - cjk
    return int(cjk / CJK_CHARS_PER_TOKEN + latin / LATIN_CHARS_PER_TOKEN)


def vision_tokens(pages: int, width: int = 1224, height: int = 1584) -> int:
    """Estimate the cost of sending ``pages`` rendered pages to a vision model.

    Defaults correspond to a letter/A4 page rendered at 150 DPI, which is the
    resolution most pipelines use before downscaling.

    The result is *per-page* rounded, so cost stays exactly linear in the page
    count: ``vision_tokens(10) == 10 * vision_tokens(1)``.
    """
    if pages <= 0:
        return 0
    per_page = int((width / VISION_PATCH_PX) * (height / VISION_PATCH_PX))
    return pages * per_page


def humanize(n: int) -> str:
    """Format a token count compactly (``18400`` -> ``18.4k``)."""
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(n)


def ratio(part: int, whole: int) -> float:
    """Return ``part / whole`` as a fraction, tolerating a zero denominator."""
    return part / whole if whole else 0.0
