"""把 docs/作品介绍.md 排版成 docx（再转 PDF）。

只支持本文件用到的 Markdown 子集：标题、段落、列表、表格、图片、引用、代码块、
行内 **粗体** 与 `代码`。不引第三方包，只用 python-docx 与 Pillow。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SRC = DOCS / "作品介绍.md"
OUT = DOCS / "作品介绍.docx"

GREEN = RGBColor(0x2F, 0x5D, 0x50)
DARK = RGBColor(0x22, 0x30, 0x2B)
GRAY = RGBColor(0x5B, 0x6B, 0x64)

# 全部用开源字体：Noto Serif SC / Noto Sans SC / Source Code Pro（SIL OFL 1.1）
CN_BODY = "Noto Serif SC"
CN_HEAD = "Noto Sans SC"
EN_BODY = "Noto Serif SC"
MONO = "Source Code Pro"


def set_font(run, cn=CN_BODY, en=EN_BODY, size=None, bold=None, color=None):
    run.font.name = en
    run._element.rPr.rFonts.set(qn("w:eastAsia"), cn)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def shade(element, color):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    element.append(shd)


def para_shade(paragraph, color):
    shade(paragraph._p.get_or_add_pPr(), color)


def add_page_number(paragraph):
    run = paragraph.add_run()
    for instr in ("begin", "PAGE", "end"):
        el = OxmlElement("w:fldChar" if instr != "PAGE" else "w:instrText")
        if instr == "PAGE":
            el.set(qn("xml:space"), "preserve")
            el.text = "PAGE"
        else:
            el.set(qn("w:fldCharType"), instr)
        run._r.append(el)
    set_font(run, size=9, color=GRAY)


def setup(document):
    section = document.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.4)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.4)
    section.right_margin = Cm(2.4)

    normal = document.styles["Normal"]
    normal.font.name = EN_BODY
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), CN_BODY)
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = DARK
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(4)

    for name, size in (("Heading 1", 17), ("Heading 2", 13.5)):
        style = document.styles[name]
        style.font.name = CN_HEAD
        style.element.rPr.rFonts.set(qn("w:eastAsia"), CN_HEAD)
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = GREEN
        style.paragraph_format.space_before = Pt(16)
        style.paragraph_format.space_after = Pt(8)
        style.paragraph_format.keep_with_next = True

    # 页脚：左标题，右页码
    footer = section.footer.paragraphs[0]
    footer.text = ""
    tab_stops = footer.paragraph_format.tab_stops
    tab_stops.add_tab_stop(Cm(16.2), 2)  # 2 = right
    run = footer.add_run("AI 个人学习导师 · 作品介绍\t")
    set_font(run, size=9, color=GRAY)
    add_page_number(footer)


def add_cover(document, title, meta_lines):
    for _ in range(3):
        document.add_paragraph()

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("《计算与智能导论》团队作品")
    set_font(run, cn=CN_HEAD, size=13, color=GREEN)

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run(title)
    set_font(run, cn=CN_HEAD, size=30, bold=True, color=DARK)

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("作 品 介 绍")
    set_font(run, cn=CN_HEAD, size=20, color=GREEN)

    document.add_paragraph()
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("画像 · 记忆 · 反馈闭环")
    set_font(run, size=12, color=GRAY)

    for _ in range(3):
        document.add_paragraph()

    for line in meta_lines:
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(line)
        set_font(run, size=11, color=DARK)

    for _ in range(3):
        document.add_paragraph()
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("2026 年 12 月")
    set_font(run, size=12, color=DARK)

    document.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def add_inline(paragraph, text, size=10.5, color=DARK):
    for token in re.split(r"(\*\*.+?\*\*|`[^`]+`)", text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            set_font(run, size=size, bold=True, color=color)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            set_font(run, en=MONO, size=size - 1, color=color)
        else:
            run = paragraph.add_run(token)
            set_font(run, size=size, color=color)


def add_image(document, alt, rel):
    path = (DOCS / rel).resolve()
    if not path.exists():
        raise SystemExit(f"图片缺失：{path}")
    with Image.open(path) as img:
        ratio = img.height / img.width
    width = Cm(15.2)
    height = width * ratio
    if height > Cm(16.5):
        height = Cm(16.5)
        width = height / ratio
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(2)
    p.add_run().add_picture(str(path), width=width, height=height)
    cap = document.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(12)
    run = cap.add_run(alt)
    set_font(run, size=9, color=GRAY)


def add_table(document, rows):
    header, body = rows[0], rows[1:]
    table = document.add_table(rows=1, cols=len(header))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    tbl_pr = table._tbl.tblPr
    margins = OxmlElement("w:tblCellMar")
    for side, width in (("top", 40), ("bottom", 40), ("left", 90), ("right", 90)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(width))
        el.set(qn("w:type"), "dxa")
        margins.append(el)
    tbl_pr.append(margins)
    hdr = table.rows[0]
    tr_pr = hdr._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    tr_pr.append(th)
    cs = OxmlElement("w:cantSplit")
    cs.set(qn("w:val"), "true")
    tr_pr.append(cs)
    for i, cell_text in enumerate(header):
        cell = hdr.cells[i]
        cell.text = ""
        p = cell.paragraphs[0]
        add_inline(p, cell_text, size=9)
        for run in p.runs:
            run.font.bold = True
        shade(cell._tc.get_or_add_tcPr(), "E3EEE9")
    for row in body:
        added = table.add_row()
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        added._tr.get_or_add_trPr().append(cs)
        cells = added.cells
        for i, cell_text in enumerate(row[: len(header)]):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.line_spacing = 1.05
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            add_inline(p, cell_text, size=9)
    document.add_paragraph()


def add_code(document, lines):
    for i, line in enumerate(lines):
        p = document.add_paragraph()
        p.paragraph_format.left_indent = Cm(0.5)
        p.paragraph_format.line_spacing = 1.05
        p.paragraph_format.space_before = Pt(2 if i == 0 else 0)
        p.paragraph_format.space_after = Pt(2 if i == len(lines) - 1 else 0)
        para_shade(p, "F2F5F3")
        run = p.add_run(line if line else " ")
        set_font(run, en=MONO, size=9, color=DARK)
    document.add_paragraph()


def build():
    text = SRC.read_text(encoding="utf-8")
    lines = text.splitlines()

    title = next((line[2:].strip() for line in lines if line.startswith("# ")), "作品介绍")
    body_start = 0
    for i, line in enumerate(lines):
        if line.startswith("## "):
            body_start = i
            break

    cover_meta = []
    started = False
    for line in lines[:body_start]:
        if line.startswith("> "):
            started = True
            cover_meta.append(line[2:].strip())
        elif started and not line.strip():
            continue
        elif started:
            break
    cover_meta = [item for item in cover_meta if not item.startswith("课程：")]

    document = Document()
    setup(document)
    add_cover(document, title, cover_meta)

    i = body_start
    buffer: list[str] = []

    def flush():
        nonlocal buffer
        if not buffer:
            return
        joined = "".join(buffer).strip()
        buffer = []
        if not joined:
            return
        p = document.add_paragraph()
        p.paragraph_format.first_line_indent = Cm(0.74)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        add_inline(p, joined)

    while i < len(lines):
        line = lines[i]
        raw = line.rstrip()

        if raw.startswith("```"):
            flush()
            code = []
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i].rstrip())
                i += 1
            i += 1
            add_code(document, code)
            continue

        if raw.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = lines[i].strip()
                if not re.match(r"^\|[\s:|-]+\|$", row):
                    cells = [c.strip() for c in row.strip("|").split("|")]
                    rows.append(cells)
                i += 1
            if rows:
                add_table(document, rows)
            continue

        m = re.match(r"^!\[(.*?)\]\((.*?)\)\s*$", raw)
        if m:
            flush()
            add_image(document, m.group(1), m.group(2))
            i += 1
            continue

        m = re.match(r"^(#{2,3})\s+(.*)$", raw)
        if m:
            flush()
            level = len(m.group(1))
            heading = m.group(2).strip()
            p = document.add_paragraph(style=f"Heading {level - 1}")
            add_inline(p, heading, size=17 if level == 2 else 13.5, color=GREEN)
            for run in p.runs:
                run.font.bold = True
            i += 1
            continue

        m = re.match(r"^\s*[-*]\s+(.*)$", raw)
        if m:
            flush()
            p = document.add_paragraph(style="List Bullet")
            p.paragraph_format.line_spacing = 1.4
            p.paragraph_format.space_after = Pt(2)
            add_inline(p, m.group(1))
            i += 1
            continue

        m = re.match(r"^\s*(\d+)\.\s+(.*)$", raw)
        if m:
            flush()
            p = document.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.95)
            p.paragraph_format.first_line_indent = Cm(-0.55)
            p.paragraph_format.line_spacing = 1.4
            p.paragraph_format.space_after = Pt(2)
            run = p.add_run(f"{m.group(1)}. ")
            set_font(run, size=10.5, bold=True, color=DARK)
            add_inline(p, m.group(2))
            i += 1
            continue

        if raw.startswith(">"):
            flush()
            quote = raw[1:].strip()
            p = document.add_paragraph()
            p.paragraph_format.left_indent = Cm(0.6)
            p.paragraph_format.space_after = Pt(3)
            para_shade(p, "F4F8F6")
            add_inline(p, quote, size=9.5, color=GRAY)
            i += 1
            continue

        if not raw.strip():
            flush()
            i += 1
            continue

        buffer.append(raw)
        i += 1

    flush()

    document.core_properties.title = f"{title} · 作品介绍"
    document.core_properties.author = "AI 个人学习导师团队"
    document.core_properties.subject = "《计算与智能导论》团队作品"
    document.save(OUT)
    print("saved", OUT)


if __name__ == "__main__":
    sys.exit(build())
