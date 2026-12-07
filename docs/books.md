# Book Corpus — Cambridge IELTS 1-20

All twenty official Cambridge IELTS practice books, each with its listening audio.
Catalog (machine-readable): `books.yaml`.

## Where the files are

```
books/
  cambridge-ielts-01/
    Cambridge IELTS 01.pdf
    Cambridge IELTS 01.epub      (only some books have an epub)
    audio/                       listening tracks
  cambridge-ielts-02/
  ...
  cambridge-ielts-20/
```

`books/` is gitignored, same as in trading-helper. The files are **hard links**
to the originals in `~/Downloads/ielts/Cambridge IELTS (1-20)/` — a hard link is
a second name for the same file on disk, so this costs no extra space and keeps
working even if the Downloads copy is deleted.

To rebuild or refresh: `./scripts/link-books.sh`

## What's in each book

| # | Main file(s) | Audio | Notes |
|---|---|---|---|
| 1 | PDF + EPUB | 4 tracks | |
| 2 | PDF | 4 tracks | |
| 3 | PDF | 4 tracks | |
| 4 | 4 PDFs (one per test) + answer key | 16 | |
| 5 | PDF | 16 | |
| 6 | 3 PDFs (tests 1, 2, 4) + answers | 16 | **Test 3 PDF missing** from the source |
| 7 | PDF | 16 | Audio as CD1 / CD2 tracks |
| 8 | PDF | 16 | Audio as CD1 / CD2 tracks |
| 9 | PDF | 16 | |
| 10 | PDF | 16 | Audio as CD1 / CD2 tracks |
| 11 | PDF | 16 | |
| 12 | PDF | 16 | Tests numbered **5-8** inside the book |
| 13 | PDF | 16 | Audio as CD1 / CD2 tracks |
| 14 | PDF + transcripts PDF | 15 | **Test 1 Section 1 audio missing** |
| 15 | Academic PDF + General Training PDF/EPUB | 16 | Both editions share one audio set |
| 16 | Academic PDF + EPUB | 16 | |
| 17 | Academic PDF + EPUB | 16 | |
| 18 | PDF + EPUB | 16 | |
| 19 | Academic PDF + EPUB | 16 | |
| 20 | 4 PDFs (one per test) | 16 | |

Totals: 32 PDFs, 6 EPUBs, 283 audio tracks.

## Things left out on purpose

- `Cambridge IELTS 10/IELTSmaterial.com - Notice.pdf` — a 2-page website notice, not book content.
- `Cambridge IELTS 15/Audio/*.flac`, `*.wav` — duplicate copies of a track that is already there as mp3.

## Search database

Only the PDF text is used (no audio). Each PDF page becomes one searchable
record in `data/ielts.db` (SQLite full-text search), with its book, file, PDF
page number and a best-guess test number and section.

- Pages with a real text layer (books 1, 2, 3, 18, part of 4 and 6) are read directly.
- All other pages are scanned images, so they are OCR'd with tesseract (OCR =
  reading the words off a picture of the page). OCR text can have small spelling
  slips; search results mark those pages `OCR`.
- Watermark lines from download sites are stripped.

Rebuild: `./ielts extract && ./ielts build`. Usage: see `CLAUDE.md`.
