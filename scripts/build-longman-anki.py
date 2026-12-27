#!/usr/bin/env python3
"""Build an Anki deck of the Academic Word List words from the Longman (LDOCE) file.

    ./scripts/build-longman-anki.py          -> data/anki/longman-awl.apkg

One card per word (all its homographs together), made to be answered in seconds:
  Front  the word and one example sentence.
  Back   pronunciation, ONE short meaning (Longman), the same sentence, sound for
         both, up to 3 common word partners and the opposite.
  "More from the dictionaries" (closed) keeps the full COBUILD and Longman entries.

Sound: recordings made on this computer with Piper, a free offline voice (British,
public-domain training data). Single words are spoken from Longman's own phonetic
spelling. Recordings are kept in data/anki/audio/, so only new ones are made.
    .venv/bin/pip install genanki==0.13.1 piper-tts lameenc
    data/anki/voice/en_GB-cori-high.onnx (+ .onnx.json) from
    huggingface.co/rhasspy/piper-voices  en/en_GB/cori/high
Use --no-audio to build without sound.

New cards come in order of importance: ★★★ words first, then ★★☆, ★☆☆, unstarred;
shuffled inside each group so that look-alikes (accurate, accurately) are apart.
Every word keeps the same ID between builds, so re-importing updates the cards
and keeps your review history. Coming from the version before 2026-12-16 (no Meaning /
Sentence fields), set these when importing, or the cards stay as they were:
"Merge note types" on, "Update notes" and "Update note types" = Always.
Cards already in Anki keep their old order of new words.

The deck is copied dictionary content, so it stays on this computer (data/ is
never committed or published).
"""
import copy
import hashlib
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
AUDIO = ROOT / "data" / "anki" / "audio"
VOICE = ROOT / "data" / "anki" / "voice" / "en_GB-cori-high.onnx"

# Reuse the Longman helpers from the ielts command (text of an element, pronunciation).
_loader = importlib.machinery.SourceFileLoader("ieltscli", str(ROOT / "ielts"))
_spec = importlib.util.spec_from_loader("ieltscli", _loader)
cli = importlib.util.module_from_spec(_spec)
_loader.exec_module(cli)
flat, pron_of = cli._flat, cli._pron
esc = html.escape

# Fixed IDs: never change these, or Anki will treat the deck as a new one.
MODEL_ID = 1733651101
DECK_ID = 1733651102
DECK_NAME = "Longman Academic Word List"
STARS = {"3": "★★★", "2": "★★☆", "1": "★☆☆"}
SHOW_SENSES = 4      # Longman meanings shown; the rest are folded away
SHOW_EXAMPLES = 2    # examples per meaning
MAX_PARTNERS = 3     # word partners on the quick part of the card
GRAMMAR = re.compile(r"\b(N-[A-Z]+|VERB|ADJ|ADV|CONJ|PREP|PHRASE|DET|PRON|QUANT|NUM|PHR-[A-Z]+)\b")
BASE_FORMS = [("ize", "ise"), ("ization", "isation"), ("ally", ""), ("ily", "y"), ("ly", ""),
              ("ation", "e"), ("ation", ""), ("ation", "ate"), ("ion", "e"), ("ion", ""),
              ("ivity", "ive"), ("ity", ""), ("ity", "e"), ("ness", ""), ("ment", ""), ("al", "")]

# Design: a learner's-dictionary page. Serif for the word and its meanings, plain sans for
# real-English examples, and one highlighter mark on the word inside every example (the way
# you mark words in a reading passage). System fonts only: AnkiWeb, AnkiDroid and Anki for
# Mac don't reliably load font files. Night mode via .nightMode, phones via .mobile.
CSS = """
.card {
  --paper: #ffffff; --ink: #1b2430; --muted: #5b6573; --faint: #98a1ad; --rule: #e3e7ec;
  --blue: #1f5fa8; --marker: #ffe45c; --marker-ink: #1b2430;
  --serif: Charter, "Bitstream Charter", "Sitka Text", Cambria, Georgia, serif;
  --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans", Ubuntu, sans-serif;
  font-family: var(--serif); font-size: 19px; line-height: 1.6; color: var(--ink);
  background: var(--paper); text-align: left;
  max-width: 36em; margin: 0 auto; padding: 1.6em 1.1em 5em;
}
/* 5em of empty space at the bottom (just taller than the button bar): AnkiWeb's answer buttons float over the end of the card */
.card.nightMode, .nightMode .card {
  --paper: #15191f; --ink: #e3e7ed; --muted: #a3acb8; --faint: #6f7884; --rule: #2a313b;
  --blue: #86b4f0; --marker: #6b5a12; --marker-ink: #fff3c4;
}
.mobile .card, .card.mobile { font-size: 17px; padding: 1em .8em 5em; }

/* the quick card: word, sentence, one meaning */
.quick { text-align: center; }
.word { font-size: 2.7em; font-weight: 700; line-height: 1.1; letter-spacing: -.01em; overflow-wrap: anywhere; }
.ipa  { font-family: var(--sans); font-size: 1.05em; color: var(--muted); margin-top: .55em; }
.pos  { font-style: italic; }
.mean { font-size: 1.5em; line-height: 1.35; }
.sent { font-family: var(--sans); font-size: 1.12em; line-height: 1.55; max-width: 24em; margin: 1.1em auto 0; }
.play { display: flex; gap: 1.2em; justify-content: center; margin-top: 1.1em;
        font-family: var(--sans); font-size: .78em; color: var(--muted); }
.play > span { display: inline-flex; align-items: center; gap: .4em; }
.replay-button, .replaybutton { margin: 0; }
.replay-button svg, .replaybutton svg { width: 36px; height: 36px; display: block; }
.replay-button svg circle, .replaybutton svg circle { fill: none; stroke: var(--faint); }
.replay-button svg path, .replaybutton svg path { fill: var(--ink); }
.small { font-family: var(--sans); font-size: .76em; color: var(--muted); margin-top: 1.5em; }
.partners, .opp { font-family: var(--sans); font-size: .95em; line-height: 1.85; }
.opp + .small, .partners + .small { margin-top: .7em; }
details.more { margin-top: 1.6em; border-top: 1px solid var(--rule); padding-top: .5em; }
details.more > summary { text-align: center; font-size: .85em; padding: .6em 0; }
details.more > summary::before { width: auto; margin-right: .3em; }
.marks { font-family: var(--sans); font-size: .78em; color: var(--muted); margin: .3em 0 1em; }
.marks .stars { color: #c08a00; letter-spacing: .1em; margin: 0 .6em; }
hr#answer { border: 0; border-top: 1px solid var(--rule); margin: 1.4em 0 1.2em; }

/* inside "More": the full entries */
.lead { font-size: 1.1em; line-height: 1.5; margin: 0 0 .3em; }
.src  { font-family: var(--sans); font-size: .62em; color: var(--faint); margin-left: .4em; white-space: nowrap; }

/* sections */
h2.sec { font-family: var(--sans); font-size: .78em; font-weight: 600; color: var(--blue);
         margin: 1.8em 0 .4em; padding-top: .9em; border-top: 1px solid var(--rule); }
.hom { font-weight: 700; margin: 1.1em 0 .1em; }
.hom i { font-weight: 400; color: var(--muted); }
.forms { font-family: var(--sans); font-size: .72em; color: var(--faint); margin: 0 0 .3em; }

/* meanings */
ol.senses { padding-left: 1.4em; margin: .3em 0; }
ol.senses > li { margin: .75em 0; padding-left: .15em; }
ol.senses > li::marker { font-family: var(--sans); font-size: .8em; color: var(--faint); }
ol.subs { list-style: lower-alpha; padding-left: 1.3em; margin: .3em 0; }
.sp { font-family: var(--sans); font-size: .74em; font-weight: 600; color: var(--blue); margin-right: .45em; }
.tag { font-family: var(--sans); font-size: .66em; color: var(--muted); border: 1px solid var(--rule);
       border-radius: 3px; padding: 0 .3em; margin: 0 .2em; white-space: nowrap; vertical-align: .1em; }
.syn, .see { font-family: var(--sans); font-size: .74em; color: var(--muted); white-space: nowrap; margin-left: .3em; }

/* examples: plain sans, the word marked */
ul.exs { list-style: none; margin: .3em 0 0; padding: 0 0 0 .9em; }
ul.exs li { font-family: var(--sans); font-size: .86em; line-height: 1.5; color: var(--muted); margin: .25em 0; }
mark { background: linear-gradient(transparent 12%, var(--marker) 12%, var(--marker) 88%, transparent 88%);
       color: var(--marker-ink); padding: 0 .12em; border-radius: 2px; }
.pat { font-weight: 600; color: var(--ink); }
.note { color: var(--muted); font-style: italic; }
.family { font-size: .92em; margin-top: 1em; }
.family b { font-weight: 700; }

/* folded parts: plain links that say what they open */
details { margin: .5em 0; }
summary { font-family: var(--sans); font-size: .78em; color: var(--blue); cursor: pointer;
          list-style: none; padding: .35em 0; }
summary::-webkit-details-marker { display: none; }
summary::before { content: "+"; display: inline-block; width: 1em; font-weight: 700; }
details[open] > summary::before { content: "\\2212"; }
summary:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; }
details.mx { margin: 0 0 0 .9em; }
details.mx summary { font-size: .7em; color: var(--faint); padding: .1em 0; }
.box { font-size: .92em; }
.colhead { font-family: var(--sans); font-size: .74em; font-weight: 600; color: var(--muted); margin: .9em 0 .1em; }
.col { margin: .35em 0; }
.gloss { color: var(--muted); font-family: var(--sans); font-size: .9em; }
.raw { font-family: var(--sans); font-size: .8em; color: var(--muted); line-height: 1.5; }
"""

FRONT = """<div class="quick">
<div class="word">{{Word}}</div>
{{#Sentence}}<div class="sent">{{Sentence}}</div>{{/Sentence}}
</div>"""

BACK = """<div class="quick">
<div class="word">{{Word}}</div>
<div class="ipa">{{Pronunciation}} <span class="pos">{{POS}}</span></div>
<hr id="answer">
<div class="mean">{{Meaning}}</div>
{{#Sentence}}<div class="sent">{{Sentence}}</div>{{/Sentence}}
{{#Word Audio}}<div class="play"><span>{{Word Audio}} word</span>{{#Sentence Audio}}<span>{{Sentence Audio}} sentence</span>{{/Sentence Audio}}</div>{{/Word Audio}}
{{#Partners}}<div class="small">Often used like this</div><div class="partners">{{Partners}}</div>{{/Partners}}
{{#Opposite}}<div class="small">Opposite</div><div class="opp">{{Opposite}}</div>{{/Opposite}}
</div>
<details class="more"><summary>More from the dictionaries</summary>
<div class="marks">{{Marks}}</div>
{{Cobuild}}
<h2 class="sec">Longman</h2>
{{Longman}}
{{#Collocations}}<details><summary>Collocations</summary><div class="box">{{Collocations}}</div></details>{{/Collocations}}
</details>"""

# The first 8 fields are the old ones, in the old order: Anki matches them by name on import.
FIELDS = ["Key", "Word", "Pronunciation", "POS", "Marks", "Cobuild", "Longman", "Collocations",
          "Meaning", "Sentence", "Word Audio", "Sentence Audio", "Partners", "Opposite"]
MODEL = genanki.Model(
    MODEL_ID, "Longman AWL word",
    fields=[{"name": f} for f in FIELDS],
    templates=[{"name": "Word → meaning", "qfmt": FRONT, "afmt": BACK}],
    css=CSS, sort_field_index=1)


# ---------- examples: mark the word like a highlighter ----------

MARK = {"re": None}


def set_word(word):
    """Match the word and its forms in examples: accurate -> accurately, issue -> issued."""
    stem = re.escape(word.lower())
    if len(word) > 4 and word[-1].lower() in "ey":
        stem = stem[:-1]
    elif len(word) == 4 and word[-1].lower() == "y":  # levy -> levies, but rely -/-> relative
        stem = stem[:-1] + "[yi]"
    MARK["re"] = re.compile(r"\b(%s[a-z]*)" % stem, re.I)


def ex_html(text):
    t = esc(text)
    return MARK["re"].sub(r"<mark>\1</mark>", t) if MARK["re"] else t


# ---------- COBUILD ----------

def cob_clean(s):
    """'1 ADJ [usu ADJ n] Accurate information is ... [FORMAL]' -> ('Accurate information is ...', 'formal')."""
    m = GRAMMAR.search(s)
    if m:
        s = s[m.start():]
    s = re.sub(r"^((?:[A-Z]+(?:-[A-Z]+)+|[A-Z]{2,}|\[[^\]]*\]|in BRIT, also use \S+|also \S+)[;,]?\s+)+", "", s)
    label = ""
    m = re.search(r"\s*\[([A-Z][A-Z ]+)\]\s*$", s)
    if m:
        label, s = m.group(1).lower(), s[:m.start()]
    return s.strip(), label


def cob_example(s):
    s = s.lstrip("□ ").split(" ●")[0]
    return re.sub(r"^(\[[^\]]*\]\s*)+", "", s).strip()


def cobuild_senses(con, word):
    """[(definition, label, example)] for the first COBUILD meanings; note if a base word was used."""
    row, note = None, ""
    for w in (word, word.replace("percent", "per cent"), "co-" + word[2:] if word.startswith("co") else word):
        row = con.execute("SELECT text FROM entries WHERE head = ? ORDER BY id LIMIT 1", (w,)).fetchone()
        if row:
            break
    if not row:  # COBUILD lists -ly / -ation words etc. under their base word
        for a, b in BASE_FORMS:
            if word.endswith(a) and len(word) - len(a) >= 3:
                base = word[:-len(a)] + b
                row = con.execute("SELECT text FROM entries WHERE head = ? ORDER BY id LIMIT 1",
                                  (base,)).fetchone()
                if row:
                    note = base
                    break
    if not row:
        return [], "", []
    senses, numbered, extra = [], False, []
    for ln in row[0].splitlines():
        s = ln.strip()
        if extra or s.startswith(("SYNONYMS", "COLLOCATIONS")):  # COBUILD's own boxes, kept as text
            extra.append(s)
            continue
        if re.match(r"\d+ ", s):
            numbered = True
            if "→" in s[:8] or not GRAMMAR.search(s):
                continue
            senses.append(list(cob_clean(s)) + [[]])
        elif s.startswith("□"):
            if senses:
                ex, _, derived = s.partition(" ●")
                senses[-1][2].append(ex_html(cob_example(ex)))
                if derived:  # '● ac|cu|rate|ly ADV …' = a related word listed inside the meaning
                    senses[-1][2].append('<span class="note">%s</span>'
                                         % esc(re.sub(r"\s*\[[^\]]*\]", "", derived.strip().replace("|", ""))))
        elif not numbered and GRAMMAR.search(s) and len(s.split()) > 6:  # one-meaning entry
            senses.append(list(cob_clean(s)) + [[]])
    return [s for s in senses if len(s[0].split()) > 3], note, extra


def cobuild_html(con, word):
    senses, base, extra = cobuild_senses(con, word)
    if not senses:
        return ""

    def one(d, lab, exs, src=""):
        out = esc(d) + ('<span class="tag">%s</span>' % esc(lab) if lab else "") + src
        return out, fold(exs)

    src = '<span class="src">COBUILD%s</span>' % (", under " + esc(base) if base else "")
    d, exs = one(*senses[0], src=src)
    out = '<p class="lead">%s</p>%s' % (d, exs)
    if len(senses) > 1:
        n = len(senses) - 1
        out += ('<details><summary>Show %d more COBUILD meaning%s</summary><ol class="senses" start="2">%s</ol>'
                '</details>' % (n, "s" if n > 1 else "", "".join("<li>%s%s</li>" % one(*s) for s in senses[1:])))
    if extra:
        rows = []
        for x in extra:  # 'SYNONYMS emerge VERB' / '1' / 'appear: A woman appeared at ...'
            m = re.match(r"^([A-Za-z][\w '/-]*?(?: \+ [\w '/-]+)?):\s*(.+)$", x)
            if x.startswith(("SYNONYMS", "COLLOCATIONS")):
                rows.append('<div class="colhead">%s</div>' % ("Synonyms" if x.startswith("SYN") else "Collocations"))
            elif re.fullmatch(r"\d+", x):
                rows.append('<div class="colhead">for meaning %s</div>' % x)
            elif m:
                rows.append('<div class="col"><b>%s</b> <span class="gloss">%s</span></div>'
                            % (esc(m.group(1)), ex_html(m.group(2))))
            elif x:
                rows.append('<div class="col">%s</div>' % esc(x))
        out += ('<details><summary>COBUILD synonyms and collocations</summary><div class="box">%s</div></details>'
                % "".join(rows))
    return out


# ---------- Longman ----------

NOTE_TAGS = ("Hint", "GramBox", "UsageBox", "F2NBox")
GRAM_WORDS = {"C": "countable", "U": "uncountable", "T": "takes an object", "I": "no object"}


def gram_plain(text):
    """Longman's grammar letters in words: [C] -> countable, [T] -> takes an object."""
    return re.sub(r"\b([CUTI])\b", lambda m: GRAM_WORDS[m.group(1)], text)


def fold(items, ul_class="exs"):
    """First SHOW_EXAMPLES items shown, the rest behind a small '+N more' switch."""
    if not items:
        return ""
    li = lambda xs: "".join("<li>%s</li>" % x for x in xs)
    out = '<ul class="%s">%s</ul>' % (ul_class, li(items[:SHOW_EXAMPLES]))
    if len(items) > SHOW_EXAMPLES:
        out += ('<details class="mx"><summary>%d more example%s</summary><ul class="%s">%s</ul></details>'
                % (len(items) - SHOW_EXAMPLES, "s" if len(items) - SHOW_EXAMPLES > 1 else "",
                   ul_class, li(items[SHOW_EXAMPLES:])))
    return out


def note_html(el):
    return '<span class="note">%s</span>' % esc(flat(el))


def example_items(info):
    """Every example in an ExpandableInformation element: plain ones, patterns with theirs, notes."""
    out = []
    for ch in info:
        if ch.tag == "EXAMPLE":
            out.append(ex_html(flat(ch)))
        elif ch.tag in ("GramExa", "ColloExa"):
            pat = " ".join(("[+ %s]" if x.tag == "PROPFORMPREP" else "%s") % flat(x)
                           for x in ch if x.tag != "EXAMPLE")
            exs = [ex_html(flat(x)) for x in ch.findall("EXAMPLE")]
            out.append('<span class="pat">%s</span>%s' % (esc(pat), " — " + "<br>".join(exs) if exs else ""))
        elif ch.tag in NOTE_TAGS:
            out.append(note_html(ch))
        elif flat(ch):
            out.append(esc(flat(ch)))
    return out


def sense_html(s):
    """One meaning: signpost, labels, phrase, definition, SYN/OPP, see-also, examples, sub-meanings."""
    parts, items, subs, phrase, refs = [], [], [], "", []
    for ch in s:
        t = ch.tag
        if t == "SIGNPOST":
            parts.append('<span class="sp">%s</span>' % esc(flat(ch)))
        elif t == "LEXUNIT":
            phrase = flat(ch)
        elif t == "Variant" and phrase:
            phrase += " (%s)" % flat(ch)
        elif t == "DEF":
            parts.append(("<b>%s</b> — " % esc(phrase) if phrase else "") + esc(flat(ch)))
            phrase = ""
        elif t in ("SYN", "OPP"):
            parts.append('<span class="syn">%s %s</span>' % ("similar:" if t == "SYN" else "opposite:", esc(flat(ch))))
        elif t == "RELATEDWD":
            parts.append('<span class="syn">→ %s</span>' % esc(flat(ch)))
        elif t == "GRAM":
            parts.append('<span class="tag">%s</span>' % esc(gram_plain(flat(ch))))
        elif t in ("REGISTERLAB", "GEO", "POS"):
            parts.append('<span class="tag">%s</span>' % esc(flat(ch)))
        elif t in ("Thesref", "Crossref"):
            refs += [flat(x) for x in ch if x.tag == "Crossrefto"] or [flat(ch)]
        elif t == "ExpandableInformation":
            items += example_items(ch)
        elif t in NOTE_TAGS:
            items.append(note_html(ch))
        elif t == "Subsense":
            subs.append(sense_html(ch))
        elif t == "PronCodes":
            parts.append(esc(pron_of(ch)))
    if phrase:
        parts.append("<b>%s</b>" % esc(phrase))
    if refs:
        parts.append('<span class="see">see also: %s</span>' % esc(", ".join(dict.fromkeys(refs))))
    body = " ".join(parts) + fold(items)
    if subs:
        body += '<ol class="subs">%s</ol>' % "".join("<li>%s</li>" % x for x in subs)
    return body


def entry_html(root, show_head):
    """One homograph: its meanings (rarer ones folded away), phrasal verbs, word family, notes."""
    head = root.find("Head")
    senses, phr, family, tail = [], [], [], []
    for ch in root:
        if ch.tag == "Sense":
            senses.append(sense_html(ch))
        elif ch.tag == "SpokenSect":
            senses += [sense_html(x) + ' <span class="tag">spoken</span>' for x in ch if x.tag == "Sense"]
        elif ch.tag == "PhrVbEntry":
            h = ch.find("Head")
            name = esc(" ".join(flat(x) for x in h if x.tag in ("PHRVBHWD", "OBJECT"))) if h is not None else ""
            phr.append('<div class="hom">%s <span class="tag">phrasal verb</span></div><ol class="senses">%s</ol>'
                       % (name, "".join("<li>%s</li>" % sense_html(x) for x in ch.findall("Sense"))))
        elif ch.tag == "Tail":
            for t in ch:
                if t.tag == "RunOn":
                    w = " ".join(pron_of(x) if x.tag == "PronCodes" else flat(x)
                                 for x in t if x.tag not in ("EXAMPLE", "DERIV"))
                    d = t.find("DERIV")
                    exs = [ex_html(flat(x)) for x in t.findall("EXAMPLE")]
                    family.append("<b>%s</b> <i>%s</i>%s" % (
                        esc(flat(d)) if d is not None else "", esc(w),
                        '<ul class="exs"><li>%s</li></ul>' % "</li><li>".join(exs) if exs else ""))
                elif t.tag == "Crossref":
                    tail.append("See also: " + esc(", ".join(flat(x) for x in t if x.tag == "Crossrefto")))
                elif flat(t):
                    tail.append(esc(flat(t)))
    out = ""
    if show_head and head is not None:
        pos = ", ".join(flat(p) for p in head.findall("POS"))
        lv = head.find("LEVEL")
        out += '<div class="hom">%s%s%s</div>' % (
            esc(flat(head.find("HWD"))), " <i>%s</i>" % esc(pos) if pos else "",
            '<span class="tag">%s</span>' % STARS[lv.get("value")] if lv is not None and lv.get("value") in STARS else "")
    if head is not None:
        extra = []
        freq = [flat(f) for f in head.findall("FREQ")]
        if freq:  # S2 W3 -> top 2,000 in speech, top 3,000 in writing
            extra.append("Very common: " + ", ".join(
                "top %s,000 in %s" % (f[1], "speech" if f[0] == "S" else "writing") for f in freq if len(f) == 2) + ".")
        for g in head.findall("GRAM"):
            extra.append("Grammar: %s." % gram_plain(flat(g)))
        for v in head:
            if v.tag in ("Variant", "AmEVariant", "BrEVariant"):
                extra.append("(%s%s)" % ({"AmEVariant": "AmE ", "BrEVariant": "BrE "}.get(v.tag, ""), flat(v)))
        inf = head.find("Inflections")
        if inf is not None:
            extra.append("(%s)" % ", ".join(flat(x) for x in inf if x.tag != "PronCodes"))
        if extra:
            out += '<div class="forms">%s</div>' % esc(" ".join(extra))
    if senses:
        out += '<ol class="senses">%s</ol>' % "".join("<li>%s</li>" % s for s in senses[:SHOW_SENSES])
        if len(senses) > SHOW_SENSES:
            out += ('<details><summary>Show %d more Longman meanings</summary><ol class="senses" start="%d">%s</ol></details>'
                    % (len(senses) - SHOW_SENSES, SHOW_SENSES + 1,
                       "".join("<li>%s</li>" % s for s in senses[SHOW_SENSES:])))
    if phr:
        out += "<details><summary>Phrasal verbs</summary><div class=\"box\">%s</div></details>" % "".join(phr)
    if family:
        out += '<div class="family">Related words: %s</div>' % ", ".join(family)
    if tail:
        out += '<details><summary>Usage notes</summary><div class="box">%s</div></details>' % "".join(
            '<div class="col">%s</div>' % t for t in tail)
    return out


# Longman's collocation headings name the partner word's kind, not the headword's: under "verbs"
# in the box for "category" come "belong to a category", "fall into a category".
PARTNER_HEADINGS = {
    "verbs": "Verbs used with %s", "adjectives": "Adjectives used with %s",
    "nouns": "Nouns used with %s", "adverbs": "Adverbs used with %s",
    "phrases": "Phrases with %s", "phrase": "Phrases with %s",
}


def heading_text(txt, word):
    low = txt.strip().lower()
    if word and low in PARTNER_HEADINGS:
        return PARTNER_HEADINGS[low] % word
    if low == "common errors":
        return "Common mistakes"
    if "+" in low:  # a pattern such as "adjectives/noun + category", "category + noun"
        return low
    if low.startswith("senses "):
        return "Meanings " + txt.strip()[7:]
    return txt.strip()[:1].upper() + txt.strip()[1:]


def collocations_html(xml, word=None):
    """A Longman COLLOCATIONS or THESAURUS box: headings, each word/collocation in bold, its meaning, examples.
    Give word for a COLLOCATIONS box, so its headings say what the partner words go with."""
    out = []

    def walk(el):
        for ch in el:
            if ch.tag in ("HEADING", "SECHEADING"):
                txt = flat(ch)
                if not re.match(r"(?i)sense \d", txt):
                    out.append('<div class="colhead">%s</div>' % esc(heading_text(txt, word)))
            elif ch.tag in ("Collocate", "Exponent"):
                main, gloss, exs = [], "", []
                for x in ch:
                    if x.tag in ("COLLEXA", "THESEXA"):
                        exs.append(ex_html(flat(x)))
                    elif x.tag in ("COLLGLOSS", "DEF"):
                        gloss = flat(x)
                    else:
                        main.append(flat(x))
                line = "<b>%s</b>" % esc(" ".join(main))
                if gloss:
                    line += ' <span class="gloss">— %s</span>' % esc(gloss)
                line += fold(exs)
                out.append('<div class="col">%s</div>' % line)
            elif len(ch):
                walk(ch)

    walk(ET.fromstring(xml))
    return "".join(out)


# ---------- gaps in the dictionaries, filled by hand ----------

# Longman's first meaning isn't the one that IELTS texts use (appendix: the body part before the part
# of a book). Number of the meaning to use instead, counting from 0.
PICK = {"adjust": 1, "appendix": 1, "bond": 1, "compatible": 1, "consist": 1, "coordination": 1, "core": 1,
        "dispose": 1, "foundation": 1, "incompatible": 1, "internal": 3, "interpret": 2, "positive": 1,
        "sphere": 1, "unique": 1, "voluntary": 1, "volume": 1}
NO_BOX = {"odds", "proceeding"}  # their collocations box is about another meaning

# Not from a dictionary (shown as "mine" on the card): where Longman gives no example for the main
# meaning and COBUILD has none that fits, or where the meaning only points to another word.
MY_MEANINGS = {
    "interpretive": "explaining or trying to understand the meaning of something",
    "labor": "work, especially physical work (the American spelling of labour)",
    "labored": "needing a lot of effort (the American spelling of laboured)",
    "linkage": "a connection between two things",
    "orientate": "to aim something at a particular purpose or group of people",
    "orientated": "mainly aimed at a particular purpose or group of people",
    "proportionate": "the right size or amount compared with something else",
    "reactor": "a large machine that produces nuclear energy",
}
MY_SENTENCES = {
    "communicable": "Measles is a communicable disease that spreads quickly in schools.",
    "constituent": "The politician met her constituents to hear about their problems.",
    "contextualize": "The teacher contextualized the poem by describing the war.",
    "coordinate": "She coordinates the work of three research teams.",
    "coordinator": "The course coordinator will send you the timetable.",
    "detective": "The detective questioned everyone who was in the building.",
    "displacement": "The war caused the displacement of thousands of families.",
    "domesticated": "Dogs and cows are domesticated animals.",
    "dramatist": "Shakespeare is the most famous English dramatist.",
    "editorial": "The newspaper’s editorial criticized the new tax.",
    "empiricism": "Modern science is built on empiricism, not on guesswork.",
    "enabling": "Parliament passed an enabling law that gave the minister new powers.",
    "externalize": "Some children externalize their anger by shouting.",
    "facilitator": "The facilitator made sure that everyone in the group could speak.",
    "filing": "The office assistant does the typing and the filing.",
    "financier": "A wealthy financier paid for the new railway.",
    "globe": "The teacher pointed to Brazil on the globe.",
    "incorporated": "The company is now called Green Foods, Incorporated.",
    "index": "Look in the index to find the page about volcanoes.",
    "labored": "His labored breathing worried the doctor.",
    "levy": "The government levies a tax on cigarettes.",
    "logician": "The logician showed that the argument was false.",
    "migrate": "Many birds migrate to warmer countries in winter.",
    "neutrality": "The country kept its neutrality during the war.",
    "nonconformist": "He was a nonconformist who never followed the fashion.",
    "refined": "Refined sugar is pure white.",
    "sequencing": "Good sequencing of the lessons helps students to learn step by step.",
    "statistician": "A statistician studied the numbers to find a pattern.",
    "tracing": "He put thin paper over the map and made a tracing of it.",
    "transporter": "A car transporter was blocking the road.",
    "unapproachable": "The new manager seemed cold and unapproachable.",
    "undertake": "She agreed to undertake the research for the new book.",
    "unpublished": "The library has several of her unpublished poems.",
}
MINE = '<span class="src">mine</span>'


# ---------- the quick part of the card: one meaning, one sentence, word partners ----------

def rank(hom):
    """Homographs: the most common one first (issue noun ★★★ before issue verb ★★☆)."""
    head = hom[2].find("Head")
    lv = head.find("LEVEL") if head is not None else None
    return (int(lv.get("value") or 0) if lv is not None else 0, head is not None and head.find("AC") is not None)


def no_gloss(el):
    """An example without its '(= ...)' notes, which would give the meaning away on the front."""
    el = copy.deepcopy(el)
    for parent in list(el.iter()):
        for ch in list(parent):
            if ch.tag == "GLOSS":
                i = list(parent).index(ch)
                if i:
                    parent[i - 1].tail = (parent[i - 1].tail or "") + " " + (ch.tail or "")
                else:
                    parent.text = (parent.text or "") + " " + (ch.tail or "")
                parent.remove(ch)
    return re.sub(r"\s+([.,;:!?])", r"\1", flat(el)).replace("( )", "").strip()


def is_sentence(t):
    return bool(re.match(r"[‘'“\"(]?[A-Z0-9£$]", t)) and t.rstrip("’'”\")")[-1:] in (".", "?", "!")


def best_example(texts):
    """A full sentence with the word in it, of a comfortable length; '' if there is none."""
    texts = [t for t in texts if t and MARK["re"].search(t)]
    if not texts:
        return ""
    n = lambda t: len(t.split())
    return min(texts, key=lambda t: (not is_sentence(t), max(0, 6 - n(t)) + max(0, n(t) - 16), texts.index(t)))


def sense_examples(s):
    return [no_gloss(x) for info in s.findall("ExpandableInformation") for x in info.iter("EXAMPLE")]


def borrowed_example(lg, cb, word):
    """For a meaning without an example: COBUILD's for this word, else any Longman sentence that uses it."""
    exact = re.compile(r"\b%s(s|es|d|ed)?\b" % re.escape(word))
    cob, base, _ = cobuild_senses(cb, word)
    texts = [html.unescape(re.sub(r"<[^>]+>", "", x)) for s in (cob if base else cob[:1]) for x in s[2]]
    found = best_example([t for t in texts if exact.search(t) and not re.search(r"N-[A-Z]|/", t)])
    if not is_sentence(found):
        texts = []
        for (xml,) in lg.execute("SELECT CORE FROM core WHERE CORE LIKE ?", ("%" + word + "%",)):
            texts += [t for t in map(no_gloss, ET.fromstring(xml).iter("EXAMPLE")) if exact.search(t)]
        found = best_example([t for t in texts if is_sentence(t)]) or found
    return found


def main_sense(root, word):
    """(meaning, phrase): Longman's first meaning, as it lists the most common first, unless PICK says
    otherwise. The phrase is set when the meaning belongs to one: 'the media', 'consist of sth'."""
    names = {}
    for pv in root.iter("PhrVbEntry"):
        name = " ".join(flat(x) for x in pv.find("Head") if x.tag in ("PHRVBHWD", "OBJECT"))
        names.update((s, name) for s in pv.iter())
    senses = [s for s in root.iter() if s.tag in ("Sense", "Subsense") and s.find("DEF") is not None]
    s = senses[PICK.get(word, 0)]
    lex = s.find("LEXUNIT")
    return s, flat(lex) if lex is not None else names.get(s, "")


def spell_out(t):
    """'tell sb/sth' -> 'tell somebody / something'."""
    t = re.sub(r"\bsth\b", "something", re.sub(r"\bsb\b", "somebody", t))
    return " ".join(t.replace("/", " / ").split())


def partners(sense, word, boxes):
    """Up to 3 phrases the word is used in: Longman's patterns for this meaning, then its collocations box."""
    out = []

    def add(t):
        t = re.sub(r"\s*\([^)]*\)\s*$", "", t)
        t = spell_out(t)
        if MARK["re"].search(t) and t.lower() != word.lower() and len(t.split()) <= 9 and t not in out:
            out.append(t)

    for x in sense.iter():
        if x.tag == "ColloExa" and x.find("COLLO") is not None:
            add(flat(x.find("COLLO")))
    preps = []
    for x in sense.iter():
        if x.tag == "GramExa":
            for f in x:
                if f.tag == "PROPFORM":
                    add(flat(f))
                elif f.tag == "PROPFORMPREP" and flat(f) not in preps:
                    preps.append(flat(f))
    if preps:
        add("%s + %s" % (word, " / ".join(preps[:3])))
    for xml in boxes:
        for c in ET.fromstring(xml).iter("COLLOC"):
            if len(out) < MAX_PARTNERS:
                add(flat(c))
    bold = lambda t: MARK["re"].sub(r"<b>\1</b>", esc(t))
    return "<br>".join(bold(t) for t in out[:MAX_PARTNERS])


# ---------- sound ----------

def ipa_for_voice(pron):
    """Longman's British spelling of the sound -> the symbols the voice was trained on."""
    t = pron.strip("/").split("$")[0].split(",")[0]
    t = re.sub(r"[◂()\-\s]", "", t) if " " not in t.strip() else re.sub(r"[◂()\-]", "", t).strip()
    t = re.sub(r"e(?![ɪə])", "ɛ", t).replace("r", "ɹ").replace("g", "ɡ").replace("æ", "a")
    t = re.sub(r"([ˈˌ])([^aɑɒɔəɛeɜɪiʊuʌˈˌ ]+)", r"\2\1", t)  # the voice wants the stress mark next to the vowel
    t = re.sub(r"^ə(?!ʊ)", "ɐ", t)                              # about, appear
    return re.sub(r"(?<!ɪ)i(?=ˈ?[aəɒɛe])", "ɪʲ", t)               # react, appropriate


class Voice:
    """Makes the MP3s that are missing; names carry a hash of the text, so changed text gets a new file."""

    def __init__(self):
        self.piper, self.used = None, []

    def get(self, key, kind, text):
        slug = re.sub(r"[^a-z0-9]+", "-", key)
        name = "ldoce-awl-%s-%s-%s.mp3" % (slug, kind, hashlib.sha1(text.encode()).hexdigest()[:8])
        path = AUDIO / name
        if not path.exists():
            self.make(text, path)
        self.used.append(str(path))
        return "[sound:%s]" % name

    def make(self, text, path):
        import lameenc
        import numpy as np
        if self.piper is None:
            from piper_tts import PiperVoice, SynthesisConfig
            if not VOICE.exists():
                sys.exit("voice file missing: %s (see the top of this script), or use --no-audio" % VOICE)
            self.piper = PiperVoice.load(str(VOICE))
            AUDIO.mkdir(parents=True, exist_ok=True)
            # single words come out clearer when spoken calmly and a little slowly
            self.calm = SynthesisConfig(noise_scale=.33, noise_w_scale=.33, length_scale=1.15)
        chunks = list(self.piper.synthesize(text, self.calm if text.startswith("[[") else None))
        rate = chunks[0].sample_rate
        gap = np.zeros(int(rate * .15), dtype=np.int16)
        pcm = np.concatenate([x for c in chunks for x in (gap, c.audio_int16_array)] + [gap])
        enc = lameenc.Encoder()
        enc.set_bit_rate(40)
        enc.set_in_sample_rate(rate)
        enc.set_channels(1)
        enc.set_quality(2)
        enc.silence()
        data = bytes(enc.encode(pcm.tobytes())) + bytes(enc.flush())
        tmp = path.with_suffix(".part")
        tmp.write_bytes(data)
        tmp.rename(path)


def main():
    voice = None if "--no-audio" in sys.argv else Voice()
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
        best = max(homs, key=rank)  # the homograph the quick part is about (first one if equal)
        word = best[1]
        set_word(key)
        pron, pos, level, longman, collo, syl = "", [], "", "", "", ""
        for cid, hwd, root in homs:
            head = root.find("Head")
            if head is not None:
                pc = head.find("PronCodes")
                if pc is not None and not pron:
                    pron = pron_of(pc)
                hy = head.find("HYPHENATION")
                if hy is not None and not syl:
                    syl = flat(hy).replace("‧", " · ")
                for p in head.findall("POS"):
                    if flat(p) not in pos:
                        pos.append(flat(p))
                lv = head.find("LEVEL")
                if lv is not None and lv.get("value", "") > level:
                    level = lv.get("value", "")
            longman += entry_html(root, show_head=len(homs) > 1)
            for (bx,) in lg.execute("SELECT collocations FROM collocations WHERE id = ?", (cid,)):
                collo += collocations_html(bx, hwd)
            for (bx,) in lg.execute("SELECT thesaurus FROM thesaurus WHERE id = ?", (cid,)):
                longman += '<details><summary>Similar words (Longman thesaurus)</summary><div class="box">%s</div></details>' % collocations_html(bx)
            for (x,) in lg.execute("SELECT sense FROM etymology WHERE id = ?", (cid,)):
                hist = [flat(c) for c in ET.fromstring("<x>%s</x>" % x)]
                if hist:
                    longman += ('<details><summary>Word history</summary><div class="raw">%s</div></details>'
                                % "<br>".join(esc(h) for h in hist))
        marks = " ".join(x for x in (
            esc(syl) if "·" in syl else "",
            '<span class="stars">%s</span>' % STARS[level] if level in STARS else "",
            "Academic Word List") if x)

        bhead = best[2].find("Head")
        bpron = pron_of(bhead.find("PronCodes")) if bhead.find("PronCodes") is not None else pron
        bpos = ", ".join(flat(p) for p in bhead.findall("POS"))
        sense, phrase = main_sense(best[2], key)
        meaning = esc(flat(sense.find("DEF")))
        if phrase:
            meaning = "<b>%s</b> = %s" % (esc(spell_out(phrase)), meaning)
        if key in MY_MEANINGS:
            meaning = esc(MY_MEANINGS[key]) + MINE
        sentence = MY_SENTENCES.get(key) or best_example(sense_examples(sense))
        if not sentence:
            sentence = borrowed_example(lg, cb, key)
            print("  borrowed: %s = %s | %s" % (word, meaning, sentence)) if "-v" in sys.argv else None
        boxes = [b for (b,) in lg.execute("SELECT collocations FROM collocations WHERE id = ?", (best[0],))
                 if key not in NO_BOX]
        opp = sense.find("OPP")
        wa = voice.get(key, "word", "[[%s]]." % ipa_for_voice(bpron) if bpron else word) if voice else ""
        sa = voice.get(key, "sentence", sentence) if voice and sentence else ""
        fields = [key, esc(word), esc(bpron.replace("◂", "")), esc(bpos), marks, cobuild_html(cb, key), longman, collo,
                  meaning, ex_html(sentence) + (MINE if key in MY_SENTENCES else ""), wa, sa, partners(sense, word, boxes),
                  esc(flat(opp)) if opp is not None else ""]
        shuffle = hashlib.sha1(("order:" + key).encode()).hexdigest()  # same mixed order on every build
        notes.append((-(int(level) if level else 0), shuffle, key, fields, level))

    notes.sort()
    deck = genanki.Deck(DECK_ID, DECK_NAME)
    for i, (_, _, key, fields, level) in enumerate(notes):
        tag = {"3": "top3000", "2": "top6000", "1": "top9000"}.get(level, "unstarred")
        deck.add_note(genanki.Note(model=MODEL, fields=fields, due=i, tags=["AWL", tag],
                                   guid=genanki.guid_for("ldoce-awl", key)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck, media_files=voice.used if voice else []).write_to_file(str(OUT))
    counts = {}
    for n in deck.notes:
        counts[n.tags[1]] = counts.get(n.tags[1], 0) + 1
    print("wrote %s: %d cards (%s)" % (OUT.relative_to(ROOT), len(deck.notes),
                                     ", ".join("%s %d" % kv for kv in counts.items())))
    return deck


if __name__ == "__main__":
    main()
