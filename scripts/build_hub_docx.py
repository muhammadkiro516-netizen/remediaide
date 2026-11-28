"""Build 00_MULAI_DI_SINI.docx (Drive hub document) from docs/cac/HUB_DRIVE.md.

  ml/.venv/bin/python scripts/build_hub_docx.py <out.docx>
Supports the small Markdown subset used in HUB_DRIVE.md: #/## headings, paragraphs, "- " bullets, pipe tables,
**bold** and `code` spans. URLs become clickable hyperlinks.
"""

import re
import sys
from pathlib import Path

import docx
from docx.enum.text import WD_COLOR_INDEX  # noqa: F401  (kept for readers who extend styles)
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

ROOT = Path(__file__).resolve().parents[1]
URL = re.compile(r"(https?://[^\s|)]+)")


def add_link(par, url):
    rid = par.part.relate_to(url, "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
                             is_external=True)
    h = OxmlElement("w:hyperlink")
    h.set(qn("r:id"), rid)
    r = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    c = OxmlElement("w:color")
    c.set(qn("w:val"), "1D4ED8")
    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rpr.append(c)
    rpr.append(u)
    r.append(rpr)
    t = OxmlElement("w:t")
    t.text = url
    r.append(t)
    h.append(r)
    par._p.append(h)


def add_inline(par, text):
    for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|https?://[^\s|)]+)", text):
        if not part:
            continue
        if part.startswith("**"):
            par.add_run(part[2:-2]).bold = True
        elif part.startswith("`"):
            run = par.add_run(part[1:-1])
            run.font.name = "Menlo"
            run.font.size = Pt(9.5)
        elif URL.fullmatch(part):
            add_link(par, part)
        else:
            par.add_run(part)


def main():
    out = Path(sys.argv[1])
    lines = (ROOT / "docs/cac/HUB_DRIVE.md").read_text().splitlines()
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(11)
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("# "):
            h = d.add_heading(ln[2:], level=0)
            h.runs[0].font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
        elif ln.startswith("## "):
            d.add_heading(ln[3:], level=1)
        elif ln.startswith("- "):
            add_inline(d.add_paragraph(style="List Bullet"), ln[2:])
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip("|").split("|")]
                if not all(set(c) <= set("- :") for c in cells):
                    rows.append(cells)
                i += 1
            t = d.add_table(rows=len(rows), cols=len(rows[0]))
            t.style = "Light Grid Accent 1"
            for r, cells in enumerate(rows):
                for c, txt in enumerate(cells):
                    p = t.cell(r, c).paragraphs[0]
                    add_inline(p, txt)
                    if r == 0:
                        for run in p.runs:
                            run.bold = True
            continue
        elif ln.strip():
            buf = [ln]
            while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^(#|- |\|)", lines[i + 1]):
                i += 1
                buf.append(lines[i])
            add_inline(d.add_paragraph(), " ".join(buf))
        i += 1
    d.save(out)
    print("wrote", out)


if __name__ == "__main__":
    main()
