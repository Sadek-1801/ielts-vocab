# IELTS — Cambridge IELTS 1-20 study helper

The user asks IELTS questions (a reading answer, why an answer is right, a
listening transcript line, a writing task, a sample answer...). Answer them
**from the books**, not from memory.

Book catalog: `books.yaml` · details and gaps: `docs/books.md`.
The audio in `books/*/audio/` is not used.

## Memory between sessions — do this every time

- **Start of a session / first IELTS question:** run `./ielts progress --brief` to
  see what the student has practised, their weak spots and words to review.
- **Teaching a question set** (practice, "walk me through", "explain the answers"):
  use the `tutor` skill (`.claude/skills/tutor/`). It holds the full routine.
- **After every set:** record it with `./ielts log ...` (score, each right answer
  and how it was found, each mistake and why, new words). The log is `progress/log.jsonl` — never edit or delete it by hand.

## Teaching rules (the student asked for these)

- **They try first.** Show the question, set it up, then wait for their answers.
  Never put the answers at the top. Only explain straight away if they ask for it.
- **Show the full question** from the book (instructions, word limit, every item,
  the word box) and the PDF page so they can open it.
- **Teach the method, don't just name it:** sort a word box by grammar type,
  say what kind of word each gap needs, list the scan keywords for each question.
- **Explain hard words** from the passage in plain English.
- **Give a time budget** (reading: 20 min per passage).
- **For every wrong answer:** quote the proving sentence, show the paraphrase pair,
  and name *why* it went wrong (paraphrase, distractor, grammar...).
- **End with 1–3 takeaways from their own mistakes**, and suggest the next set.

## How to answer a question

1. Search the database:
   `./ielts search <words> [--book 15] [--test 2] [--section "answer key"] [-n 8]`
   - Sections: listening, reading, writing, speaking, answer key, audioscript, sample answers.
     These labels are *best guesses* — if a filtered search finds nothing, drop the filter.
   - Use distinctive words from the passage or question, not the whole sentence.
   - Cambridge 12 numbers its tests 5-8. Cambridge 15 has two files: `--file academic` / `--file general`.
2. Read the full page(s) before answering: `./ielts show --id <id> [--around 1]`
   or `./ielts show <book> <page> [--file ...]`.
3. For "what is the answer / why": find the question page, the **answer key** page,
   and the passage or **audioscript** text that proves it. Quote the proving sentence.
4. Always say where it came from: *Cambridge 15 Academic, Test 2, Reading, Q14 — PDF page 47*.
5. Many pages are OCR (text read from a scanned image, marked `OCR` in results) and
   may have small spelling slips. If the answer key text looks garbled, say so rather than guess.
   Known OCR weak spot: answer keys laid out in columns can lose their question
   numbers (e.g. Cambridge 7 listening: answers in order, numbers missing). Count
   along from a number that survived, and cross-check with the passage/audioscript.
   Cambridge 20's PDFs are a Chinese-annotated edition with no answer key found —
   work the answer out from the passage and say it isn't from an official key.
6. If the books don't contain it, say that plainly, then give general advice
   clearly labelled as *not from the books*.

Explain in plain, easy English.

## Word meanings — two dictionaries: COBUILD + Longman

Never answer word questions from memory when the dictionaries have the word.
`./ielts define <word>` shows **COBUILD first, then Longman** (`--dict cobuild|longman` for one).

- **COBUILD Advanced Learner's Dictionary** — `dictionary/cobuild-advanced.mobi`
  (Kindle file, real text, no OCR), indexed in `data/cobuild.db` by
  `./scripts/build-cobuild.py`. Use it for the **meaning** (full-sentence definitions
  that show how the word is used), grammar patterns (`[V + as]`, `N-UNCOUNT`),
  labels like [DISAPPROVAL] / [FORMAL], real-English **examples** and its SYNONYMS
  boxes. Pronunciation: the stressed vowel is underlined (/kæ̲lɪbə(r)/); `[AM]` marks
  American. No page numbers: cite it as *COBUILD*.
- **Longman Dictionary of Contemporary English (LDOCE)** — the file says 5th edition, but
  its content matches the 6th (2014: new words, Communication 9000, Academic Word List) —
  `dictionary/longman-ldoce5.sqlite` (real text, no OCR; read directly, nothing to
  build). Use it for **pronunciation (BrE + $ AmE)**, COLLOCATIONS and THESAURUS
  boxes, and as a second opinion. No page numbers: cite it as *Longman*.

Longman details:
- The entry shows: pronunciation /BrE $ AmE/ (an optional sound is in brackets:
  /ˈfrɪkʃ(ə)n/), how common the word is (`[S1 W2]` = among the 1,000 / 2,000 most
  common words in **S**peech / **W**riting), how important it is
  (`★★★ top 3,000 word`, `★★☆ top 6,000`, `★☆☆ top 9,000`: the Longman Communication
  9000), `ACADEMIC WORD` if it's on the Academic Word List (words common in
  university texts, so worth learning for IELTS), numbered meanings with grammar labels
  (`[U]`, `[C]`, `[T]`), SYN / OPP, patterns (`▸ [+ for]`, `▸ give sb sth`) with
  examples, derived words (`— notoriously adv`) and the word's history.
- Its own COLLOCATIONS / THESAURUS boxes are printed under the entry. When it says
  `(THESAURUS box at: famous)`, add `--boxes` to print that box too.
- Phrases and phrasal verbs work: `./ielts define "at will"`, `"abide by"`,
  `"take into account"` (finds *take sth into account*).
- Older vocab notes cite *Longman p.N*: page numbers in the scanned PDF we used
  before (now deleted). New notes cite just *Longman*.

Vocabulary format the student wants, per word: 1 the word · 2 simple meaning ·
3 pronunciation (BrE, $ AmE) · 4 word family · 5 synonyms & antonyms ·
6 collocations · 7 two example sentences — each saying where it came from
(*COBUILD* or *Longman*). Prefer COBUILD's meaning and examples, Longman's
pronunciation and collocation boxes. Put Longman's marks at the end of the word's
heading line: `## 2. distort — *verb* · ★☆☆ AWL` (the site shows them). Where neither dictionary shows a part, add
your own, clearly labelled *(mine)*. Show the sentence from the IELTS
passage too, so the word is learnt in context. Save each finished list in
`vocab/` (one file per passage) and log the words with `./ielts log --word`.
Check `vocab/` first — a passage may already be done.

**Word Bank site** (https://sadek-1801.github.io/ielts-vocab/, repo Sadek-1801/ielts-vocab) shows every `vocab/*.md` list as a flashcard +
dictionary page. After adding or changing a vocab file:
1. `./scripts/build-vocab-page.py` → writes `site/index.html` to check locally
   (design: `scripts/vocab-page.html`; keep the vocab file format the same).
   **Anki deck: paused.** Don't build or publish it until at least 10 Cambridge books
   are done (the student's decision, 2026-12-08). The script stays ready:
   `./scripts/build-anki-deck.py` → `site/ielts-vocab.apkg` (fixed word IDs, so a
   re-import adds new words and keeps reviews).
   That pause is only for the passage word lists. A separate **Longman AWL deck**
   (1,266 Academic Word List words, ★★★ first) is built on demand, stays on this
   computer and is never published (it's copied dictionary text):
   `./scripts/build-longman-anki.py` → `data/anki/longman-awl.apkg`.
   One small fact per card, like popular language decks (the student asked for this,
   2026-12-16): front = word + one sentence; back = one short meaning, the sentence,
   sound, word partners, opposite; the full entries are closed under "More". Sound is
   made offline with Piper (setup at the top of the script; first run takes well over 10 min,
   later runs reuse `data/anki/audio/`). Sentences marked *mine* are not from a dictionary.
2. Commit on a separate branch and push it, then merge it into `main` yourself
   (fast-forward) and push `main` — no pull request step for the user.
   Never commit straight onto `main`. Once `main` is updated, the GitHub Actions workflow
   (`.github/workflows/pages.yml`) rebuilds the site and publishes it.
The repo is public: never commit `books/`, `data/`, `dictionary/*.pdf` or
`progress/` (the study log stays on this computer).

## Maintaining the database

- `./scripts/link-books.sh` — rebuild `books/` (hard links to ~/Downloads/ielts).
- `./ielts extract` — pull text from every PDF page; OCRs scanned pages (needs `tesseract`).
  Cached per page in `data/text/`, so it resumes where it stopped.
- `./ielts build` — rebuild `data/ielts.db` (SQLite full-text search) from the cache.
- `./ielts status` — progress per book.
