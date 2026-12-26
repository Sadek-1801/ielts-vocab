#!/usr/bin/env python3
"""Build the word-bank web page from every vocab/*.md file.

    ./scripts/build-vocab-page.py        -> site/index.html (the GitHub Pages site)

The page design lives in scripts/vocab-page.html; this script only reads the
word lists, turns them into data, and puts that data into the page.
To add words: save a new vocab/<test>.md (one list per test) in the same format, run this
again and push: GitHub builds and publishes the site.
"""
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VOCAB = ROOT / "vocab"
TEMPLATE = ROOT / "scripts" / "vocab-page.html"
OUT = ROOT / "site" / "index.html"


def inline(md):
    """Small, safe Markdown -> HTML: escape first, then bold / italic / code."""
    s = html.escape(md.strip(), quote=False)
    s = re.sub(r"\*{1,3}\(mine([^)]*)\)\*{1,3}", r'<span class="mine">mine\1</span>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", s)
    s = re.sub(r"`(.+?)`", r"<code>\1</code>", s)
    return s


def parse(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    title = re.sub(r"^#\s*(Vocabulary\s*[—-]\s*)?", "", lines[0]).strip().strip('"“”')
    source = lines[1].strip() if len(lines) > 1 else ""
    m = re.search(r"Cambridge IELTS (\d+)\D+Test (\d+)", source)
    group = {"id": path.stem, "title": inline(title), "source": inline(source),
             "book": int(m.group(1)) if m else 0, "test": int(m.group(2)) if m else 0,
             "words": []}
    word = None
    for raw in lines[2:]:
        line = raw.rstrip()
        h = re.match(r"^##\s+(\d+)\.\s+(.+?)\s+—\s+(.*)$", line)
        if h:
            n, head, rest = h.groups()
            # Longman's importance stars and Academic Word List mark: · ★★☆ AWL
            lv = re.search(r"·\s*([★☆]{3}(?:\s+AWL)?|AWL)\s*$", rest)
            pos = rest[:lv.start()].strip(" ·") if lv else rest
            word = {"id": "%s-%s" % (path.stem, n), "n": int(n),
                    "head": head.strip(), "pos": inline(pos),
                    "level": lv.group(1) if lv else "", "passage": "",
                    "parts": [], "notes": []}
            group["words"].append(word)
            continue
        if not word:
            continue
        p = re.match(r"^\*\*Passage:\*\*\s*(.*)$", line)
        f = re.match(r"^\d\.\s+\*\*(.+?):\*\*\s*(.*)$", line)
        note = re.match(r"^\s+-\s+(.*)$", line)
        if p:
            word["passage"] = inline(p.group(1))
        elif f:
            word["parts"].append([f.group(1), inline(f.group(2))])
        elif note:
            word["notes"].append(inline(note.group(1)))
    return group


def main():
    groups = [parse(p) for p in sorted(VOCAB.glob("*.md"))]
    groups = [g for g in groups if g["words"]]
    groups.sort(key=lambda g: (g["book"], g["test"], g["id"]))
    data = json.dumps(groups, ensure_ascii=False).replace("</", "<\\/")
    page = TEMPLATE.read_text(encoding="utf-8").replace("/*DATA*/[]", data)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page, encoding="utf-8")
    total = sum(len(g["words"]) for g in groups)
    print("wrote %s: %d words from %d list(s)" % (OUT.relative_to(ROOT), total, len(groups)))


if __name__ == "__main__":
    main()
