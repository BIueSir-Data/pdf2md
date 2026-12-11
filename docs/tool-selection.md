# Which PDF-to-Markdown tool should you use?

`pdf2md` is not the right tool for every PDF. This page is the decision table we
wish had existed, so you can pick the cheap tool for clean papers and the heavy
tool for the hard cases.

The rule of thumb:

> **Born-digital PDF with a text layer → PyMuPDF (this project).**
> **Scans, handwriting, or heavy CJK layout → MinerU or Marker.**
> **Never send pages as images to a model unless nothing else works.**

---

## Comparison

Star counts and versions were checked in **December 2026** and will drift; treat
them as a snapshot of relative adoption, not a live figure.

| Tool | ★ | License | Install weight | 2-column / OCR / CJK | Use it when |
|---|---|---|---|---|---|
| **PyMuPDF + 4llm** (this project) | ~11k | **AGPL-3.0** | ~104 MB wheel, no torch | layout model / no OCR / CJK ok | Default for papers and reports |
| [markitdown](https://github.com/microsoft/markitdown) | ~200k | MIT | tiny (pdfminer) | weak 2-column / no OCR | You need many file formats, not quality |
| [marker](https://github.com/datalab-to/marker) | ~41k | Apache-2.0 code, OpenRAIL-M weights | pulls torch | 88.2 / good / routed to VLM | Highest quality; GPU or patience |
| [MinerU](https://github.com/opendatalab/MinerU) | ~85k | MinerU OSS (Apache-2.0 + conditions) | ONNX + llama.cpp, ~0.8 GB models | good / strong / **best CJK** | Scans, Chinese documents |
| [docling](https://github.com/docling-project/docling) | ~71k | MIT code, per-model weights | **~5.25 GB**, torch | 83.9 / RapidOCR / good | You already have torch installed |
| [PaddleOCR PP-StructureV3](https://github.com/PaddlePaddle/PaddleOCR) | ~94k | Apache-2.0 | paddlepaddle, CPU | 55.6 text / 47.8 tables / excellent CJK | CJK OCR, not Markdown quality |
| [olmOCR](https://github.com/allenai/olmocr) | ~20k | Apache-2.0 | vLLM, **≥12 GB VRAM**, Linux only | 83.7 benchmark | You have a big GPU and Linux |
| [zerox](https://github.com/getomni-ai/zerox) | ~12k | MIT | needs a **paid vision API** | good on scans | You are happy paying per page |

Scores in the "2-column / OCR / CJK" column are vendor-reported benchmark
figures (layout ordering accuracy on their own test sets). They are useful for
ranking, not for predicting your document.

## Why this project uses PyMuPDF

- **It is already the fastest.** ~0.2 s/page for text pages, ~0.5 s/page for
  dense two-column papers, on CPU.
- **It needs no network.** `pymupdf` 2.x bundles the ONNX layout and table models
  inside the wheel (~104 MB). No HuggingFace download, no first-run stall, works
  on a plane.
- **It is good enough.** ~90% of Docling's text quality at ~6× the speed, for
  the born-digital PDFs that make up most reading.

The trade it makes: **no OCR**, so scans come back empty. That is why `pdf2md
info` flags them.

## When to reach for MinerU

Use MinerU when any of these is true:

- `pdf2md info` marks the file `[scan?]`
- The document is Chinese with complex layout (government white papers, exam
  papers, textbooks)
- You need formulas rendered as LaTeX rather than approximated text

```console
pip install -U "mineru[all]==4.4.*"
mineru -p input.pdf -o output_dir
```

MinerU 4.x installs on Windows natively. Its basic tier runs on CPU via ONNX and
llama.cpp with roughly 0.8 GB of models.

## When to reach for Marker

Marker wins on raw layout quality, especially academic two-column papers with
figures, and handles scans well. Costs: it pulls PyTorch, GPU mode on Windows
wants WSL2 + Docker, and its `--use_llm` mode calls a paid API (Gemini by
default) that is not reachable from mainland China.

For CPU-only use, `marker --mode fast` runs in-process on ONNX.

## Tools to skip

| Tool | Why not |
|---|---|
| **olmOCR** | Needs ≥12 GB VRAM and Linux. A 8 GB laptop GPU cannot run it. |
| **docling** | ~5.25 GB install and torch for results PyMuPDF already gets on text PDFs. |
| **zerox** | Requires a cloud vision API; you pay per page and lose offline use. |
| **unstructured** | Heavy, and its element model loses Markdown structure. |

## China-specific notes

If you are installing from mainland China:

```powershell
# Python packages: use a mirror
$env:UV_DEFAULT_INDEX = "https://pypi.tuna.tsinghua.edu.cn/simple"

# HuggingFace models (MinerU, Marker): use the mirror
$env:HF_ENDPOINT = "https://hf-mirror.com"

# MinerU: use ModelScope instead of HuggingFace
$env:MINERU_MODEL_SOURCE = "modelscope"
```

MinerU is the only tool here with first-class ModelScope support. Marker's
`--use_llm` defaults to an API that will time out from mainland China — leave it
off.

`pdf2md` itself needs none of this: its models ship inside the wheel.

## Token-efficiency rules, regardless of tool

If you are building your own pipeline, these rules matter more than which
converter you pick:

1. **Never emit JSON or chunk objects with bounding boxes.** Coordinates explode
   token counts for no reading benefit.
2. **Disable image extraction.** `![](images/fig1.png)` lines are pure overhead
   to a text model.
3. **Keep header/footer stripping on.** This is the single biggest cleanup win.
4. **Convert HTML tables to pipe tables.** HTML markup costs 2–3× as much.
5. **Cut reference lists** when you only need the argument — but keep appendices.
6. **Offer a digest.** Let the model decide whether to read the document at all
   before it pays for the whole thing.
