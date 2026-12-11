# Contributing

Thanks for considering a contribution. This project is deliberately small, and
the fastest way to keep it useful is to keep changes focused and tested.

## Setting up

```console
git clone https://github.com/BIueSir-Data/pdf2md.git
cd pdf2md
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e . --group dev
```

Run the checks that CI runs:

```console
pdf2md --version
ruff check src tests
pytest -q
```

All three must pass before a pull request is ready.

## Conventions

### Tests ship with the change

Any behaviour change needs a test that fails without the fix. The reference-strip
bug is the cautionary tale: the original implementation looked correct and
passed its own obvious test, but deleted appendices on real papers. The
regression test (`test_keeps_appendix_after_references`) encodes the real
document shape, not a convenient one.

Prefer testing against a real PDF built by `tests/fixtures.py` over mocking
PyMuPDF. Fixtures are generated at test time so no copyrighted PDFs are
committed.

### Fixture text is ASCII

PyMuPDF's built-in Helvetica has no CJK glyphs, so Chinese text inserted with it
is silently dropped. Test CJK behaviour on the string-level functions
(`clean`, `chunk`, `digest`, `estimate`) instead.

### Token estimates are heuristics

Do not "fix" `estimate()` to match one provider's tokenizer exactly. It exists to
drive decisions, and it is documented as an estimate in
[docs/methodology.md](docs/methodology.md). If you change a constant, update that
document and the reasoning behind it.

### Cleaning changes need a token argument

This project exists to save tokens. A change to the cleaner should say what it
removes and roughly how much it saves on a real document, or why it is needed
for correctness.

## Reporting a bad conversion

Please include:

1. The output of `pdf2md info <file>`.
2. A short excerpt of what the Markdown got wrong.
3. Whether the PDF has a text layer (if `info` says `[scan?]`, it does not —
   that is expected, not a bug).

Do not attach copyrighted PDFs. A description or a minimal synthetic
reproduction is enough.

## Commit messages

Conventional-ish and imperative: `fix: keep appendix after reference list`,
`feat: add --pages flag`, `docs: explain vision token estimate`. The changelog
is written by hand at release time.
