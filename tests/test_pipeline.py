"""Tests for the conversion pipeline and its artifacts."""

from __future__ import annotations

from pathlib import Path

from pdf2md import Options, convert_file
from pdf2md.pipeline import output_path
from pdf2md.tokens import estimate


def options(tmp_path: Path, **kwargs) -> Options:
    return Options(output=tmp_path / "out", **kwargs)


class TestOutputs:
    def test_writes_markdown(self, simple: Path, tmp_path: Path) -> None:
        report = convert_file(simple, options(tmp_path))
        assert report.ok
        assert report.output is not None
        assert report.output.exists()
        assert "Introduction" in report.output.read_text(encoding="utf-8")
        assert report.markdown_tokens > 0

    def test_output_name_uses_stem(self, simple: Path, tmp_path: Path) -> None:
        report = convert_file(simple, options(tmp_path))
        assert report.output == output_path(simple, tmp_path / "out")

    def test_text_mode(self, simple: Path, tmp_path: Path) -> None:
        report = convert_file(simple, options(tmp_path, mode="text"))
        assert report.engine == "pymupdf-text"
        assert report.ok

    def test_creates_output_directory(self, simple: Path, tmp_path: Path) -> None:
        target = tmp_path / "deep" / "nested"
        convert_file(simple, Options(output=target))
        assert target.is_dir()


class TestSkipAndForce:
    def test_skips_existing_output(self, simple: Path, tmp_path: Path) -> None:
        convert_file(simple, options(tmp_path))
        second = convert_file(simple, options(tmp_path))
        assert second.skipped
        assert not second.ok

    def test_force_overwrites(self, simple: Path, tmp_path: Path) -> None:
        convert_file(simple, options(tmp_path))
        second = convert_file(simple, options(tmp_path, force=True))
        assert second.ok
        assert not second.skipped


class TestArtifacts:
    def test_digest_is_smaller(self, simple: Path, tmp_path: Path) -> None:
        report = convert_file(simple, options(tmp_path, digest=True))
        digest_path = tmp_path / "out" / f"{simple.stem}.digest.md"
        assert digest_path.exists()
        assert estimate(digest_path.read_text(encoding="utf-8")) <= report.markdown_tokens

    def test_chunks_are_written(self, simple: Path, tmp_path: Path) -> None:
        report = convert_file(simple, options(tmp_path, chunk=True, budget=100))
        directory = tmp_path / "out" / f"{simple.stem}_chunks"
        assert directory.is_dir()
        pieces = sorted(directory.glob("*.md"))
        assert len(pieces) == report.chunks
        assert report.chunks >= 1

    def test_toc_is_prepended(self, simple: Path, tmp_path: Path) -> None:
        report = convert_file(simple, options(tmp_path, toc=True))
        text = report.output.read_text(encoding="utf-8")
        assert "---" in text
        assert text.index("Introduction") < text.index("---") + 20

    def test_manifest_lists_costs(self, simple: Path, tmp_path: Path) -> None:
        convert_file(simple, options(tmp_path, package=True, digest=True, chunk=True))
        manifest = (tmp_path / "out" / "index.md").read_text(encoding="utf-8")
        assert "Cost of each artifact" in manifest
        assert "digest.md" in manifest
        assert "chunks/" in manifest
        assert "Pages as images" in manifest

    def test_manifest_warns_about_scans(self, scanned: Path, tmp_path: Path) -> None:
        convert_file(scanned, options(tmp_path, package=True))
        manifest = (tmp_path / "out" / "index.md").read_text(encoding="utf-8")
        assert "looks like a scan" in manifest


class TestOptionsBehaviour:
    def test_drop_references_reduces_tokens(self, references: Path, tmp_path: Path) -> None:
        keep = convert_file(references, options(tmp_path / "keep", drop_references=False))
        cut = convert_file(references, options(tmp_path / "cut", drop_references=True))
        assert cut.markdown_tokens < keep.markdown_tokens

    def test_cleaning_is_on_by_default(self, repeated: Path, tmp_path: Path) -> None:
        report = convert_file(repeated, options(tmp_path))
        text = report.output.read_text(encoding="utf-8")
        # The running head must not survive; the per-page body text must.
        assert "Journal of Repetitive" not in text
        assert text.count("Body text unique") == 4

    def test_no_clean_keeps_repeated_text(self, repeated: Path, tmp_path: Path) -> None:
        report = convert_file(repeated, options(tmp_path, clean=False))
        text = report.output.read_text(encoding="utf-8")
        assert text.count("Body text unique") == 4


class TestReport:
    def test_image_tokens_always_exceed_markdown(self, simple: Path, tmp_path: Path) -> None:
        report = convert_file(simple, options(tmp_path))
        assert report.image_tokens > report.markdown_tokens

    def test_page_range_reduces_work(self, simple: Path, tmp_path: Path) -> None:
        full = convert_file(simple, options(tmp_path / "full"))
        part = convert_file(simple, options(tmp_path / "part", pages="1-1"))
        assert part.markdown_tokens < full.markdown_tokens
