# pdf2index

[![PyPI - Version](https://img.shields.io/pypi/v/pdf2index.svg)](https://pypi.org/project/pdf2index)
[![PyPI - Python Version](https://img.shields.io/pypi/pyversions/pdf2index.svg)](https://pypi.org/project/pdf2index)

Builds a printed-style keyword index from PDF workbooks, like an analog Ctrl+F for open-book exams:

```
Kerberoasting: 1(14, 15) | 7(3)
LDAP (Lightweight Directory Access Protocol): 2(4, 7, 9)
```

Every term is listed with **every** page it occurs on. Terms are words rare in general English
(by [wordfreq](https://pypi.org/project/wordfreq/)), recurring phrases, acronyms, abbreviations with their
definitions (both directions), and technical tokens such as CLI flags, paths, ports, event IDs and hashes.

## Installation

```console
pipx install pdf2index
```

## Usage

```console
pdf2index "Book 1.pdf" "Book 2.pdf" "Workbook 1.pdf" --out index.txt
pdf2index *.pdf --password "$(<password.txt)" --out index.txt
```

Books are labelled from their file names (`Book 3 ...` becomes `book-3`, `Workbook 1 ...` becomes `workbook-1`);
other files become `pdf-<position>`. The index numbers the books 1..n in that order: books by number, then
workbooks by number, then other files. The CLI prints the legend; `index.legend` maps number to label.

Text that is not content is left out:
- lines repeated on most pages of a book (running headers, footers, licence watermarks),
- pages identical in three or more input PDFs (catalogue and advert pages),
- an input whose pages are nearly all copies of pages spread over the other inputs (a combined "all books"
  PDF). It is skipped and reported in `index.skipped`, in a `skip` progress event and by the CLI.

Page numbers are the PDF's page labels when it has them; otherwise the first two pages (cover and front matter)
are skipped and the third page is page 1. `--page-offset` and `--page-numbers auto|labels|offset` change this.

`--max-zipf` sets how rare a word must be (default 4.0; lower keeps fewer words); a word that is fairly common
English (Zipf >= 3.0) also needs two pages. A term found on too many pages is kept but lists only its
`--top-pages` (default 20) pages, ranked by how much each page is about it: the term in the page's title (its
largest-font line), its density on the page, and in KeyBERT mode its keyword rank. "Too many" is more than
`--max-page-share` (default 0.1, at least `--share-floor-pages` 10) for common words and more than
`--max-term-share` (default 0.25) for everything else. Hashes, encoded IDs and percent-escaped paths get no entry.
`--min-phrase-pages` (default 2) is how many pages a phrase needs.

`tools/evaluate.py` (in the repository) scores index texts against hand-written judgment files: recall on
(term, page) pairs, junk rate on a blind sample, printed pages.

## Printed index

Thin entries get no entry (`--keep-thin` keeps them): a token with a digit on a single page, a fairly common word
that occurs at most once per page and never in a page title, a phrase of common words on at most two pages, and a
one-page hyphenated compound of common words.

Image-only pages (scanned slides, screenshots) are read with [tesseract](https://github.com/tesseract-ocr/tesseract)
when it is installed (`apt install tesseract-ocr`); otherwise pdf2index warns once and continues. Recognized text only
adds pages to terms that already have an entry from the text pages; it never creates an entry. `--no-ocr` skips it.

Next to `index.txt` the CLI always writes `index.pdf` (`--out` must not end in `.pdf`; `Index.to_pdf(path, tabs)` does
the same from Python). It is made for a duplex black-and-white laser printer, a two-hole binder (ISO 838) and an A-Z
divider: A4, one column in 10.5 pt, binding margin 20 mm (left on odd pages, right on even pages), outer margin 10 mm,
top and bottom about 8 mm, no running header and no page numbers. Wrapped entries get a 5 mm hanging indent and break
between page numbers. Pages in a location's `bold` set are printed bold: the most important pages of that term.

The sections follow the divider's tabs, `--tabs`: a letter (`A`), a letter range that forms one section (`X-Z`, or `CD`
for consecutive letters), or a prefix (`Sch`) that takes the terms starting with it from its letter's section. The
letters must cover A-Z once each. The default is a 20-tab German divider
(Leitz 1201): `A,B,CD,E,F,G,H,IJ,K,L,M,NO,PQ,R,S,Sch,St,T-V,W,X-Z`. Non-letter terms form a first section of their own; accented initials go under their base letter.
Sections follow the tab order without headings (the tab shows where you are); each starts at the top of a front (odd)
page, after a blank back page if needed, so a tab fits between the sheets. The book legend opens page 1 and the first section
follows it there. Only the PDF regroups terms; the text keeps its order.

The PDF is written with [fpdf2](https://pypi.org/project/fpdf2/) because it is pure Python, small and subsets and
embeds TrueType fonts itself, where reportlab is larger and ships C accelerators. The bundled font is DejaVu Sans
Condensed (regular and bold, free Bitstream Vera licence in `src/pdf2index/fonts/LICENSE`) because the condensed width
fits more of a long term on a line, its digits are clear (distinct 0/O and 1/l), it covers all of Unicode for odd
technical tokens, and it may be redistributed.

Phrases are recurring runs of words between stopwords and punctuation. With the optional `nlp` extra and spaCy's
small English model installed, a phrase may not start on a verb or adverb nor end on a verb, adverb or adjective,
which removes most sentence fragments:

```console
pipx install "pdf2index[nlp]"
pipx inject pdf2index https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/en_core_web_sm-3.8.0-py3-none-any.whl
```

Without the model the phrase boundaries are not checked; `--no-tagging` turns the check off.

`--keybert` picks the candidate terms per page with [KeyBERT](https://github.com/MaartenGr/KeyBERT) instead
(15 keywords and 5 two-word keyphrases per page, plus ALL-CAPS words and abbreviation definitions), then looks
every one up on every page like the default mode. It needs the `keybert` extra (torch, about 1 GB; on a machine
without a GPU install torch from `https://download.pytorch.org/whl/cpu` first) and takes about a second per page.

```console
pipx install "pdf2index[keybert]"
```

Each PDF's extracted text and term candidates are cached by SHA-256 of the file, so re-running on a known PDF
skips the reading step. `--no-cache` turns this off.

### As a library

```python
from pdf2index import Settings, build_index, sources_from_paths

books = sources_from_paths(paths, password=None)
index = build_index(
    books, Settings(max_zipf=3.8), progress=lambda event: print(event.stage, event.done, event.total, event.eta)
)
text = index.to_text()
```

`build_index` takes `BookSource(path, label, password)` objects, so callers choose the labels.
`index.entries` holds structured `Entry(term, locations)` objects for other renderers.

## Development

```console
python3 gate.py
```

runs the whole gate on a clean checkout: it creates `.venv`, installs the package with its dev extras,
then runs `ruff format --check`, `ruff check` and the tests (which generate real PDFs with known terms).

`tools/compare_v1.py` compares this version against the KeyBERT-based 0.1 on sample PDFs (not part of the gate).

## License

`pdf2index` is distributed under the terms of the [MIT](https://spdx.org/licenses/MIT.html) license.
