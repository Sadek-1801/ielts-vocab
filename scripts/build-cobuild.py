#!/usr/bin/env python3
"""Index the COBUILD Advanced Learner's Dictionary (Kindle .mobi) for ./ielts define.

    ./scripts/build-cobuild.py     dictionary/cobuild-advanced.mobi -> data/cobuild.db

The .mobi is real text (no OCR needed). Each entry starts with a paragraph whose
first bold word is the headword, written with syllable bars (me|di|ocre); the entry
runs until the next headword paragraph. Pronunciation marks the stressed vowel by
underlining it; here that becomes a combining underline (i̲ː̲).
"""
import html
import os
import re
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "dictionary" / "cobuild-advanced.mobi"
OUT = ROOT / "data" / "cobuild.db"

try:
    import mobi
except ImportError:  # use the project's own Python environment (.venv) if it has the mobi reader
    venv_py = ROOT / ".venv" / "bin" / "python"
    if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
        os.execv(str(venv_py), [str(venv_py), __file__] + sys.argv[1:])
    sys.exit("needs the mobi reader: python3 -m venv .venv && .venv/bin/pip install mobi==0.3.3")

HEAD = re.compile(r'^<p[^>]*>\s*<font size="4"> </font><font size="4"><b>(.+?)</b>')


def underline(m):
    return "".join(c + "̲" for c in m.group(1) if not c.isspace())


def to_text(h):
    """Kindle HTML of one entry -> readable plain text."""
    h = re.sub(r'<a id="filepos\d+"\s*/>', "", h)
    h = re.sub(r'<font size="1">I</font>', "ɪ", h)                 # small-cap I is the vowel ɪ
    h = re.sub(r"<sup><small>(.*?)</small></sup>",                 # raised ə = may be left out
               lambda m: "(" + re.sub(r"<[^>]+>|\s", "", m.group(1)) + ")", h)
    h = re.sub(r"<u>(.*?)</u>", underline, h)                       # stressed vowel
    h = re.sub(r"<br\s*/?>(</br>)?", "\n", h)
    h = re.sub(r"</p>", "\n", h)
    h = re.sub(r"<[^>]+>", "", h)
    h = html.unescape(h).replace("‑", "-")
    h = re.sub(r"[ \t ]+", " ", h)
    h = re.sub(r" ?□ ?", "\n    □ ", h)                             # each example on its own line
    h = re.sub(r" ?▸ ?", "\n▸ ", h)                                 # phrasal verbs / phrases
    h = re.sub(r"\(\s+", "(", h)
    h = re.sub(r"\s+([,.;:)\]])", r"\1", h)
    # pronunciation: COBUILD spaces out syllables (/m i̲ː̲ di ɒ̲ kər/) — close them up
    h = re.sub(r"/([^/\n]{1,60})/", lambda m: "/" + m.group(1).replace(" ", "") + "/", h, count=1)
    lines = [l.strip() if not l.startswith("    □") else l.rstrip() for l in h.split("\n")]
    return "\n".join(l for l in lines if l.strip()).strip()


def key(head):
    k = re.sub(r"<[^>]+>", "", head)
    k = html.unescape(k).replace("|", "").replace("·", "")
    k = re.sub(r"\d+$", "", k.strip())
    return k.strip().lower()


def main():
    if not SRC.exists():
        sys.exit("missing %s" % SRC)
    tmp, book = mobi.extract(str(SRC))
    try:
        text = Path(book).read_text(encoding="utf-8", errors="replace")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    paras = re.split(r"(?=<p height)", text)
    entries, cur = [], None
    for p in paras:
        m = HEAD.match(p)
        if m:
            cur = [key(m.group(1)), p]
            entries.append(cur)
        elif cur is not None:
            if "Table of Contents" in p or 'type="toc"' in p:
                cur = None
                continue
            cur[1] += p
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if OUT.exists():
        OUT.unlink()
    con = sqlite3.connect(OUT)
    con.executescript("""
        CREATE TABLE entries(id INTEGER PRIMARY KEY, head TEXT, text TEXT);
        CREATE INDEX entries_head ON entries(head);
        CREATE VIRTUAL TABLE entries_fts USING fts5(text, content='entries', content_rowid='id');
    """)
    for i, (k, h) in enumerate(entries, 1):
        con.execute("INSERT INTO entries VALUES (?,?,?)", (i, k, to_text(h)))
    con.execute("INSERT INTO entries_fts(entries_fts) VALUES('rebuild')")
    con.commit()
    print("wrote %s: %d entries" % (OUT.relative_to(ROOT), len(entries)))


if __name__ == "__main__":
    main()
