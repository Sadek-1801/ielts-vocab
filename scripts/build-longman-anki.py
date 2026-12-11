#!/usr/bin/env python3
"""Build an Anki deck of the Academic Word List words from the Longman (LDOCE) file.

    ./scripts/build-longman-anki.py          -> data/anki/longman-awl.apkg

One card per word (all its homographs together). Front: word, pronunciation,
word type, stars. Back, made to be read quickly:
  - the main meaning (COBUILD's first, full-sentence definition) + one example
  - Longman's meanings as a short numbered list, at most 2 examples each
  - folded away: more COBUILD meanings, rarer Longman meanings, collocations
New cards come in order of importance: ★★★ words first, then ★★☆, ★☆☆, unstarred.
Every word keeps the same ID between builds, so re-importing updates the cards
and keeps your review history.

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

/* front */
.hw   { text-align: center; }
.word { font-size: 2.6em; font-weight: 700; line-height: 1.1; letter-spacing: -.01em; }
.syl  { font-family: var(--sans); font-size: .8em; color: var(--faint); letter-spacing: .08em; margin-top: .35em; }
.ipa  { font-family: var(--sans); font-size: 1.05em; color: var(--muted); margin-top: .5em; }
.pos  { font-style: italic; color: var(--muted); }
.marks { font-family: var(--sans); font-size: .78em; color: var(--muted); margin-top: .5em; }
.marks .stars { color: #c08a00; letter-spacing: .1em; margin-right: .6em; }
hr#answer { border: 0; border-top: 1px solid var(--rule); margin: 1.4em 0 1.2em; }

/* the main meaning: big and first */
.lead { font-size: 1.15em; line-height: 1.5; margin: 0 0 .3em; }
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

FRONT = """<div class="hw">
<div class="word">{{Word}}</div>
{{Pronunciation}}
<div class="marks">{{Marks}}</div>
</div>"""

BACK = """{{FrontSide}}
<hr id="answer">
{{Cobuild}}
<h2 class="sec">Longman</h2>
{{Longman}}
{{#Collocations}}<details><summary>Collocations</summary><div class="box">{{Collocations}}</div></details>{{/Collocations}}"""

FIELDS = ["Key", "Word", "Pronunciation", "POS", "Marks", "Cobuild", "Longman", "Collocations"]
MODEL = genanki.Model(
    MODEL_ID, "Longman AWL word",
    fields=[{"name": f} for f in FIELDS],
    templates=[{"name": "Word → meaning", "qfmt": FRONT, "afmt": BACK}],
    css=CSS, sort_field_index=1)


# ---------- examples: mark the word like a highlighter ----------

MARK = {"re": None}


def set_word(word):
    """Match the word and its forms in examples: accurate -> accurately, issue -> issued."""
    stem = word.lower()
    if len(stem) > 4 and stem[-1] in "ey":
        stem = stem[:-1]
    MARK["re"] = re.compile(r"\b(%s[a-z]*)" % re.escape(stem), re.I)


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


def collocations_html(xml):
    """A Longman COLLOCATIONS or THESAURUS box: headings, each word/collocation in bold, its meaning, examples."""
    out = []

    def walk(el):
        for ch in el:
            if ch.tag in ("HEADING", "SECHEADING"):
                txt = flat(ch)
                if not re.match(r"(?i)sense \d", txt):
                    out.append('<div class="colhead">%s</div>' % esc(txt.upper()))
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
        set_word(key)
        pron, pos, level, longman, collo, syl = "", [], "", "", "", ""
        for cid, _, root in homs:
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
                collo += collocations_html(bx)
            for (bx,) in lg.execute("SELECT thesaurus FROM thesaurus WHERE id = ?", (cid,)):
                longman += '<details><summary>Similar words (Longman thesaurus)</summary><div class="box">%s</div></details>' % collocations_html(bx)
            for (x,) in lg.execute("SELECT sense FROM etymology WHERE id = ?", (cid,)):
                hist = [flat(c) for c in ET.fromstring("<x>%s</x>" % x)]
                if hist:
                    longman += ('<details><summary>Word history</summary><div class="raw">%s</div></details>'
                                % "<br>".join(esc(h) for h in hist))
        marks = ('<span class="stars">%s</span>' % STARS[level] if level in STARS else "") + "Academic Word List"
        pron_html = ('<div class="syl">%s</div>' % esc(syl) if syl and syl.count("·") else "") + \
            '<div class="ipa">%s <span class="pos">%s</span></div>' % (esc(pron), esc(", ".join(pos)))
        fields = [key, esc(word), pron_html, esc(", ".join(pos)), marks,
                  cobuild_html(cb, key), longman, collo]
        notes.append((-(int(level) if level else 0), key, fields, level))

    notes.sort()
    deck = genanki.Deck(DECK_ID, DECK_NAME)
    for i, (_, key, fields, level) in enumerate(notes):
        tag = {"3": "top3000", "2": "top6000", "1": "top9000"}.get(level, "unstarred")
        deck.add_note(genanki.Note(model=MODEL, fields=fields, due=i, tags=["AWL", tag],
                                   guid=genanki.guid_for("ldoce-awl", key)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    genanki.Package(deck).write_to_file(str(OUT))
    counts = {}
    for n in deck.notes:
        counts[n.tags[1]] = counts.get(n.tags[1], 0) + 1
    print("wrote %s: %d cards (%s)" % (OUT.relative_to(ROOT), len(deck.notes),
                                     ", ".join("%s %d" % kv for kv in counts.items())))
    return deck


if __name__ == "__main__":
    main()
