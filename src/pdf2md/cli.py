"""Command-line interface.

Kept deliberately thin: argument parsing, progress output, and exit codes. The
work lives in :mod:`pdf2md.pipeline`.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .pipeline import Options, Report, convert_file
from .probe import collect, probe
from .tokens import humanize, ratio

__version__ = "0.1.0"


def run_info(target: Path) -> int:
    """Print a token-cost reconnaissance table."""
    files = collect(target)
    if not files:
        print(f"no PDFs found: {target}", file=sys.stderr)
        return 1

    header = f"{'pages':>5} {'chars':>9} {'tokens':>8} {'chars/pg':>9} {'images':>7}  file"
    print(header)
    print("-" * max(len(header), 72))

    total = 0
    failed = 0
    for path in files:
        try:
            info = probe(path)
        except Exception as exc:  # noqa: BLE001 - report this file and keep going
            failed += 1
            print(f"{'??':>5} {path.name}: {type(exc).__name__}: {exc}")
            continue
        total += info.tokens
        flag = "  [scan?]" if info.needs_ocr else ""
        print(f"{info.pages:>5} {info.chars:>9} {humanize(info.tokens):>8} "
              f"{info.chars_per_page:>9} {info.image_coverage:>6.0%}  {path.name}{flag}")

    print("-" * max(len(header), 72))
    print(f"{len(files)} file(s); reading all of them costs about {humanize(total)} tokens")
    return 0 if failed == 0 else 1


def _print_table(reports: list[Report]) -> None:
    width = 104
    # Engine labels can carry a long fallback reason; keep the grid readable by
    # shortening the common ones and letting the column be wide enough.
    def label(report: Report) -> str:
        engine = report.engine
        if engine.startswith("fallback-pymupdf (layout-lossy)"):
            return "fallback (lossy)"
        if engine.startswith("fallback-pymupdf"):
            return "fallback"
        if engine == "pymupdf4llm":
            return "pymupdf4llm"
        return engine[:22]

    print(f"{'engine':<18} {'pages':>5} {'image':>8} {'markdown':>9} {'vs image':>9} {'sec':>6}  output")
    print("-" * width)
    for report in reports:
        if report.error:
            print(f"{'ERROR':<18} {report.source.name}: {report.error}")
            continue
        if report.skipped:
            name = report.output.name if report.output else ""
            print(f"{'skipped':<18} {'':>5} {'':>8} {'':>9} {'':>9} {report.seconds:>6.1f}  "
                  f"{name} (exists; use --force)")
            continue
        name = report.output.name if report.output else ""
        print(f"{label(report):<18} {report.info.pages:>5} {humanize(report.image_tokens):>8} "
              f"{humanize(report.markdown_tokens):>9} "
              f"{ratio(report.markdown_tokens, report.image_tokens):>8.0%} "
              f"{report.seconds:>6.1f}  {name}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pdf2md",
        description="Convert PDFs to token-efficient Markdown for AI reading.",
        epilog="Start with 'pdf2md info <path>' to see what a conversion would cost.",
    )
    parser.add_argument("--version", action="version", version=f"pdf2md {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    info = sub.add_parser("info", help="report pages, characters and token cost")
    info.add_argument("target", help="PDF file or directory")
    info.set_defaults(handler="info")

    def add_convert_flags(p: argparse.ArgumentParser) -> None:
        p.add_argument("target", help="PDF file or directory")
        p.add_argument("-o", "--out", default="md_out", help="output directory (default: md_out)")
        p.add_argument("--pages", help="page range, e.g. 1-20")
        p.add_argument("--no-clean", action="store_true",
                       help="keep repeated headers and page numbers")
        p.add_argument("--keep-supsub", action="store_true", help="keep <sup>/<sub> tags")
        p.add_argument("--drop-refs", action="store_true",
                       help="cut the trailing reference list (saves 20-40%% on papers)")
        p.add_argument("--toc", action="store_true", help="prepend a table of contents")
        p.add_argument("--chunk", action="store_true", help="also write budget-sized pieces")
        p.add_argument("--budget", type=int, default=8000,
                       help="token budget per piece (default: 8000)")
        p.add_argument("--digest", action="store_true",
                       help="also write a headings+first-sentences digest")
        p.add_argument("--package", action="store_true",
                       help="also write index.md describing the outputs")
        p.add_argument("--no-fallback", action="store_true",
                       help="fail instead of falling back to plain text when layout output is lossy")
        p.add_argument("--slim", action="store_true",
                       help="preset: --drop-refs --digest --chunk --toc --package")
        p.add_argument("--force", action="store_true", help="overwrite existing output")
        p.add_argument("--quiet", action="store_true", help="only print the summary")

    for name, mode, help_text in (
        ("md", "md", "convert to Markdown, cleaning the result"),
        ("text", "text", "extract the raw text layer only (fastest)"),
        ("batch", "md", "convert every PDF in a directory"),
    ):
        p = sub.add_parser(name, help=help_text)
        add_convert_flags(p)
        p.set_defaults(handler="convert", mode=mode)

    return parser


def options_from_args(args: argparse.Namespace) -> Options:
    """Translate parsed flags into pipeline :class:`Options`."""
    slim = getattr(args, "slim", False)
    return Options(
        output=Path(args.out),
        mode=args.mode,
        pages=args.pages,
        clean=not args.no_clean,
        strip_supsub=not args.keep_supsub,
        drop_references=args.drop_refs or slim,
        toc=args.toc or slim,
        chunk=args.chunk or slim,
        budget=args.budget,
        digest=args.digest or slim,
        package=args.package or slim,
        force=args.force,
        allow_fallback=not args.no_fallback,
    )


def run_convert(args: argparse.Namespace) -> int:
    target = Path(args.target)
    files = collect(target)
    if not files:
        print(f"no PDFs found: {target}", file=sys.stderr)
        return 1

    options = options_from_args(args)
    reports: list[Report] = []
    failed = 0
    for path in files:
        try:
            reports.append(convert_file(path, options))
        except Exception as exc:  # noqa: BLE001 - one bad file must not abort a batch
            failed += 1
            reports.append(Report(source=path, info=probe_safe(path),
                                  error=f"{type(exc).__name__}: {exc}"))

    if not args.quiet:
        _print_table(reports)

    done = sum(1 for r in reports if r.ok)
    skipped = sum(1 for r in reports if r.skipped)
    image_tokens = sum(r.image_tokens for r in reports if not r.error)
    markdown_tokens = sum(r.markdown_tokens for r in reports)

    print("-" * 104)
    print(f"{done} converted, {skipped} skipped, {failed} failed -> {options.output.resolve()}")
    if image_tokens:
        print(f"token cost: ~{humanize(image_tokens)} as images vs "
              f"~{humanize(markdown_tokens)} as Markdown "
              f"({ratio(markdown_tokens, image_tokens):.0%})")
    return 0 if failed == 0 else 1


def probe_safe(path: Path):
    """Probe a file, falling back to an empty result so error rows still print."""
    from .probe import PdfInfo

    try:
        return probe(path)
    except Exception:  # noqa: BLE001
        return PdfInfo(path=path, pages=0, chars=0, tokens=0,
                       chars_per_page=0, image_coverage=0.0)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.handler == "info":
        return run_info(Path(args.target))
    return run_convert(args)


if __name__ == "__main__":
    raise SystemExit(main())
