"""生成展示 PPT（16:9，约 12 页），不依赖模板。"""

from __future__ import annotations

import shutil
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets"
OUT = DOCS / "展示PPT.pptx"
FINAL = DOCS / "AI个人学习导师-学习搭子-162610131胡晨鑫 162610129艾义欣.pptx"

GREEN = RGBColor(0x2F, 0x5D, 0x50)
DARK = RGBColor(0x1F, 0x3B, 0x32)
BODY = RGBColor(0x22, 0x30, 0x2B)
GRAY = RGBColor(0x5B, 0x6B, 0x64)
LIGHT = RGBColor(0xE3, 0xEE, 0xE9)
PAPER = RGBColor(0xF7, 0xF9, 0xF7)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ACCENT = RGBColor(0xB0, 0x74, 0x3F)

FONT = "Microsoft YaHei"
W, H = 13.333, 7.5


def set_font(run, size=None, bold=None, color=None, name=FONT):
    run.font.name = name
    rpr = run._r.get_or_add_rPr()
    for tag in ("a:ea", "a:cs"):
        el = rpr.find(qn(tag))
        if el is None:
            el = rpr.makeelement(qn(tag), {})
            rpr.append(el)
        el.set("typeface", name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color


def text(slide, x, y, w, h, content, size=18, bold=False, color=BODY,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, spacing=1.15, name=FONT):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = 0
    tf.margin_right = 0
    tf.margin_top = 0
    tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    lines = content.split("\n") if isinstance(content, str) else content
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        run = p.add_run()
        run.text = line
        set_font(run, size=size, bold=bold, color=color, name=name)
    return box


def rect(slide, x, y, w, h, fill=None, line=None, radius=False, width=1.0):
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,
        Inches(x), Inches(y), Inches(w), Inches(h),
    )
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
        shape.line.width = Pt(width)
    shape.shadow.inherit = False
    if radius:
        try:
            shape.adjustments[0] = 0.06
        except (IndexError, ValueError):
            pass
    shape.text_frame.text = ""
    return shape


def bg(slide, color=PAPER):
    rect(slide, 0, 0, W, H, fill=color)


def new_slide(prs, color=PAPER):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg(slide, color)
    return slide


def footer(slide, index):
    text(slide, 0.75, 7.02, 6, 0.3, "AI 个人学习导师 · 《计算与智能导论》团队作品", size=9, color=GRAY)
    text(slide, 11.3, 7.02, 1.2, 0.3, f"{index:02d}", size=9, color=GRAY, align=PP_ALIGN.RIGHT)


def header(slide, index, label, title, sub=None):
    text(slide, 0.75, 0.42, 8, 0.3, label.upper(), size=10.5, bold=True, color=GREEN)
    text(slide, 0.75, 0.72, 11.8, 0.6, title, size=28, bold=True, color=DARK)
    rect(slide, 0.75, 1.42, 11.83, 0.012, fill=LIGHT)
    if sub:
        text(slide, 0.75, 1.55, 11.5, 0.4, sub, size=12, color=GRAY)
    footer(slide, index)


def image_fit(slide, path, x, y, max_w, max_h):
    with Image.open(path) as img:
        ratio = img.height / img.width
    w = max_w
    h = w * ratio
    if h > max_h:
        h = max_h
        w = h / ratio
    left = x + (max_w - w) / 2
    top = y + (max_h - h) / 2
    slide.shapes.add_picture(str(path), Inches(left), Inches(top), Inches(w), Inches(h))
    return left, top, w, h


def chip(slide, x, y, w, h, label, fill=WHITE, line=LIGHT, color=BODY, size=11, bold=False):
    rect(slide, x, y, w, h, fill=fill, line=line, radius=True)
    text(slide, x, y, w, h, label, size=size, bold=bold, color=color,
         align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def card(slide, x, y, w, h, title, body, accent=GREEN, title_size=15, body_size=11):
    rect(slide, x, y, w, h, fill=WHITE, line=LIGHT, radius=True)
    rect(slide, x, y, 0.045, h, fill=accent)
    text(slide, x + 0.2, y + 0.15, w - 0.35, 0.35, title, size=title_size, bold=True, color=DARK)
    text(slide, x + 0.2, y + 0.62, w - 0.35, h - 0.75, body, size=body_size, color=GRAY, spacing=1.25)


def table(slide, x, y, w, col_widths, rows, row_h=0.62, header_h=0.45, size=10.5):
    total = sum(col_widths)
    x0 = x
    y0 = y
    rect(slide, x0, y0, w, header_h, fill=GREEN)
    cx = x0
    for i, cell in enumerate(rows[0]):
        text(slide, cx + 0.12, y0, col_widths[i] / total * w - 0.2, header_h, cell,
             size=size, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
        cx += col_widths[i] / total * w
    for r, row in enumerate(rows[1:]):
        ry = y0 + header_h + r * row_h
        if r % 2 == 0:
            rect(slide, x0, ry, w, row_h, fill=WHITE)
        cx = x0
        for i, cell in enumerate(row):
            text(slide, cx + 0.12, ry, col_widths[i] / total * w - 0.2, row_h, cell,
                 size=size, color=BODY, anchor=MSO_ANCHOR.MIDDLE, spacing=1.05)
            cx += col_widths[i] / total * w
    rect(slide, x0, y0, w, header_h + row_h * (len(rows) - 1), line=LIGHT)


def build():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    # 1 封面
    s = new_slide(prs, DARK)
    rect(s, 0, 0, 0.18, H, fill=GREEN)
    text(s, 0.95, 1.35, 10, 0.4, "《计算与智能导论》团队作品", size=14, color=RGBColor(0xB9, 0xCF, 0xC5))
    text(s, 0.95, 1.95, 11, 1.1, "AI 个人学习导师", size=46, bold=True, color=WHITE)
    text(s, 0.95, 3.08, 11, 0.6, "画像 · 记忆 · 反馈闭环", size=22, color=RGBColor(0xD8, 0xE7, 0xE0))
    rect(s, 0.95, 3.95, 2.2, 0.045, fill=ACCENT)
    text(s, 0.95, 4.3, 11, 0.4, "从「一次性回答」到「跨会话跟到底」", size=15, color=RGBColor(0xC9, 0xDB, 0xD3))
    text(s, 0.95, 5.9, 11, 0.4, "团队名称：学习搭子　成员：胡晨鑫（甲）162610131　艾义欣（乙）162610129", size=12, color=RGBColor(0xB9, 0xCF, 0xC5))
    text(s, 0.95, 6.35, 11, 0.4, "2026 年 12 月", size=12, color=RGBColor(0xB9, 0xCF, 0xC5))
    text(s, 11.2, 6.75, 1.5, 0.4, "01", size=10, color=RGBColor(0x8F, 0xAB, 0x9F), align=PP_ALIGN.RIGHT)

    # 2 目录
    s = new_slide(prs)
    header(s, 2, "Agenda", "目录：这份作品讲了什么", "从为什么做，到怎么用，一共 6 个部分。")
    agenda = [
        ("01", "为什么做", "画像、记忆、反馈三层都缺"),
        ("02", "怎么做", "四层架构 + 三个关键设计"),
        ("03", "看得见", "界面、雷达图、学习路径时间线"),
        ("04", "自定义导师", "skill × 性格 × 关键词记忆"),
        ("05", "效果", "实测数据与局限"),
        ("06", "伦理与使用", "法规、风险、三步跑起来"),
    ]
    for i, (num, title, desc) in enumerate(agenda):
        x = 0.75 + (i % 3) * 4.0
        y = 2.15 + (i // 3) * 2.3
        rect(s, x, y, 3.7, 1.95, fill=WHITE, line=LIGHT, radius=True)
        text(s, x + 0.25, y + 0.18, 3.2, 0.3, num, size=12, bold=True, color=ACCENT)
        text(s, x + 0.25, y + 0.5, 3.2, 0.4, title, size=18, bold=True, color=DARK)
        text(s, x + 0.25, y + 1.02, 3.2, 0.65, desc, size=10.5, color=GRAY)

    # 3 痛点
    s = new_slide(prs)
    header(s, 3, "Why", "通用模型不缺能力，缺的是「画像 · 记忆 · 反馈」",
           "同样一句「我该怎么学」，对所有人都给一样的答案，第二天也不再记得你。")
    rows = [
        ["", "通用聊天模型", "现成学习提示词", "本作品补的"],
        ["画像", "临时推断，前后不一致", "通常只有一段系统提示词", "15 题 → 字段定死的 JSON"],
        ["记忆", "会话结束即丢失", "多数无持久化", "两级记忆，可检索、可删除"],
        ["反馈", "不跟踪执行", "少数有打卡模板", "补充/提问 → 画像+记忆 → 重排"],
        ["解释", "说不清为什么这样建议", "基本不解释", "召回带标签与分数，重排写原因"],
    ]
    table(s, 0.75, 1.95, 11.85, [1.1, 3.3, 3.3, 4.1], rows, row_h=0.86, header_h=0.52, size=11)
    text(s, 0.75, 6.35, 11.8, 0.4, "结论：模型能力不是瓶颈。我们给模型补上三层基础设施，而不是再做一个聊天框。",
         size=13, bold=True, color=GREEN)

    # 3 两个闭环
    s = new_slide(prs)
    header(s, 4, "Idea", "把一次问答，做成两个闭环", "内循环让建议延续，外循环让画像与计划随信息更新。")
    text(s, 0.75, 1.95, 3, 0.3, "内循环 · 一次提问", size=12, bold=True, color=GREEN)
    steps = ["提问", "检索", "切片", "简报", "派活", "并行", "仲裁", "回写"]
    x = 0.75
    for i, item in enumerate(steps):
        chip(s, x, 2.32, 1.24, 0.52, f"{i + 1} {item}", size=10.5)
        if i < len(steps) - 1:
            text(s, x + 1.24, 2.32, 0.28, 0.52, "›", size=16, color=GREEN, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
        x += 1.52
    text(s, 0.75, 3.05, 11.8, 0.4, "同一个问题在不同时间问，系统记得上次的结论与卡点；每条建议都能追到依据。",
         size=11.5, color=GRAY)

    text(s, 0.75, 3.75, 3, 0.3, "外循环 · 录入—更新—重排", size=12, bold=True, color=ACCENT)
    outer = ["补充信息 / 提问", "画像 + 记忆更新", "计划重排", "新版本 + 原因"]
    x = 0.75
    for i, item in enumerate(outer):
        chip(s, x, 4.12, 2.7, 0.56, item, size=11)
        if i < len(outer) - 1:
            text(s, x + 2.7, 4.12, 0.3, 0.56, "›", size=16, color=ACCENT, anchor=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER)
        x += 3.0
    text(s, 0.75, 4.85, 11.8, 0.4, "不依赖打卡：每 3 条新提问自动重排；补充页勾选后立即重排。旧版本留在 plan_history.jsonl。",
         size=11.5, color=GRAY)

    rect(s, 0.75, 5.55, 11.85, 0.85, fill=LIGHT, radius=True)
    text(s, 0.95, 5.55, 11.5, 0.85, "两端共享：结构化画像（目标 / 约束 / 水平）+ 两级记忆库（core / minor）+ 近期热度",
         size=13, bold=True, color=DARK, anchor=MSO_ANCHOR.MIDDLE)

    # 4 架构
    s = new_slide(prs)
    header(s, 5, "Architecture", "四层架构：界面、服务、能力、数据", "只用 Python 标准库与原生 JS；外部只依赖一个模型 API。")
    bands = [
        ("① 界面层", "web/", ["问卷", "画像", "计划", "对话", "打卡", "记忆"]),
        ("② 服务层", "server.py", ["/api/state", "/api/profile", "/api/plan", "/api/ask_stream", "/api/checkin", "/api/privacy"]),
        ("③ 能力层", "app/", ["brief 简报", "router 路由", "plan 重排", "classify 分类", "mastery 掌握度", "llm 调用"]),
        ("④ 数据层", "data/ memory/", ["experiences.txt", "profile.json", "plan.json", "plan_history", "taxonomy.json", "mem.c"]),
    ]
    for r, (label, sub, chips) in enumerate(bands):
        y = 1.95 + r * 1.1
        rect(s, 0.75, y, 2.1, 0.85, fill=GREEN if r < 3 else RGBColor(0x24, 0x3B, 0x33), radius=True)
        text(s, 0.92, y + 0.12, 1.85, 0.32, label, size=12.5, bold=True, color=WHITE)
        text(s, 0.92, y + 0.48, 1.85, 0.25, sub, size=9, color=RGBColor(0xC9, 0xDB, 0xD3))
        for c, item in enumerate(chips):
            chip(s, 3.05 + c * 1.6, y + 0.12, 1.48, 0.6, item, size=9.5)
        if r < 3:
            text(s, 1.68, y + 0.82, 0.3, 0.28, "↓", size=12, color=GREEN, align=PP_ALIGN.CENTER)
    text(s, 0.75, 6.42, 11.8, 0.45, "C 记忆模块（双向链表 + 倒排索引）失败时自动回退 Python；无 Key 时整体退化为 mock，断网可演示。",
         size=10.5, color=GRAY)

    # 5 简报与派活
    s = new_slide(prs)
    header(s, 6, "Design 01", "主导师只发简报，下级只拿任务卡", "把「完整画像 + 原文」换成「三行简报 + 一张任务卡」，省 token 也让角色各司其职。")
    card(s, 0.75, 1.95, 3.55, 1.65, "① 压缩", "画像压成三行；经历截断到 120 字；\n下级拿不到完整画像与未切片原文。")
    card(s, 0.75, 3.78, 3.55, 1.65, "② 派活", "模型输出【简报】【派给】【任务卡】；\n解析失败自动回退规则版，主链路不断。")
    card(s, 0.75, 5.61, 3.55, 1.2, "③ 仲裁", "学科事实 > 规划建议 > 心理安抚；\n冲突时以上位为准，不原样堆叠。")
    rect(s, 4.65, 1.95, 7.95, 4.86, fill=WHITE, line=LIGHT, radius=True)
    text(s, 4.9, 2.15, 7.4, 0.35, "实测：同一问题、同一模型、单次测量", size=12, bold=True, color=GREEN)
    metrics = [("90 s", "改造前耗时"), ("33 s", "改造后耗时"), ("15369", "改造前 tokens"), ("9871", "改造后 tokens")]
    for i, (num, label) in enumerate(metrics):
        cx = 4.95 + (i % 2) * 3.75
        cy = 2.65 + (i // 2) * 1.35
        text(s, cx, cy, 3.4, 0.55, num, size=30, bold=True, color=DARK)
        text(s, cx, cy + 0.6, 3.4, 0.3, label, size=10.5, color=GRAY)
    text(s, 4.95, 5.45, 7.3, 0.35, "≈ −36% token · −63% 时间", size=13, bold=True, color=ACCENT)
    text(s, 4.95, 5.9, 7.3, 0.75, "三个角色用线程池并行：墙钟约 60 s → 约 30 s。\n推理模型用 reasoning_effort=low，截断后加倍预算重试一次。",
         size=10.5, color=GRAY, spacing=1.3)

    # 6 记忆
    s = new_slide(prs)
    header(s, 7, "Design 02", "记忆不是「多存点」，而是分层、可解释、可删除", "字段契约冻结；写入时分级；检索时按热度与层级加权。")
    rect(s, 0.75, 1.95, 5.4, 1.05, fill=RGBColor(0x24, 0x3B, 0x33), radius=True)
    text(s, 0.95, 2.1, 5.0, 0.3, "id|date|source|type|tags|sensitivity|tier|text", size=10.5, color=RGBColor(0xE8, 0xF2, 0xED), name="Consolas")
    text(s, 0.95, 2.45, 5.0, 0.4, "每一行一条；正文放最后且不得含 |；改字段 = 改契约", size=9, color=RGBColor(0xC9, 0xDB, 0xD3))
    text(s, 0.75, 3.2, 5.4, 0.3, "写入：core / minor / skip", size=12, bold=True, color=GREEN)
    text(s, 0.75, 3.55, 5.4, 1.1, "寒暄、过短、重复、例行打卡降权；\n命中考研 / 焦虑 / 时间少等关键标签加分。", size=11, color=BODY, spacing=1.3)
    text(s, 0.75, 4.75, 5.4, 0.3, "检索：top 6，带依据", size=12, bold=True, color=GREEN)
    text(s, 0.75, 5.1, 5.4, 1.0, "核心层 +0.5×近期热度 + 大类权重 + 新近度；\n每条返回 matched（命中标签）与 score。", size=11, color=BODY, spacing=1.3)
    text(s, 0.75, 6.2, 5.4, 0.4, "sensitive 默认剔除；当次勾选同意才下发。", size=11, bold=True, color=ACCENT)

    rect(s, 6.5, 1.95, 6.1, 2.55, fill=WHITE, line=LIGHT, radius=True)
    text(s, 6.75, 2.1, 5.6, 0.35, "两级记忆解决了什么", size=13, bold=True, color=DARK)
    text(s, 6.75, 2.55, 5.55, 1.8, "「今天学了 40 分钟」不该把\n「家里期望很高、最近睡不好」挤出上下文。\n\ncore 够 3 条时，minor 不占上下文。",
         size=11.5, color=GRAY, spacing=1.35)
    rect(s, 6.5, 4.7, 6.1, 2.15, fill=WHITE, line=LIGHT, radius=True)
    text(s, 6.75, 4.85, 5.6, 0.35, "C 记忆模块（课程要求的小创新）", size=13, bold=True, color=DARK)
    text(s, 6.75, 5.3, 5.55, 1.4, "双向链表维护条目，倒排索引维护「标签 → 条目」；\nlist / find / cat 三个子命令输出 JSON。\n编译失败或缺 exe 时，自动回退 Python 实现。",
         size=11, color=GRAY, spacing=1.3)

    # 7 重排
    s = new_slide(prs)
    header(s, 8, "Design 03", "重排不是换个说法：指出上一版漏了什么", "真实记录：2026-12-13，同一晚第 2 版 → 第 3 版。")
    rect(s, 0.75, 1.95, 5.55, 3.55, fill=WHITE, line=LIGHT, radius=True)
    text(s, 1.0, 2.1, 5.0, 0.3, "第 2 版", size=12, bold=True, color=GRAY)
    text(s, 1.0, 2.5, 5.05, 2.8, "只看到当天两条打卡：\n45 分钟（半懂）+ 50 分钟（半懂）\n\n把卡点归因为「约分不熟」，\n并据此调整第 2 周题量。",
         size=12, color=BODY, spacing=1.4)
    rect(s, 6.6, 1.95, 6.0, 3.55, fill=RGBColor(0xFD, 0xF6, 0xEE), line=RGBColor(0xE3, 0xC9, 0xAE), radius=True)
    text(s, 6.85, 2.1, 5.5, 0.3, "第 3 版（补上漏掉的一条）", size=12, bold=True, color=ACCENT)
    text(s, 6.85, 2.5, 5.5, 2.8, "补上 40 分钟（不会）：\n等价无穷小加减法不敢用\n\n→ 周末 3 小时 20 题降为\n   25 分钟 5–6 题，每题 8 分钟上限\n→ 删除已提前完成的择校任务",
         size=12, color=BODY, spacing=1.35)
    rect(s, 0.75, 5.75, 11.85, 1.05, fill=LIGHT, radius=True)
    text(s, 0.95, 5.75, 11.45, 1.05, "每版都记录版本号、更新时间、原因；旧版本留在 data/plan_history.jsonl。\n「为什么改」不是事后解释，而是重排输入的一部分。",
         size=11.5, color=DARK, anchor=MSO_ANCHOR.MIDDLE, spacing=1.3)

    # 8 界面 1
    s = new_slide(prs, WHITE)
    header(s, 9, "Screens 01", "界面：问卷与对话", "15 题、3 条跳题规则；简报先上屏，三个角色逐个出现。")
    image_fit(s, ASSETS / "quiz.png", 0.55, 1.9, 5.85, 4.5)
    image_fit(s, ASSETS / "chat.png", 6.65, 1.9, 6.1, 4.5)
    text(s, 0.75, 6.55, 11.8, 0.35, "截图在 LLM_MOCK=1 下采集，用于固定演示流程；图内角色回答为 mock 文案，不代表真实模型效果。",
         size=9, color=GRAY)

    # 9 界面 2
    s = new_slide(prs, WHITE)
    header(s, 10, "Screens 02", "界面：计划、补充、记忆", "补充一段话就更新画像与记忆；计划有版本与原因；记忆可改标签、删除、导出。")
    image_fit(s, ASSETS / "plan.png", 0.35, 1.9, 4.2, 4.5)
    image_fit(s, ASSETS / "note.png", 4.6, 1.9, 4.2, 4.5)
    image_fit(s, ASSETS / "memory.png", 8.85, 1.9, 4.2, 4.5)
    text(s, 0.75, 6.55, 11.8, 0.35, "补充满 4 字才入库；敏感信息可标记，默认不外发；隐私中心可改标签、删除条目、导出 JSON。",
         size=9, color=GRAY)

    # 10 可视化
    s = new_slide(prs, WHITE)
    header(s, 11, "Visuals", "可视化：掌握度雷达 + 学习路径时间线",
           "雷达图四科 0–100 随打卡自动重绘；时间线按计划起点分 4 阶段，状态与打卡一致。")
    image_fit(s, ASSETS / "radar.png", 0.55, 1.9, 5.85, 4.5)
    image_fit(s, ASSETS / "timeline.png", 6.65, 1.9, 6.1, 4.5)
    text(s, 0.75, 6.55, 11.8, 0.35,
         "截图在 LLM_MOCK=1 下采集；雷达图分数为近 14 天打卡时长与自评的启发式估算，不是成绩。",
         size=9, color=GRAY)

    # 11 自定义导师
    s = new_slide(prs)
    header(s, 12, "Tutor Lab", "自定义导师：skill × 性格 × 关键词记忆",
           "主导师按领域派活；下级导师只记关键词与方法，不存原文。")
    image_fit(s, ASSETS / "tutors.png", 0.45, 1.9, 5.2, 4.6)
    items = [
        ("一个导师 = 一份 skill + 一种性格 + 一份关键词记忆",
         "内置 4 个 skill 可选；可粘贴自己的；也可贴网址从网上抓取 skill（公网 http/https，≤8000 字）"),
        ("7 种性格可选、可随时换",
         "默认（不设性格）/ 温柔 / 傲娇 / 毒舌 / 严谨 / 幽默 / 元气；只改语气，不越过隐私与「不做诊断」边界"),
        ("下级导师只记两样",
         "问题关键词 + 用过的学习方法（带次数），不存问题原文；内置三人与自定义导师各有自己的记忆"),
        ("主导师给下级的东西也做了权衡",
         "只给：压缩简报 + 任务卡 + 已切片经历 + 它自己的关键词；看不到完整画像与未切片原文"),
        ("语音输入插件（可选）",
         "各输入框加 🎤，用浏览器自带 SpeechRecognition；不点不调用，不支持时只提示"),
    ]
    y = 1.95
    for title, desc in items:
        text(s, 5.35, y, 7.3, 0.3, title, size=13, bold=True, color=DARK)
        text(s, 5.35, y + 0.33, 7.3, 0.55, desc, size=10, color=GRAY, spacing=1.25)
        y += 0.92

    # 12 效果
    s = new_slide(prs)
    header(s, 13, "Results", "效果：能跑通，也有可量化的改进", "以下为 2026-12-13 开发机单次测量，不是严格基准。")
    data = [("−63%", "多角色问答耗时", "90 s → 33 s"), ("−36%", "一次问答 tokens", "15369 → 9871"), ("−50%", "三线程并行墙钟", "约 60 s → 30 s")]
    for i, (num, label, detail) in enumerate(data):
        rect(s, 0.75 + i * 4.0, 1.95, 3.7, 1.85, fill=WHITE, line=LIGHT, radius=True)
        text(s, 1.0 + i * 4.0, 2.1, 3.2, 0.65, num, size=32, bold=True, color=GREEN)
        text(s, 1.0 + i * 4.0, 2.85, 3.2, 0.3, label, size=10.5, color=GRAY)
        text(s, 1.0 + i * 4.0, 3.2, 3.2, 0.3, detail, size=10, color=GRAY)
    text(s, 0.75, 4.1, 6, 0.3, "流式输出时间线（同一次提问）", size=12, bold=True, color=DARK)
    timeline = [("0 s", "stage：正在生成简报"), ("3 s", "brief：简报先上屏"), ("13 s", "第一个 role 返回"), ("43 s", "done：全部完成")]
    for i, (t, what) in enumerate(timeline):
        chip(s, 0.75 + i * 2.95, 4.5, 1.05, 0.5, t, fill=LIGHT, line=LIGHT, color=DARK, size=11, bold=True)
        text(s, 1.88 + i * 2.95, 4.5, 1.75, 0.5, what, size=9.5, color=GRAY, anchor=MSO_ANCHOR.MIDDLE)
        if i < 3:
            text(s, 1.78 + i * 2.95, 4.5, 0.3, 0.5, "›", size=14, color=GREEN, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    rect(s, 0.75, 5.35, 11.85, 1.35, fill=WHITE, line=LIGHT, radius=True)
    text(s, 0.95, 5.48, 11.45, 1.1, "局限：检索仍是标签匹配（TF-IDF 与 Recall@3 未做）；无正式用户研究，不能声称成绩提升；\n掌握度是启发式；单机单文件（已有写锁，无多副本）。",
         size=10.5, color=GRAY, spacing=1.35)

    # 13 伦理
    s = new_slide(prs)
    header(s, 14, "Ethics", "把「默认不外发」写进设计，而不是写在文档里", "对照现行法规核对，不宣称「已合规」。")
    rows = [
        ["法规要求", "本作品做法", "仍不足"],
        ["个保法：同意、最小必要", "15 题；敏感条目当次单独同意；可删可导出", "同意文案未经法务审阅"],
        ["个保法：自动化决策透明", "召回显示命中标签与分数；重排写原因", "无一键关闭自动重排"],
        ["未成年人（<14 岁）", "不面向未成年人推广", "无年龄核验，明确缺口"],
        ["生成式 AI 办法：标识", "界面标注「模型生成 / 规则回退」", "导出内容未带显式水印"],
    ]
    table(s, 0.75, 1.95, 11.85, [3.0, 5.3, 3.9], rows, row_h=0.82, header_h=0.5, size=10.5)
    text(s, 0.75, 6.15, 11.8, 0.75,
         "可持续：简报压缩 + 并行 + 低推理强度降低单次 token；真实模型需付费 Key，仍有数字鸿沟。\n"
         "风险防范：敏感默认不外发、可删可导出；心理问题转介，不做诊断；模型输出只作建议。",
         size=10.5, color=GRAY, spacing=1.3)

    # 15 参考来源
    s = new_slide(prs)
    header(s, 15, "Sources", "参考来源与引用", "只列真正用到的来源。")
    rows = [
        ["类别", "来源"],
        ["法规", "《个人信息保护法》《未成年人保护法》《生成式人工智能服务管理暂行办法》《互联网信息服务深度合成管理规定》《人工智能生成合成内容标识办法》—— 中国政府网 / 全国人大网 / 国家网信办官方发布"],
        ["第三方提示词", "study-coach（MIT，Daniel-Sun-9527）· bloom-tutor（MIT，Li-Evan/Bloom）—— 许可与改造见 .thirdparty/ 与 THIRD_PARTY.md"],
        ["模型接口", "DeepSeek API 文档：上下文硬盘缓存（prompt_cache_hit_tokens）—— api-docs.deepseek.com"],
        ["数据", "演示数据为构造的脱敏数据；实测数据为 2026-12-13 开发机单次测量"],
    ]
    table(s, 0.75, 2.0, 11.85, [1.8, 10.0], rows, row_h=0.95, header_h=0.5, size=10.5)
    text(s, 0.75, 6.5, 11.8, 0.35, "本作品代码、文档、图表原创；AI 参与见作品介绍 §3.3。", size=10, color=GRAY)

    # 16 使用说明 / 结尾
    s = new_slide(prs, DARK)
    text(s, 0.95, 0.95, 11, 0.35, "HOW TO USE", size=11, bold=True, color=RGBColor(0x8F, 0xAB, 0x9F))
    text(s, 0.95, 1.38, 11, 0.65, "三步跑起来", size=32, bold=True, color=WHITE)
    rect(s, 0.95, 2.1, 2.0, 0.045, fill=ACCENT)
    steps = [
        ("做问卷", "15 题，生成画像与阶段计划"),
        ("提问 / 补充 / 导师", "对话、07 补充或 08 导师，更新记忆与画像"),
        ("看计划变化", "版本号 + 原因；打卡可选"),
    ]
    for i, (title, desc) in enumerate(steps):
        x = 0.95 + i * 3.9
        rect(s, x, 2.3, 3.6, 1.15, fill=RGBColor(0x24, 0x3B, 0x33), radius=True)
        text(s, x + 0.2, 2.42, 3.2, 0.25, f"0{i + 1}", size=10, bold=True, color=RGBColor(0xB0, 0x74, 0x3F))
        text(s, x + 0.2, 2.66, 3.2, 0.3, title, size=14, bold=True, color=WHITE)
        text(s, x + 0.2, 2.98, 3.25, 0.4, desc, size=10, color=RGBColor(0xB9, 0xCF, 0xC5))
    rect(s, 0.95, 3.7, 11.4, 1.15, fill=RGBColor(0x24, 0x3B, 0x33), radius=True)
    text(s, 1.2, 3.84, 10.9, 0.35, "python server.py", size=13.5, color=WHITE, name="Consolas")
    text(s, 1.2, 4.24, 10.9, 0.4, '$env:LLM_MOCK=\"1\"; python server.py    # 不花钱、断网可演示', size=11.5, color=RGBColor(0xC9, 0xDB, 0xD3), name="Consolas")
    text(s, 0.95, 5.05, 11.2, 0.4, "https://gitee.com/nuaa-huchenxin/ai-tutor", size=16, color=RGBColor(0xD8, 0xE7, 0xE0))
    text(s, 0.95, 5.6, 11.2, 0.75, "AI 参与已如实说明：模型 deepseek-flash，用途见作品介绍 3.3；\n文档与 PPT 初稿由 AI 生成，两人审改并负责事实核对。",
         size=11, color=RGBColor(0xB9, 0xCF, 0xC5), spacing=1.3)
    text(s, 0.95, 6.32, 11.2, 0.3, "分工：胡晨鑫（甲）模型与数据链路　·　艾义欣（乙）交互与工程链路 / 可视化 / PPT",
         size=10, color=RGBColor(0xB9, 0xCF, 0xC5))
    text(s, 0.95, 6.75, 11.2, 0.4, "AI个人学习导师-学习搭子-162610131胡晨鑫 162610129艾义欣　·　2026-12", size=10, color=RGBColor(0x8F, 0xAB, 0x9F))
    text(s, 11.3, 7.02, 1.2, 0.3, "16", size=9, color=RGBColor(0x8F, 0xAB, 0x9F), align=PP_ALIGN.RIGHT)

    notes = [
        "封面：作品名 AI 个人学习导师、团队名学习搭子、成员胡晨鑫（甲）/艾义欣（乙）与学号；一句话定位：给模型补上画像、记忆、反馈闭环。",
        "目录：先给全片路线图——为什么做、怎么做、看得见、自定义导师、效果、伦理与使用六部分。",
        "痛点：通用模型没有画像、没有长期记忆、不跟踪执行、说不清为什么；我们用一张表说明补了什么。",
        "两个闭环：内循环是一问一答（检索→切片→简报→派活→并行→仲裁→回写）；外循环是录入→更新→重排，不需要打卡。",
        "架构：界面层 / 服务层 / 能力层 / 数据层；只用 Python 标准库与原生 JS；外部只依赖模型 API，无 Key 退化为 mock。",
        "设计 01 简报与派活：下级只拿简报和任务卡；实测 90s→33s、15369→9871 tokens；三线程并行 60s→30s；低推理强度 + 截断重试。",
        "设计 02 记忆：字段契约冻结（id|date|source|type|tags|sensitivity|tier|text）；两级 core/minor/skip；近期热度加权；C 模块失败回退 Python。",
        "设计 03 重排：真实记录 v2→v3 补上漏掉的 40 分钟打卡，把周末 3 小时 20 题降为 25 分钟 5–6 题；每版留版本号、原因、历史。",
        "界面 01：15 题、3 条跳题规则；对话页简报先上屏，角色逐个出现；截图来自 LLM_MOCK=1。",
        "界面 02：计划页有版本、更新时间、重排原因；补充页一段话更新画像与记忆；记忆页可改标签、删除、导出。",
        "可视化：打卡页纯 SVG 四科掌握度雷达图 0–100，随打卡重绘；计划页四阶段时间线，起点是 plan.started（重排不变），显示每阶段打卡次数与分钟数。",
        "自定义导师：一个导师 = skill + 性格 + 关键词记忆；4 个内置 skill、可粘贴或从网址导入；7 种性格可选（默认不设）；下级导师只记问题关键词与用过的方法，不存原文；主导师只给它简报+任务卡+切片+自己的关键词；语音输入插件可选。",
        "效果：单次测量 2026-12-13，90s→33s、15369→9871 tokens、并行 60s→30s；SSE 0/3/13/43 秒；同时说明局限：无正式用户研究、单机单文件、标签检索。",
        "伦理：默认不外发、敏感条目当次单独同意、可删可导出；未成年人无年龄核验是明确缺口；可持续：简报压缩/并行/低推理强度，数字鸿沟与能耗仍存在；风险：幻觉、误抽、自建 skill 未审核。",
        "参考来源：法规名称来自官方公开文本；study-coach 与 bloom-tutor 是 MIT 许可并已登记；DeepSeek 缓存文档；演示数据为构造脱敏数据。",
        "使用说明：三步跑起来——做问卷 → 提问/补充/导师 → 看计划变化；两条命令；仓库链接；AI 参与与分工如实说明。",
    ]
    for slide, note in zip(prs.slides, notes):
        slide.notes_slide.notes_text_frame.text = note

    prs.core_properties.title = "AI 个人学习导师 · 展示 PPT"
    prs.core_properties.author = "AI 个人学习导师团队"
    prs.core_properties.subject = "《计算与智能导论》团队作品"
    prs.save(OUT)
    shutil.copyfile(OUT, FINAL)
    print("saved", OUT, len(prs.slides._sldIdLst))


if __name__ == "__main__":
    build()
