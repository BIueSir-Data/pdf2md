# Methodology: where the token numbers come from

Every number in the README is an **estimate produced by this repository's own
code**, not a measurement from a provider's tokenizer. This document explains the
model so you can judge whether it fits your case and reproduce it yourself.

`pdf2md` prints the numbers that `pdf2md.tokens` computes:

- `estimate(text)` — text tokens
- `vision_tokens(pages)` — what the same pages would cost as images

## Text tokens

```python
CJK_CHARS_PER_TOKEN = 1.6
LATIN_CHARS_PER_TOKEN = 3.6

tokens = cjk_chars / 1.6 + latin_chars / 3.6
```

**Latin at 3.6 chars/token.** English prose under current BPE tokenizers lands
around 3.6–4.2 characters per token. Academic papers sit at the low end because
of long technical words, citation brackets like `[24]`, and LaTeX residue.
3.6 is deliberately conservative: it over-estimates slightly rather than
under-estimating cost.

**CJK at 1.6 chars/token.** Chinese, Japanese, and Korean text is far denser per
token — typically 1.3–1.8 characters per token for modern tokenizers. 1.6 is the
middle of that range. Hangul and kana are counted as CJK, not Latin.

**What this ignores.** Tables compress differently, code tokenizes badly, and
markdown punctuation (`#`, `|`, `**`) costs more than its character count
suggests. These effects are small relative to the decisions the estimate drives.

### How accurate is it?

Cross-checked on real documents: `DETR.pdf` has 67,860 characters and a true
token count in the 18–19k range for common tokenizers; the estimate gives 18.3k.
That is within a few percent, which is enough to answer "will this fit in
context?" but **not** enough to predict an invoice.

## Vision tokens

```python
tokens_per_page = (width / 28) * (height / 28)
```

Current multimodal APIs patch images on a 28-pixel grid. A letter/A4 page
rendered at 150 DPI (1224×1584) works out to `43.7 × 56.6 ≈ 2,472` tokens per
page.

This matches the published behaviour of vision APIs that bill roughly 1.1k
tokens for a 1024×1024 image: `1024/28 ≈ 36.6`, squared ≈ 1,340. The exact
constant varies by provider and by whether the image is downscaled, so treat
2,472 as a representative figure, not a promise.

The result is rounded per page, not per document, so cost stays exactly linear
in page count.

## The layout-loss guard uses the same token estimate

`to_markdown()` estimates the raw text layer and the produced Markdown, and
falls back to plain text when the latter keeps less than 70% of the former.

That threshold was calibrated on real papers rather than guessed:

| Case | Markdown / raw text |
|---|---|
| 42 real papers, normal cleanup | 87% – 100% |
| Two-line page, layout writer dropped a line | 53% |
| Single-paragraph page, layout writer returned nothing | 0% |

70% sits between those regimes with margin on both sides. The guard only fires
when the text layer is at least 12 tokens, so a nearly empty page cannot trigger
a pointless fallback.

Because the guard compares token estimates rather than characters, a document
that is dense in CJK triggers at the same relative point as an English one —
which matters, since CJK tokenizes about twice as densely.

## Why the "vs image" column matters more than the "before/after" columnIt is tempting to report token reduction as `markdown vs raw text layer`. That
comparison is misleading, and this project measured it to make the point:

| | chars | tokens |
|---|---|---|
| Raw text layer | 65,815 | 18,281 |
| Structured Markdown | 67,860 | 18,850 |

Structured conversion made it **3% bigger**. The win is not conversion — it is
(a) not using images, and (b) deleting the parts of the document that carry no
information. Reporting "we reduced tokens by 3%" would be honest and useless.
Reporting "18% of the image cost" describes the actual decision being made.

## Reproducing

```console
$ pdf2md info paper.pdf
pages     chars   tokens chars/pg  images  file
------------------------------------------------
   26     67860    18.3k     2610      3%  paper.pdf
```

```python
from pdf2md import estimate, vision_tokens

estimate(open("paper.md").read())   # text cost
vision_tokens(26)                   # image cost for the same document
```

## Correcting the estimates

If your provider's tokenizer differs materially, the constants are module-level
and easy to override:

```python
import pdf2md.tokens as t

t.LATIN_CHARS_PER_TOKEN = 4.0
t.VISION_PATCH_PX = 32
```

Or compute your own ratios against a real tokenizer and use this package only
for the conversion and cleaning, which do not depend on the estimate at all.
