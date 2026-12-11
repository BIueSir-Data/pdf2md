# pdf2md — token-efficient PDF → Markdown for AI reading

[![test](https://github.com/BIueSir-Data/pdf2md/actions/workflows/test.yml/badge.svg)](https://github.com/BIueSir-Data/pdf2md/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/pdf2md-tokens)](https://pypi.org/project/pdf2md-tokens/)
[![Python](https://img.shields.io/pypi/pyversions/pdf2md-tokens)](https://pypi.org/project/pdf2md-tokens/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Convert PDFs into Markdown that costs an LLM **1/7th as many tokens** as sending
the pages as images — and, when you only need the gist, **1/14th**.

No GPU. No model download. No API key. Roughly 0.2–0.5 s per page on a laptop CPU.

```console
$ pdf2md info papers/          # what would reading all this cost?
$ pdf2md batch papers/ --slim  # convert, digest, and chunk everything
```

---

## The problem this solves

Feeding a PDF to a model as page images is the most expensive way to read it.
A 26-page paper rendered at 150 DPI is ~2,470 vision tokens per page, so
**~64k tokens** — and you cannot grep it, quote it precisely, or feed it to a
text-only model.

Converting to Markdown changes the cost basis entirely. But here is the detail
that most tools get wrong:

> **Conversion alone barely saves anything.** On a real 26-page paper, structured
> Markdown came out **3% larger** than the raw text layer, because formulas,
> `<sup>` markup and image placeholders are pure overhead.

The savings come from three things, in this order:

| What | Why it helps | Measured |
|---|---|---|
| **Don't use images** | Text tokens cost ~1/7 of vision tokens | 64.3k → ~18.9k |
| **Delete noise** | Running heads, page numbers, image placeholders, `<sup>` tags | −3% to −15% |
| **Read selectively** | A digest to triage, chunks to fetch one section | 18.9k → 3.0k gist |

That is the whole design. Everything below is implementation detail.

---

## Install

```console
pip install pdf2md-tokens
```

Or from a clone, for development:

```console
git clone https://github.com/BIueSir-Data/pdf2md.git
cd pdf2md
pip install -e . --group dev
```

Requires Python 3.11+. The two dependencies are `pymupdf` and `pymupdf4llm`;
the ONNX layout and table models ship inside the wheel, so **conversion works
fully offline**.

> Python 3.10 is **not** supported: `pymupdf` 2.x requires 3.11+, and its layout
> models are what make structured conversion work. The package declares
> `requires-python = ">=3.11"` so pip refuses cleanly instead of failing later
> with an unresolvable dependency.

---

## Use

### Reconnaissance first

```console
$ pdf2md info ~/papers
pages     chars   tokens chars/pg  images  file
------------------------------------------------
   26     67860    18.3k     2610      3%  DETR.pdf
   16     43936    12.2k     2746      0%  digital-yuan-whitepaper.pdf
   27      7430     2.7k      196     27%  chapter-08.pdf  [scan?]
------------------------------------------------
3 file(s); reading all of them costs about 33.2k tokens
```

`[scan?]` means the page is mostly image and carries almost no text layer. Those
files need real OCR — see [tool selection](docs/tool-selection.md).

### Convert

```console
pdf2md md paper.pdf                  # cleaned Markdown in ./md_out/
pdf2md md paper.pdf --slim           # + digest + chunks + TOC
pdf2md batch papers/ --slim -o out   # every PDF under papers/
pdf2md md paper.pdf --pages 1-20     # first 20 pages only
pdf2md md paper.pdf --drop-refs      # cut the reference list
pdf2md text paper.pdf                # raw text layer, fastest, no structure
```

Output table:

```
engine             pages    image  markdown vs image    sec  output
------------------------------------------------------------------
pymupdf4llm           26    64.3k     12.0k      19%    5.2  DETR.md
```

### The three artifacts `--slim` produces

```
out/
├── index.md                 # what's here + token cost of each artifact
├── DETR.md                  # full Markdown            (~12.0k tokens)
├── DETR.digest.md           # headings + first sentences (~3.0k tokens)
└── DETR_chunks/
    ├── DETR_p01.md          # budget-sized pieces       (~2-4k each)
    └── ...
```

The intended workflow for an agent:

1. Read `index.md` — a few hundred tokens — to see what exists and what it costs.
2. Read `DETR.digest.md` — ~3k tokens — to decide whether the paper matters.
3. Read only `DETR_chunks/DETR_p03.md` for the section that does.

That is **~5% of the image cost** for triage, instead of 100%.

### Library

```python
from pathlib import Path

from pdf2md import Options, convert_file

report = convert_file(
    Path("paper.pdf"),
    Options(output=Path("out"), digest=True, chunk=True, drop_references=True),
)
print(report.markdown_tokens, "tokens;", report.image_tokens, "as images")

markdown = Path("out/paper.md").read_text()
```

Lower-level pieces are available too: `to_markdown`, `to_text`, `probe`,
`clean`, `chunk`, `digest`, `estimate`, `vision_tokens`.

---

## What the cleaner removes

| Removed | Reason |
|---|---|
| Repeated headers/footers | A paper repeats its running head on every page |
| Bare page numbers | Zero information for a reader |
| Page numbers glued to a paragraph | Column merges leave `12 The next column…` |
| `![](images/...)` placeholders | A model cannot open them; pure tokens |
| `<!-- Start of picture text -->` blocks | OCR-ish noise from figure regions |
| `<sup>` / `<sub>` tags | Keeps the text, drops the markup |
| `<table>` → pipe tables | HTML tables cost 2–3× the tokens |
| Reference list (`--drop-refs`) | 10–40% of a paper, rarely needed — **but any appendix after it is kept** |

### Two content-loss bugs this project fixed, and guards against regressing them

**The reference cut deleted appendices.** Naive implementations cut "from the
reference heading to end of file". On a real 26-page paper the references were
followed by a full appendix — 16,355 characters returned as if they were the
bibliography. `strip_references()` now cuts only the list itself, up to the next
top-level heading, and `test_keeps_appendix_after_references` pins it.

**The layout model silently discarded body text.** On sparse pages the layout
classifier drops lines it decides are not body content: a two-line PDF lost its
first line, and a single-paragraph page came back **empty**. `to_markdown()` now
compares its output against the raw text layer and falls back to the plain text
when the layout result keeps less than 70% of it. The engine column reports
`fallback-pymupdf (layout-lossy)` so a degraded result is never silent. Pass
`--no-fallback` if you need structure even at the cost of completeness.

---

## Benchmarks

Measured on a Ryzen laptop CPU, no GPU, single process. Token counts are
estimates (Latin ≈ 3.6 chars/token, CJK ≈ 1.6 chars/token); vision cost assumes
1224×1584 pages at 28 px patches.

| Document | Pages | As images | Full Markdown | vs images | Time |
|---|---|---|---|---|---|
| `DETR.pdf` (2-column paper) | 26 | 64.3k | 18.9k → **12.0k** cleaned | 19% | 5.2 s |
| Digital yuan whitepaper (CJK) | 16 | 39.6k | **12.1k** | 31% | 1.9 s |
| 42 papers, 1,425 pages | 1425 | 3,524k | **508k** | **14%** | ~2.5 s/paper |

Throughput is ~0.2 s/page for text-heavy pages and ~0.5 s/page for dense
two-column layouts.

---

## Limitations

- **Scanned PDFs are not OCR'd.** OCR is disabled on purpose: it buys nothing for
  born-digital PDFs, and in testing `rapidocr` raised
  `TypeError: 'NoneType' object is not iterable` on pages where it found nothing
  to recognise. Use [MinerU](https://github.com/opendatalab/MinerU) or
  [Marker](https://github.com/datalab-to/marker) for scans.
- **Formulas are approximate.** Display math becomes `\\`-joined text via
  picture-text blocks. Readable, not LaTeX-exact.
- **Token numbers are estimates**, not billing figures. They are consistent
  enough to make decisions, which is what they are for.
- **Two-column layout** is handled by the layout model in `pymupdf` 2.x and is
  covered by a regression test, but unusual layouts (magazine, multi-column
  posters) can still interleave.
- **Chat-log and timestamp-heavy documents convert badly.** A 100-page WeChat
  history PDF turned every `2017-10-22` date and speaker name into a heading,
  because the layout model reads short standalone lines as section titles. The
  text survives and stays searchable, but the digest for such a file is useless —
  read the full Markdown instead.
- **The layout writer drops body text on sparse pages.** Handled automatically by
  the fallback described above, but the fallback gives you plain text without
  heading structure.

---

## The DSH skill

`skills/pdf2md/` is a [DeepSeek Harness](https://github.com/deepseek-ai) bundle:
it registers a skill that tells an agent to run `pdf2md info` first, then triage
with the digest instead of reading whole papers.

Two ways to install it:

**As a bundle** (shows up in the plugin manager):

```console
cd skills &&
npm pack ./pdf2md --pack-destination . &&
# then install the produced tarball with your harness's bundle installer
```

**As a plain skill** (no Node needed): copy or symlink the directory into your
skills path.

```console
cp -r skills/pdf2md ~/.dsh/skills/pdf2md      # Windows: xcopy /E /I
```

Either way, the skill runs without installing the Python package: its runner
finds a checkout by walking up from its own location, and falls back to the
installed `pdf2md` command when there is no checkout.

---

## Documentation

| Document | Contents |
|---|---|
| [docs/tool-selection.md](docs/tool-selection.md) | Comparison with Marker, MinerU, Docling, olmOCR, MarkItDown — with licenses and China notes |
| [docs/methodology.md](docs/methodology.md) | How the token numbers are derived and what they ignore |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Development setup and test conventions |

## License

[MIT](LICENSE). The dependencies are licensed separately: PyMuPDF and
`pymupdf4llm` are **AGPL-3.0**. If you redistribute this tool as part of a
proprietary product, review that first — it does not restrict personal or
open-source use.
