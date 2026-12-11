"""Tests for the command-line interface.

These call :func:`pdf2md.cli.main` directly, so they cover argument parsing and
exit codes without spawning a subprocess.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from pdf2md.cli import build_parser, main, options_from_args


class TestParser:
    def test_info_subcommand(self) -> None:
        args = build_parser().parse_args(["info", "x.pdf"])
        assert args.handler == "info"
        assert args.target == "x.pdf"

    @pytest.mark.parametrize("command", ["md", "text", "batch"])
    def test_convert_subcommands(self, command: str) -> None:
        args = build_parser().parse_args([command, "x.pdf"])
        assert args.handler == "convert"

    def test_defaults(self) -> None:
        args = build_parser().parse_args(["md", "x.pdf"])
        assert args.out == "md_out"
        assert args.budget == 8000
        assert args.force is False

    def test_help_exits_zero(self) -> None:
        with pytest.raises(SystemExit) as excinfo:
            build_parser().parse_args(["--help"])
        assert excinfo.value.code == 0

    @pytest.mark.parametrize("command", ["info", "md", "text", "batch"])
    def test_subcommand_help_exits_zero(self, command: str) -> None:
        """Regression: a bare '%' in a help string used to crash --help."""
        with pytest.raises(SystemExit) as excinfo:
            build_parser().parse_args([command, "--help"])
        assert excinfo.value.code == 0

    def test_missing_target_exits_two(self) -> None:
        with pytest.raises(SystemExit) as excinfo:
            build_parser().parse_args(["md"])
        assert excinfo.value.code == 2


class TestOptionsFromArgs:
    def test_plain_flags(self) -> None:
        args = build_parser().parse_args(["md", "x.pdf", "--drop-refs", "--budget", "500"])
        options = options_from_args(args)
        assert options.drop_references is True
        assert options.budget == 500

    def test_slim_enables_the_preset(self) -> None:
        args = build_parser().parse_args(["md", "x.pdf", "--slim"])
        options = options_from_args(args)
        assert options.drop_references
        assert options.digest
        assert options.chunk
        assert options.toc

    def test_no_clean_inverts(self) -> None:
        args = build_parser().parse_args(["md", "x.pdf", "--no-clean"])
        assert options_from_args(args).clean is False


class TestMain:
    def test_version(self, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as excinfo:
            main(["--version"])
        assert excinfo.value.code == 0
        assert "pdf2md" in capsys.readouterr().out

    def test_missing_target_returns_one(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["info", str(tmp_path / "nope")]) == 1
        assert "no PDFs found" in capsys.readouterr().err

    def test_info_reports_tokens(self, simple: Path, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["info", str(simple)]) == 0
        out = capsys.readouterr().out
        assert "tokens" in out
        assert "simple.pdf" in out

    def test_convert_writes_files(self, simple: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        target = tmp_path / "out"
        assert main(["md", str(simple), "-o", str(target)]) == 0
        assert (target / "simple.md").exists()
        assert "converted" in capsys.readouterr().out

    def test_convert_reports_ratio(self, simple: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        main(["md", str(simple), "-o", str(tmp_path / "out")])
        out = capsys.readouterr().out
        assert "token cost:" in out
        assert "as images" in out
        assert "as Markdown" in out

    def test_quiet_suppresses_table(self, simple: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        main(["md", str(simple), "-o", str(tmp_path / "out"), "--quiet"])
        out = capsys.readouterr().out
        assert "engine" not in out
        assert "converted" in out

    def test_second_run_reports_skips(self, simple: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        target = tmp_path / "out"
        main(["md", str(simple), "-o", str(target)])
        cmain = main(["md", str(simple), "-o", str(target)])
        assert cmain == 0
        assert "1 skipped" in capsys.readouterr().out

    def test_batch_converts_every_pdf(self, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
        from fixtures import simple_pdf, two_column_pdf

        source = tmp_path / "src"
        source.mkdir()
        simple_pdf(source / "a.pdf")
        two_column_pdf(source / "b.pdf")
        target = tmp_path / "out"

        assert main(["batch", str(source), "-o", str(target)]) == 0
        assert sorted(p.name for p in target.glob("*.md")) == ["a.md", "b.md"]

    def test_slim_writes_all_artifacts(self, simple: Path, tmp_path: Path) -> None:
        target = tmp_path / "out"
        assert main(["md", str(simple), "-o", str(target), "--slim"]) == 0
        names = {p.name for p in target.iterdir()}
        assert "simple.md" in names
        assert "simple.digest.md" in names
        assert "simple_chunks" in names
