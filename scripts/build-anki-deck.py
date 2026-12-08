#!/usr/bin/env python3
"""Build an Anki deck from every vocab/*.md file.

    ./scripts/build-anki-deck.py      -> site/ielts-vocab.apkg

One sub-deck per passage, under "IELTS Vocabulary". Every word keeps the same
ID between builds, so importing a newer file into Anki adds the new words and
updates changed ones without touching your review history.
The GitHub Pages workflow builds this file too, so the latest deck can always be
downloaded from https://sadek-1801.github.io/ielts-vocab/ielts-vocab.apkg
"""
import importlib.util
import os
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
try:
    import genanki
except ImportError:  # use the project's own small Python environment (.venv) if it has genanki
    venv_py = ROOT / ".venv" / "bin" / "python"
    if venv_py.exists() and Path(sys.executable).resolve() != venv_py.resolve():
        os.execv(str(venv_py), [str(venv_py), __file__] + sys.argv[1:])
    sys.exit("needs genanki: python3 -m venv .venv && .venv/bin/pip install genanki==0.13.1")
OUT = ROOT / "site" / "ielts-vocab.apkg"

# Reuse the word-list reader from the website builder, so both read the same files the same way.
_spec = importlib.util.spec_from_file_location("vocabpage", ROOT / "scripts" / "build-vocab-page.py")
vocabpage = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vocabpage)

# Fixed IDs: never change these, or Anki will treat the deck as a new one.
MODEL_ID = 1733651001
ROOT_DECK = "IELTS Vocabulary"

FIELDS = ["Key", "Word", "POS", "Pronunciation", "Meaning", "Family", "SynAnt",
          "Collocations", "Examples", "Passage", "Source", "Page"]
PART_FIELD = [("Pronunciation", "Pronunciation"), ("Meaning", "Meaning"),
              ("Word family", "Family"), ("Synonyms", "SynAnt"),
              ("Collocations", "Collocations"), ("Examples", "Examples")]

CSS = """
.card{font-family:"Source Sans 3",Arial,sans-serif;font-size:19px;line-height:1.45;color:#222;background:#fff;text-align:left;max-width:640px;margin:0 auto;padding:6px}
.word{font-family:Georgia,serif;font-size:34px;font-weight:700;color:#c8102e;text-align:center;margin-top:18px}
.pos{text-align:center;color:#666;font-size:16px;margin-top:2px}
.pron{text-align:center;font-size:18px;margin:6px 0 14px}
.meaning{font-size:21px;margin:10px 0 14px}
.row{margin:7px 0}.lab{font-size:12px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#888;display:block}
.passage{border-left:3px solid #c8102e;padding:4px 10px;margin:14px 0;color:#333;font-style:italic}
.src{font-size:13px;color:#888;margin-top:14px}
.mine{font-size:12px;font-weight:600;color:#777;border:1px solid #ccc;border-radius:4px;padding:0 4px;font-style:normal}
.nightMode .card,.night_mode .card{color:#eee;background:#1e1e1e}.nightMode .word,.night_mode .word{color:#ff6b6b}
"""

FRONT = """<div class="word">{{Word}}</div><div class="pos">{{POS}}</div>"""
BACK = """{{FrontSide}}<hr id="answer">
<div class="pron">{{Pronunciation}}</div>
<div class="meaning">{{Meaning}}</div>
{{#Passage}}<div class="passage">{{Passage}}</div>{{/Passage}}
{{#Examples}}<div class="row"><span class="lab">Examples</span>{{Examples}}</div>{{/Examples}}
{{#Collocations}}<div class="row"><span class="lab">Collocations</span>{{Collocations}}</div>{{/Collocations}}
{{#SynAnt}}<div class="row"><span class="lab">Synonyms / antonyms</span>{{SynAnt}}</div>{{/SynAnt}}
{{#Family}}<div class="row"><span class="lab">Word family</span>{{Family}}</div>{{/Family}}
<div class="src">{{Source}} · Longman {{Page}}</div>"""

MODEL = genanki.Model(
    MODEL_ID, "IELTS Word (Longman)",
    fields=[{"name": f} for f in FIELDS],
    templates=[{"name": "Word → meaning", "qfmt": FRONT, "afmt": BACK}],
    css=CSS, sort_field_index=1)


def stable_id(text):
    """A fixed number made from a name, so a deck keeps the same ID every build."""
    return 1_000_000_000 + zlib.crc32(text.encode("utf-8")) % 1_000_000_000


def main():
    groups = [vocabpage.parse(p) for p in sorted(vocabpage.VOCAB.glob("*.md"))]
    groups = [g for g in groups if g["words"]]
    groups.sort(key=lambda g: (g["book"], g["test"], g["id"]))
    decks, total = [], 0
    for g in groups:
        name = "%s::Cambridge %02d · Test %d · %s" % (
            ROOT_DECK, g["book"], g["test"], g["id"].rsplit("-", 2)[-2].title() + " " + g["id"].rsplit("-", 1)[-1])
        deck = genanki.Deck(stable_id(g["id"]), name)
        for w in g["words"]:
            f = dict.fromkeys(FIELDS, "")
            f["Key"] = "%s/%s" % (g["id"], w["head"])
            f["Word"] = vocabpage.inline(w["head"])
            f["POS"] = w["pos"]
            f["Passage"] = w["passage"]
            f["Source"] = "%s — %s" % (g["source"].split(" · PDF")[0], g["title"])
            f["Page"] = w["page"]
            for label, value in w["parts"]:
                for start, field in PART_FIELD:
                    if label.startswith(start) and not f[field]:
                        f[field] = value
            if w["notes"]:
                f["Examples"] += "<br>" + "<br>".join(w["notes"])
            deck.add_note(genanki.Note(model=MODEL, fields=[f[k] for k in FIELDS],
                                       guid=genanki.guid_for(f["Key"]), sort_field=w["head"]))
            total += 1
        decks.append(deck)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(decks).write_to_file(str(OUT))
    print("wrote %s: %d cards in %d sub-deck(s)" % (OUT.relative_to(ROOT), total, len(decks)))
    for d in decks:
        print("  %s (%d)" % (d.name, len(d.notes)))


if __name__ == "__main__":
    main()
