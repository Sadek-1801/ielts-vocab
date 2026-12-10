#!/usr/bin/env python3
"""Build an Anki deck of the Academic Word List words from the Longman (LDOCE) file.

    ./scripts/build-longman-anki.py          -> data/anki/longman-awl.apkg

One card per word (all its homographs together): word + pronunciation on the
front; COBUILD's first meanings, the full Longman entry and its COLLOCATIONS box
on the back. New cards come in order of importance: ★★★ words first, then ★★☆,
★☆☆, then unstarred. Every word keeps the same ID between builds, so importing a
newer file updates the cards without touching your review history.

The deck is copied dictionary content, so it stays on this computer (data/ is
never committed or published).
"""
import html
import importlib.machinery
import importlib.util
import os
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    import genanki
except ImportError:  # use the project's own small Python environment (.venv) if it has genanki
    venv_py = ROOT / ".venv" / "bin" / "python"
    if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
        os.execv(str(venv_py), [str(venv_py), __file__] + sys.argv[1:])
    sys.exit("needs genanki: python3 -m venv .venv && .venv/bin/pip install genanki==0.13.1")

OUT = ROOT / "data" / "anki" / "longman-awl.apkg"

# Reuse the Longman printer from the ielts command, so cards look like `./ielts define`.
_loader = importlib.machinery.SourceFileLoader("ieltscli", str(ROOT / "ielts"))
_spec = importlib.util.spec_from_loader("ieltscli", _loader)
cli = importlib.util.module_from_spec(_spec)
_loader.exec_module(cli)

# Fixed IDs: never change these, or Anki will treat the deck as a new one.
MODEL_ID = 1733651101
DECK_ID = 1733651102
DECK_NAME = "Longman Academic Word List"
STARS = {"3": "★★★", "2": "★★☆", "1": "★☆☆"}
BASE_FORMS = [("ize", "ise"), ("ization", "isation"), ("ally", ""), ("ily", "y"), ("ly", ""),
              ("ation", "e"), ("ation", ""), ("ation", "ate"), ("ion", "e"), ("ion", ""),
              ("ivity", "ive"), ("ity", ""), ("ity", "e"), ("ness", ""), ("ment", ""), ("al", "")]
COBUILD_SENSES = 4
GRAMMAR = re.compile(r"\b(N-[A-Z]+|VERB|ADJ|ADV|CONJ|PREP|PHRASE|DET|PRON|QUANT|NUM|PHR-[A-Z]+)\b")  # how many COBUILD meanings to show (the full Longman entry follows)

CSS = """
.card { font-family: -apple-system, "Segoe UI", Roboto, sans-serif; font-size: 18px;
        color: #222; background: #fdfcf8; text-align: left; max-width: 46em; margin: auto; }
.word { font-size: 2.1em; font-weight: 700; text-align: center; margin-top: .4em; }
.pron { font-size: 1.1em; text-align: center; color: #555; margin-top: .2em; }
.pos  { text-align: center; color: #777; font-style: italic; margin-top: .3em; }
.marks { text-align: center; color: #b07d00; margin-top: .3em; letter-spacing: .05em; }
h3 { font-size: .8em; text-transform: uppercase; letter-spacing: .08em; color: #888;
     margin: 1.2em 0 .3em; border-bottom: 1px solid #e3e0d6; }
.pre { white-space: pre-wrap; font-size: .9em; line-height: 1.45; }
.ex { color: #555; }
details summary { cursor: pointer; color: #888; font-size: .8em; text-transform: uppercase;
                  letter-spacing: .08em; margin-top: 1.2em; }
.nightMode .card, .night_mode .card { color: #e8e6e1; background: #1e1e1e; }
.nightMode .ex, .night_mode .ex, .nightMode .pron, .night_mode .pron { color: #aaa; }
"""

FRONT = """<div class="word">{{Word}}</div>
<div class="pron">{{Pronunciation}}</div>
<div class="pos">{{POS}}</div>
<div class="marks">{{Marks}}</div>"""

BACK = """{{FrontSide}}
<hr id="answer">
{{#Cobuild}}<h3>COBUILD</h3><div class="pre">{{Cobuild}}</div>{{/Cobuild}}
<h3>Longman</h3><div class="pre">{{Longman}}</div>
{{#Collocations}}<details><summary>Collocations</summary><div class="pre">{{Collocations}}</div></details>{{/Collocations}}"""

FIELDS = ["Key", "Word", "Pronunciation", "POS", "Marks", "Cobuild", "Longman", "Collocations"]
MODEL = genanki.Model(
    MODEL_ID, "Longman AWL word",
    fields=[{"name": f} for f in FIELDS],
    templates=[{"name": "Word → meaning", "qfmt": FRONT, "afmt": BACK}],
    css=CSS, sort_field_index=1)


def lines_html(lines):
    """Text lines -> HTML; example lines (•) shown in grey."""
    out = []
    for ln in lines:
        e = html.escape(ln)
        out.append('<span class="ex">%s</span>' % e if ln.lstrip().startswith("•") else e)
    return "<br>".join(out)


def cobuild_short(con, word):
    """The first few COBUILD meanings, each with its first example."""
    keep, senses, ex_taken = [], 0, True
    for w in (word, word.replace("percent", "per cent"), "co-" + word[2:] if word.startswith("co") else word):
        row = con.execute("SELECT text FROM entries WHERE head = ? ORDER BY id LIMIT 1", (w,)).fetchone()
        if row:
            break
    if not row:  # COBUILD lists -ly / -ation words etc. under their base word: show that, labelled
        for a, b in BASE_FORMS:
            if word.endswith(a) and len(word) - len(a) >= 3:
                base = word[:-len(a)] + b
                row = con.execute("SELECT text FROM entries WHERE head = ? ORDER BY id LIMIT 1",
                                  (base,)).fetchone()
                if row:
                    keep.append("(no entry for %s; this is %s)" % (word, base))
                    break
    if not row:
        return ""
    lines = row[0].splitlines()
    for i, ln in enumerate(lines):
        s = ln.strip()
        if senses == 0 and not s.startswith("□") and not re.match(r"\d+ ", s):
            # before the numbered meanings: a one-meaning entry has its definition here
            if GRAMMAR.search(s) and len(s.split()) > 6:
                keep.append(s)
                ex_taken = False
            continue
        if s.startswith(("SYNONYMS", "COLLOCATIONS", "▸", "→", "●")) or re.match(r"\d+ → see", s):
            if s.startswith(("SYNONYMS", "COLLOCATIONS")):
                break
            continue
        if re.match(r"\d+ ", s):
            senses += 1
            if senses > COBUILD_SENSES:
                break
            keep.append(s)
            ex_taken = False
        elif s.startswith("□") and not ex_taken and keep:
            keep.append("   • " + s.lstrip("□ ").strip())
            ex_taken = True
    return lines_html(keep)


def main():
    lg = sqlite3.connect(ROOT / "dictionary" / "longman-ldoce5.sqlite")
    cb = sqlite3.connect(ROOT / "data" / "cobuild.db")
    # Every homograph of an AWL headword (e.g. issue¹ noun too, when only issue² verb is marked).
    awl = {h.strip().lower() for (h,) in lg.execute("SELECT HWD FROM core WHERE CORE LIKE '%<AC>%'")}
    words = {}
    for cid, hwd, xml in lg.execute("SELECT id, HWD, CORE FROM core ORDER BY lower(HWD), HOMNUM"):
        if hwd.strip().lower() in awl:
            words.setdefault(hwd.strip().lower(), []).append((cid, hwd.strip(), ET.fromstring(xml)))

    notes = []
    for key, homs in words.items():
        word = homs[0][1]
        pron, pos, level, longman, collo = "", [], "", [], []
        for cid, _, root in homs:
            head = root.find("Head")
            if head is not None:
                pc = head.find("PronCodes")
                if pc is not None and not pron:
                    pron = cli._pron(pc)
                for p in head.findall("POS"):
                    if cli._flat(p) not in pos:
                        pos.append(cli._flat(p))
                lv = head.find("LEVEL")
                if lv is not None and lv.get("value", "") > level:
                    level = lv.get("value", "")
            body = cli._entry(root)
            if len(homs) > 1:  # keep each homograph's first line so noun/verb are told apart
                longman += ([""] if longman else []) + [body[0]] + body[1:]
            else:
                longman += body[1:]
            for (bx,) in lg.execute("SELECT collocations FROM collocations WHERE id = ?", (cid,)):
                collo += cli._box(bx, "COLLOCATIONS")[1:]
        marks = " · ".join(x for x in (STARS.get(level, ""), "AWL") if x)
        fields = [key, html.escape(word), html.escape(pron), html.escape(", ".join(pos)),
                  marks, cobuild_short(cb, key), lines_html(longman), lines_html(collo)]
        notes.append((-(int(level) if level else 0), key, fields))

    notes.sort()
    deck = genanki.Deck(DECK_ID, DECK_NAME)
    for i, (_, key, fields) in enumerate(notes):
        lv = fields[4].split(" · ")[0]
        tag = {"★★★": "top3000", "★★☆": "top6000", "★☆☆": "top9000"}.get(lv, "unstarred")
        deck.add_note(genanki.Note(model=MODEL, fields=fields, due=i, tags=["AWL", tag],
                                   guid=genanki.guid_for("ldoce-awl", key)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck).write_to_file(str(OUT))
    counts = {}
    for n in deck.notes:
        counts[n.tags[1]] = counts.get(n.tags[1], 0) + 1
    print("wrote %s: %d cards (%s)" % (OUT.relative_to(ROOT), len(deck.notes),
                                     ", ".join("%s %d" % kv for kv in counts.items())))


if __name__ == "__main__":
    main()
