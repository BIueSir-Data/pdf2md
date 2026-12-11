"""Shared pytest fixtures."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

# Make `import fixtures` work whether pytest is run from the repo root or the
# tests directory.
sys.path.insert(0, str(Path(__file__).parent))

from fixtures import (  # noqa: E402
    header_footer_pdf,
    one_line_pdf,
    paragraph_pdf,
    references_pdf,
    scanned_pdf,
    simple_pdf,
    sparse_pdf,
    table_pdf,
    two_column_pdf,
)


@pytest.fixture
def simple(tmp_path: Path) -> Path:
    return simple_pdf(tmp_path / "simple.pdf")


@pytest.fixture
def two_column(tmp_path: Path) -> Path:
    return two_column_pdf(tmp_path / "twocol.pdf")


@pytest.fixture
def repeated(tmp_path: Path) -> Path:
    return header_footer_pdf(tmp_path / "repeated.pdf")


@pytest.fixture
def references(tmp_path: Path) -> Path:
    return references_pdf(tmp_path / "refs.pdf")


@pytest.fixture
def scanned(tmp_path: Path) -> Path:
    return scanned_pdf(tmp_path / "scanned.pdf")


@pytest.fixture
def table(tmp_path: Path) -> Path:
    return table_pdf(tmp_path / "table.pdf")


@pytest.fixture
def sparse(tmp_path: Path) -> Path:
    return sparse_pdf(tmp_path / "sparse.pdf")


@pytest.fixture
def one_line(tmp_path: Path) -> Path:
    return one_line_pdf(tmp_path / "oneline.pdf")


@pytest.fixture
def paragraph(tmp_path: Path) -> Path:
    return paragraph_pdf(tmp_path / "paragraph.pdf")
