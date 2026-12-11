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

CSS = """
.card { font-family: -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
        font-size: 19px; line-height: 1.55; color: #1f2328; background: #fffdf8;
        text-align: left; max-width: 38em; margin: 0 auto; padding: 0 .6em 9em; }
/* 9em of empty space at the bottom: AnkiWeb's answer buttons float over the end of the card */
.word  { font-size: 2.2em; font-weight: 700; text-align: center; margin-top: .5em; }
.pron  { text-align: center; color: #57606a; font-size: 1.05em; }
.pos   { text-align: center; color: #8c959f; font-style: italic; }
.marks { text-align: center; color: #b07d00; letter-spacing: .06em; font-size: .9em; }
hr#answer { border: 0; border-top: 1px solid #e6e1d3; margin: 1em 0; }
.main { background: #eef4ff; border-left: 4px solid #3b6fd8; border-radius: 6px;
        padding: .6em .9em; margin: .4em 0 1em; }
.main .def { font-size: 1.08em; }
.label { font-size: .68em; font-weight: 600; letter-spacing: .09em; text-transform: uppercase;
         color: #8c959f; margin: 1.1em 0 .2em; }
.tag { font-size: .7em; color: #8c959f; border: 1px solid #d0d7de; border-radius: 4px;
       padding: 0 .35em; margin-left: .3em; white-space: nowrap; }
.sp  { font-size: .66em; font-weight: 600; letter-spacing: .05em; text-transform: uppercase;
       background: #f6ecd0; color: #7a5a00; border-radius: 4px; padding: .1em .45em;
       margin-right: .35em; vertical-align: .12em; }
.hom { font-weight: 700; margin: 1em 0 .1em; }
.hom .tag { font-weight: 400; }
ol.senses { padding-left: 1.5em; margin: .2em 0; }
ol.senses > li { margin: .55em 0; }
ol.subs { list-style: lower-alpha; padding-left: 1.3em; margin: .2em 0; }
.syn { font-size: .85em; color: #1a7f37; white-space: nowrap; }
ul.exs { list-style: none; margin: .25em 0 0; padding-left: .8em; border-left: 2px solid #e6e1d3; }
ul.exs li { color: #57606a; font-style: italic; margin: .15em 0; }
.pat { font-style: normal; font-weight: 600; color: #1f2328; }
.family { margin-top: .8em; font-size: .92em; }
.forms { color: #8c959f; font-size: .8em; margin: .1em 0 .3em; }
.see { color: #8c959f; font-size: .8em; white-space: nowrap; }
.note { font-style: normal; color: #6e5a2a; font-size: .9em; }
details.mx { margin: .1em 0 0 .8em; }
details.mx summary { font-size: .62em; color: #8c959f; background: none; border: 0; padding: 0; }
details { margin-top: .9em; }
summary { cursor: pointer; display: inline-block; font-size: .68em; font-weight: 600;
          letter-spacing: .09em; text-transform: uppercase; color: #3b6fd8; background: #eef4ff;
          border: 1px solid #c9d8f5; border-radius: 6px; padding: .25em .7em; }
details[open] > summary { margin-bottom: .3em; }
.colhead { font-size: .68em; letter-spacing: .09em; color: #8c959f; margin: .7em 0 .1em; }
.col { margin: .25em 0; }
.col b { color: #1f2328; }
.gloss { color: #57606a; }
.nightMode .card, .night_mode .card { color: #e6edf3; background: #1c1f24; }
.nightMode summary, .night_mode summary { background: #1d2b44; border-color: #2f4a7a; color: #8fb3ff; }
.nightMode .main, .night_mode .main { background: #1d2b44; }
.nightMode .sp, .night_mode .sp { background: #4a3c12; color: #f0d58a; }
.nightMode ul.exs li, .night_mode ul.exs li, .nightMode .pron, .night_mode .pron,
.nightMode .gloss, .night_mode .gloss { color: #a9b1ba; }
.nightMode .pat, .night_mode .pat, .nightMode .col b, .night_mode .col b { color: #e6edf3; }
"""

FRONT = """<div class="word">{{Word}}</div>
<div class="pron">{{Pronunciation}}</div>
<div class="pos">{{POS}}</div>
<div class="marks">{{Marks}}</div>"""

BACK = """{{FrontSide}}
<hr id="answer">
{{Cobuild}}
<div class="label">Longman</div>
{{Longman}}
{{#Collocations}}<details><summary>Collocations</summary>{{Collocations}}</details>{{/Collocations}}"""

FIELDS = ["Key", "Word", "Pronunciation", "POS", "Marks", "Cobuild", "Longman", "Collocations"]
MODEL = genanki.Model(
    MODEL_ID, "Longman AWL word",
    fields=[{"name": f} for f in FIELDS],
    templates=[{"name": "Word → meaning", "qfmt": FRONT, "afmt": BACK}],
    css=CSS, sort_field_index=1)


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
                senses[-1][2].append(esc(cob_example(ex)))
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

    def one(d, lab, exs):
        out = '<span class="def">%s</span>' % esc(d)
        if lab:
            out += '<span class="tag">%s</span>' % esc(lab)
        return out + fold(exs)

    head = '<div class="label">Main meaning (COBUILD%s)</div>' % (", at " + esc(base) if base else "")
    out = head + '<div class="main">%s</div>' % one(*senses[0])
    if len(senses) > 1:
        out += ('<details><summary>%d more COBUILD meanings</summary><ol class="senses" start="2">%s</ol>'
                '</details>' % (len(senses) - 1, "".join("<li>%s</li>" % one(*s) for s in senses[1:])))
    if extra:
        out += ('<details><summary>COBUILD synonyms &amp; collocations</summary><div class="col">%s</div></details>'
                % "<br>".join(esc(x) for x in extra))
    return out


# ---------- Longman ----------

NOTE_TAGS = ("Hint", "GramBox", "UsageBox", "F2NBox")


def fold(items, ul_class="exs"):
    """First SHOW_EXAMPLES items shown, the rest behind a small '+N more' switch."""
    if not items:
        return ""
    li = lambda xs: "".join("<li>%s</li>" % x for x in xs)
    out = '<ul class="%s">%s</ul>' % (ul_class, li(items[:SHOW_EXAMPLES]))
    if len(items) > SHOW_EXAMPLES:
        out += ('<details class="mx"><summary>+%d more</summary><ul class="%s">%s</ul></details>'
                % (len(items) - SHOW_EXAMPLES, ul_class, li(items[SHOW_EXAMPLES:])))
    return out


def note_html(el):
    return '<span class="note">Note: %s</span>' % esc(flat(el))


def example_items(info):
    """Every example in an ExpandableInformation element: plain ones, patterns with theirs, notes."""
    out = []
    for ch in info:
        if ch.tag == "EXAMPLE":
            out.append(esc(flat(ch)))
        elif ch.tag in ("GramExa", "ColloExa"):
            pat = " ".join(("[+ %s]" if x.tag == "PROPFORMPREP" else "%s") % flat(x)
                           for x in ch if x.tag != "EXAMPLE")
            exs = [esc(flat(x)) for x in ch.findall("EXAMPLE")]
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
            parts.append('<span class="syn">%s %s</span>' % ("≈" if t == "SYN" else "≠", esc(flat(ch))))
        elif t == "RELATEDWD":
            parts.append('<span class="syn">→ %s</span>' % esc(flat(ch)))
        elif t in ("REGISTERLAB", "GEO", "GRAM", "POS"):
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
                    exs = [esc(flat(x)) for x in t.findall("EXAMPLE")]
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
        freq = " ".join(flat(f) for f in head.findall("FREQ"))
        if freq:
            extra.append("[%s]" % freq)
        for g in head.findall("GRAM"):
            extra.append("[%s]" % flat(g))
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
            out += ('<details><summary>%d more meanings</summary><ol class="senses" start="%d">%s</ol></details>'
                    % (len(senses) - SHOW_SENSES, SHOW_SENSES + 1,
                       "".join("<li>%s</li>" % s for s in senses[SHOW_SENSES:])))
    if phr:
        out += "<details><summary>Phrasal verbs</summary>%s</details>" % "".join(phr)
    if family:
        out += '<div class="family">Word family: %s</div>' % " · ".join(family)
    if tail:
        out += "<details><summary>Usage notes</summary>%s</details>" % "".join(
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
                        exs.append(esc(flat(x)))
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
        pron, pos, level, longman, collo = "", [], "", "", ""
        for cid, _, root in homs:
            head = root.find("Head")
            if head is not None:
                pc = head.find("PronCodes")
                if pc is not None and not pron:
                    pron = pron_of(pc)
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
                longman += "<details><summary>Thesaurus (similar words)</summary>%s</details>" % collocations_html(bx)
            for (x,) in lg.execute("SELECT sense FROM etymology WHERE id = ?", (cid,)):
                hist = [flat(c) for c in ET.fromstring("<x>%s</x>" % x)]
                if hist:
                    longman += ('<details><summary>Word history</summary><div class="col">%s</div></details>'
                                % "<br>".join(esc(h) for h in hist))
        marks = " · ".join(x for x in (STARS.get(level, ""), "AWL") if x)
        fields = [key, esc(word), esc(pron), esc(", ".join(pos)), marks,
                  cobuild_html(cb, key), longman, collo]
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
    return deck


if __name__ == "__main__":
    main()
