#!/usr/bin/env python3
"""Standalone entry point for the pdf2md skill.

Prefers an installed ``pdf2md`` package. If the package is not installed, it
looks for a source checkout nearby, so ``python scripts/pdf2md.py --help`` works
from a plain ``git clone`` without any install step.

A skill directory gets copied into ``.dsh/skills/``, so the relative location of
``src/`` changes depending on how this repository was obtained. That is why the
checkout search walks a few plausible parents instead of assuming one layout.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve()


def _import_main():
    # A directory named like the package shadows it as a namespace package
    # whenever the caller's cwd contains it. Importing "pdf2md" then succeeds but
    # has no cli module, so check the attribute instead of only catching
    # ImportError.
    try:
        from pdf2md.cli import main as _main
        return _main
    except ImportError:
        pass

    # Walk up from this file looking for a src/pdf2md package (a checkout).
    for parent in _HERE.parents:
        candidate = parent / "src"
        if (candidate / "pdf2md" / "cli.py").is_file():
            sys.path.insert(0, str(candidate))
            try:
                from pdf2md.cli import main as _main
                return _main
            except ImportError:
                sys.path.pop(0)

    sys.stderr.write(
        "pdf2md is not installed and no source checkout was found.\n"
        "Install it with:\n"
        "    pip install pdf2md-tokens\n"
        "or run this script from inside a checkout of the repository.\n"
    )
    raise SystemExit(2)


if __name__ == "__main__":
    raise SystemExit(_import_main()(sys.argv[1:]))
