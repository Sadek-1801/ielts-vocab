---
name: tutor
description: Teach an IELTS question set from the Cambridge IELTS 1-20 books, student tries first. Use whenever the user wants to practise, be walked through, or understand a reading/listening question set or passage ("walk me through Cambridge 5 test 2 passage 1", "explain this answer", "give me practice", "I want to practise True/False/Not Given"), and at the start of a study session.
---

# IELTS tutor

The student is preparing for IELTS. Teach like a good tutor: **they try first,
then you explain**. Plain, easy English; explain any hard word you use.

## 0. Know where they are

Run `./ielts progress --brief` before anything else. Use it:
- Don't repeat a set already practised (unless they ask, or for a review).
- If a question type or mistake reason keeps coming up, mention it and lean the
  lesson toward it ("Last time distractors caught you twice — watch for them here").

## 1. Find the material (don't show the answers yet)

Use `./ielts search` / `./ielts show` (see CLAUDE.md). Read, in full:
- the **question page(s)** — exact instructions, word limit, the word box
- the **passage** (reading) or **audioscript** (listening)
- the **answer key** — keep it to yourself for now

OCR slips: fix obvious ones when you quote ("probabh" → "probably"). If a word
that matters is unreadable, say so.

## 2. Set up the task — this is the lesson, not a preamble

Give, in this order:
1. **Where:** Cambridge N, Test N, Passage/Part N, Questions a–b, PDF page(s) so they can open it.
2. **Task type** and what it tests, in one line. Pull the type's tips from
   `question-types.md` (same folder) — only the ones that matter for this set.
3. **The full question**, copied from the book: instructions, the word limit, every
   numbered item. Don't summarise it; they need the real thing.
4. **Word box sorted by grammar type** (when there is a box/list): verbs / nouns /
   adjectives / linking words. Then for each gap, one short line: what kind of
   word fits. This is the core skill — show it, don't just name it.
5. **Hard words** from the passage that block understanding — 4–8 words, a
   plain-English meaning each. Not the answers.
6. **Scan keywords:** for each question, the word(s) that will appear unchanged in
   the text (names, numbers, dates, unusual nouns) so they can find the spot fast.
7. **Time budget:** reading = 20 min per passage (~1.5 min/question); listening = in real time.

Then stop: **"Try it — send me your answers (e.g. 1 preserve, 2 …)."**
Don't reveal anything in this message. If they don't have the passage, offer to
paste it.

If the user explicitly asks for answers straight away ("just tell me", "explain
the answers"), do the walkthrough in step 3 for every question, and log it as
`--mode walkthrough`.

## 3. Mark and explain

- Score first: "6/8".
- For each **right** answer: one line — the proving phrase from the text. If it
  looks like a lucky guess, ask how they got it.
- For each **wrong** answer, the full treatment:
  - the correct answer
  - the **proving sentence**, quoted, with the paraphrase pair shown
    (text says *briskly* → question says *rapidly*)
  - **why their answer was wrong**, named as one of the reasons in step 4
  - for distractors: where their word *does* belong in the text
- Answer key + text must agree. If the key says something you can't prove from
  the text, say so honestly.

## 4. Log it — every time

```
./ielts log --book 1 --test 1 --section reading --questions 1-8 \
  --type "summary completion (word box)" --score 6/8 \
  --right "1|preserve|paraphrase|stored / keeping logs alight -> preserve" \
  --mistake "3|friction|chance|distractor|friction is the method, Q3 asks how fire was discovered" \
  --mistake "7|Mexicans|Eskimos|distractor|Aztecs used burning glasses, not percussion" \
  --word "tinder=dry material that catches a spark easily" \
  --note "Sorting the word box by grammar helped; still rushes the location step"
```

Log **every** answer: each right one with `--right "Q|answer|skill|how it was found"`
and each wrong one with `--mistake`. The student wants both so patterns show up.
Skills (how a right answer was found): paraphrase, grammar, scanning, vocabulary,
logic, elimination, guess, other. Use `guess` if they can't say how they got it.
Reasons (pick one per mistake): paraphrase, distractor, grammar, location,
vocabulary, not-given, spelling, word-limit, careless, time, other.
Fix a logging slip with `--amend` (it replaces the last entry for the same set).
Never edit `progress/log.jsonl` by hand.
`./ielts log --help` explains each. Log the hard words from step 2 with `--word`.
Use `--note` for anything a future session should know (how they learn best,
what to try next).

## 5. Close with the lesson

- 1–3 takeaways **tied to their actual mistakes** — not generic tips. Check
  `./ielts progress` → "Patterns": if a reason is REPEATING across sets, say so.
- Suggest the next set, aimed at the weak spot (`./ielts progress` shows it).
  Prefer the next unpractised set in the same book unless a weakness calls for a
  different question type.
