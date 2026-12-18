"""上传附件：图片校验、文档取文（本地解析 / DeepSeek OCR / Files API）。

能力边界（按用户配置的 API 而定）：
- 图片：走 OpenAI 兼容的 image_url 内容块；DeepSeek `deepseek-flash` 支持识图，其它模型看自身是否支持视觉。
- 文档：DeepSeek 官方 API 可用 Files API（text_recognition / rich_layout_recognition）让模型读文档，
  也可用 OCR API 把 PDF/图片转成文字；其它 OpenAI 兼容接口退化为本地文字提取（txt/md/docx/pptx/xlsx）。

只用 Python 标准库；文件只在内存里处理，不落盘。
"""

from __future__ import annotations

import base64
import io
import json
import os
import re
import urllib.error
import urllib.request
import uuid
import xml.etree.ElementTree as ET
import zipfile

from . import llm

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_TEXT_CHARS = 12000
MAX_IMAGES = 4
MAX_FILES = 3

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".py", ".js", ".ts", ".html", ".htm",
    ".css", ".xml", ".yaml", ".yml", ".log", ".ini", ".toml", ".c", ".h", ".java", ".go", ".rs", ".sql",
}

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
S_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _ext(name: str) -> str:
    return os.path.splitext(name or "")[1].lower()


def sniff_image(data: bytes) -> str | None:
    """按文件头判断图片类型（不信任文件名）。"""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def decode_b64(s: str) -> bytes:
    if not isinstance(s, str) or not s.strip():
        raise ValueError("附件内容为空")
    s = s.strip()
    if s.startswith("data:") and "," in s:
        s = s.split(",", 1)[1]
    try:
        return base64.b64decode(s, validate=False)
    except Exception as exc:  # noqa: BLE001
        raise ValueError("附件不是合法的 base64") from exc


def image_part(name: str, b64: str) -> dict:
    """校验图片并转成 OpenAI 兼容的 image_url 内容块。"""
    data = decode_b64(b64)
    if len(data) > MAX_IMAGE_BYTES:
        raise ValueError(f"图片「{name}」超过 8MB 上限")
    mime = sniff_image(data)
    if not mime:
        raise ValueError(f"「{name}」不是支持的图片格式（PNG / JPEG / GIF / WebP）")
    url = f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"
    return {"type": "image_url", "image_url": {"url": url}}


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", "replace")


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml")
    root = ET.fromstring(xml)
    out = []
    for para in root.iter(W_NS + "p"):
        buf = [t.text or "" for t in para.iter(W_NS + "t")]
        if "".join(buf).strip():
            out.append("".join(buf))
    return "\n".join(out)


def _pptx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names = [n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)]
        names.sort(key=lambda n: int(re.search(r"(\d+)", n).group(1)))
        out = []
        for idx, n in enumerate(names, 1):
            root = ET.fromstring(z.read(n))
            parts = [t.text for t in root.iter(A_NS + "t") if t.text]
            if parts:
                out.append(f"—— 第 {idx} 张幻灯片 ——\n" + " ".join(parts))
    return "\n".join(out)


def _xlsx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.iter(S_NS + "si"):
                shared.append("".join(t.text or "" for t in si.iter(S_NS + "t")))
        sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        out = []
        for n in sheets:
            root = ET.fromstring(z.read(n))
            rows = []
            for row in root.iter(S_NS + "row"):
                cells = []
                for c in row.iter(S_NS + "c"):
                    t = c.get("t")
                    v = c.find(S_NS + "v")
                    if t == "inlineStr":
                        val = "".join(x.text or "" for x in c.iter(S_NS + "t"))
                    elif v is not None and v.text is not None:
                        if t == "s":
                            try:
                                val = shared[int(v.text)]
                            except (ValueError, IndexError):
                                val = v.text
                        else:
                            val = v.text
                    else:
                        val = ""
                    cells.append(val)
                if any(x.strip() for x in cells):
                    rows.append(" | ".join(cells))
            if rows:
                out.append("\n".join(rows))
    return "\n".join(out)


def _pdf_text_optional(data: bytes) -> str | None:
    """本地 PDF 取文（可选依赖 pypdf，纯 Python）。没装或解析失败返回 None。"""
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for idx, page in enumerate(reader.pages, 1):
            try:
                text = page.extract_text() or ""
            except Exception:  # noqa: BLE001 - 个别页解析失败不影响其它页
                text = ""
            if text.strip():
                pages.append(f"—— 第 {idx} 页 ——\n{text.strip()}")
        return "\n\n".join(pages) if pages else ""
    except Exception:  # noqa: BLE001 - 损坏/加密 PDF 交给上层处理
        return None


def local_extract(name: str, data: bytes) -> str | None:
    """本地可解析的文档（不需要 API）：txt/md/csv/json/代码、docx、pptx、xlsx；装了 pypdf 时也支持 PDF。"""
    ext = _ext(name)
    try:
        if ext in TEXT_EXTS:
            return _decode_text(data)
        if ext == ".docx":
            return _docx_text(data)
        if ext == ".pptx":
            return _pptx_text(data)
        if ext == ".xlsx":
            return _xlsx_text(data)
        if ext == ".pdf":
            return _pdf_text_optional(data)
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise ValueError(f"「{name}」解析失败：文件损坏或不是标准的 {ext} 文件")
    return None


def _clean(text: str) -> str:
    text = text or ""
    # OCR 可能带 <｜ref｜>、<｜box｜> 等标记与坐标
    text = re.sub(r"<[｜|][^｜|]{0,30}[｜|]>", "", text)
    text = re.sub(r"\[\[\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\]\]", "", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _clip(text: str, limit: int = MAX_TEXT_CHARS) -> tuple[str, bool]:
    if len(text) <= limit:
        return text, False
    return text[:limit] + "\n…（内容过长，已截断）", True


def is_deepseek() -> bool:
    return "api.deepseek.com" in llm.base_url()


def capabilities(api_key: str | None = None) -> dict:
    """给界面显示的能力提示；实际能否用还要看模型/接口是否支持。"""
    live = llm.live_ready(api_key)
    deep = is_deepseek()
    return {"images": True, "files": bool(live and deep), "ocr": bool(live and deep), "deepseek": deep}


# ---------- multipart / DeepSeek OCR & Files API ----------

def _multipart(fields: list[tuple[str, str]], files: list[tuple[str, str, bytes]]):
    boundary = "----aitutor" + uuid.uuid4().hex
    chunks: list[bytes] = []
    for k, v in fields:
        chunks.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8")
        )
    for k, filename, data in files:
        fn = (filename or "file").replace('"', "_").replace("\r", "_").replace("\n", "_")
        chunks.append(
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{fn}"\r\n'
                "Content-Type: application/octet-stream\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(data)
        chunks.append(b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def _post_multipart(url: str, fields, files, api_key: str, timeout: int = 180) -> dict:
    body, ctype = _multipart(fields, files)
    req = urllib.request.Request(
        url, data=body, method="POST",
        headers={"Content-Type": ctype, "Authorization": "Bearer " + api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        msg = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"文件接口返回 {exc.code}：{msg}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"连不上文件接口（{url}）：{exc.reason}") from exc
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("文件接口返回格式异常：" + raw[:200]) from exc


def ocr_text(name: str, data: bytes, api_key: str | None = None) -> dict:
    """DeepSeek OCR：把 PDF / 图片等识别成文字（按页计费）。"""
    key = api_key or llm._server_key()  # noqa: SLF001
    if not key:
        raise ValueError("没有可用的 API Key，无法调用 OCR")
    url = llm.base_url() + "/tools/ocr"
    obj = _post_multipart(url, [("purpose", "text_recognition")], [("file", name, data)], key)
    if isinstance(obj, dict) and obj.get("error"):
        err = obj["error"]
        raise RuntimeError("OCR 失败：" + str(err.get("message") if isinstance(err, dict) else err))
    pages = obj.get("pages") if isinstance(obj, dict) else None
    if not isinstance(pages, list):
        raise RuntimeError("OCR 返回格式异常：" + str(obj)[:200])
    text = "\n\n".join(_clean(p.get("text") or "") for p in pages if isinstance(p, dict))
    return {"text": text, "pages": len(pages)}


def files_upload(name: str, data: bytes, api_key: str | None = None, purpose: str = "text_recognition") -> str:
    """DeepSeek Files API：上传并解析文档，返回 file_id（供对话里 file 内容块引用）。"""
    key = api_key or llm._server_key()  # noqa: SLF001
    if not key:
        raise ValueError("没有可用的 API Key，无法上传文件")
    url = llm.base_url() + "/files"
    obj = _post_multipart(url, [("purpose", purpose)], [("file", name, data)], key)
    if isinstance(obj, dict) and obj.get("error"):
        err = obj["error"]
        raise RuntimeError("文件解析失败：" + str(err.get("message") if isinstance(err, dict) else err))
    fid = obj.get("id") if isinstance(obj, dict) else None
    if not fid:
        raise RuntimeError("文件接口没有返回 file_id：" + str(obj)[:200])
    return fid


# ---------- 给「补充信息」用：取文档文字 ----------

def extract_for_note(name: str, b64: str, api_key: str | None = None, mock: bool = False) -> dict:
    """从上传的文件里取文字：本地能解析的先用本地；PDF/图片走 DeepSeek OCR。"""
    name = (name or "文档").strip()[:120] or "文档"
    data = decode_b64(b64)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError(f"「{name}」超过 20MB 上限")
    ext = _ext(name)
    method = "local"
    if ext in IMAGE_EXTS or ext == ".pdf":
        if mock:
            text, method = f"（mock）这是《{name}》的示例识别文字。", "mock"
        elif ext == ".pdf" and (local := local_extract(name, data)) and len(local.strip()) >= 20:
            # 装了 pypdf 时优先本地取文：免费、且不依赖 DeepSeek
            text, method = local, "local"
        elif is_deepseek() and (api_key or llm._server_key()):  # noqa: SLF001
            text = ocr_text(name, data, api_key)["text"]
            method = "ocr"
        else:
            raise ValueError(
                "当前 API 不是 DeepSeek 官方接口（或没有 Key），无法识别 PDF/图片；"
                "请换用 DeepSeek 官方 API，或先把文件转成 Word/txt 再上传"
            )
    else:
        text = local_extract(name, data)
        if text is None:
            raise ValueError(
                f"暂不支持「{ext or '该类型'}」文件；支持 PDF / Word(docx) / PPT(pptx) / Excel(xlsx) / txt / md / csv / json / 图片"
            )
        if mock:
            method = "local"
    cleaned = _clean(text)
    if not cleaned:
        raise ValueError(f"没有从《{name}》里识别出文字（可能是扫描件或空文档）")
    clipped, truncated = _clip(cleaned)
    return {"name": name, "text": clipped, "chars": len(cleaned), "truncated": truncated, "method": method}


# ---------- 给「导师对话」用：图片 + 文档附件 ----------

def prepare(images: list | None, files: list | None, api_key: str | None = None,
            rich: bool = False, mock: bool = False) -> dict:
    """把附件的 {name, data} 列表转成模型 content 块 / 文本补充。

    - 图片 → image_url 内容块（data URL）
    - 文档（DeepSeek 官方 + 有 Key）→ Files API 上传，发 file 内容块（rich 控制图文混排）
    - 文档（其它 API / mock）→ 本地文字提取，拼进 user 文本；PDF/图片无本地解析 → 明确报错
    返回 {"parts": [...], "extra_text": "...", "images": [names], "files": [names]}
    """
    part_imgs = images or []
    part_files = files or []
    if len(part_imgs) > MAX_IMAGES:
        raise ValueError(f"最多附带 {MAX_IMAGES} 张图片")
    if len(part_files) > MAX_FILES:
        raise ValueError(f"最多附带 {MAX_FILES} 个文档")

    parts: list[dict] = []
    extras: list[str] = []
    names_img: list[str] = []
    names_doc: list[str] = []

    for item in part_imgs:
        name = str((item or {}).get("name") or "图片")[:120]
        parts.append(image_part(name, (item or {}).get("data") or ""))
        names_img.append(name)
        if mock:
            extras.append(f"【图片：{name}】（mock 模式：未真正识别，仅演示）")

    for item in part_files:
        name = str((item or {}).get("name") or "文档")[:120]
        data = decode_b64((item or {}).get("data") or "")
        if len(data) > MAX_FILE_BYTES:
            raise ValueError(f"「{name}」超过 20MB 上限")
        names_doc.append(name)
        if mock:
            extras.append(f"【文档：{name}】（mock 模式：未真正解析，仅演示）")
            continue
        if is_deepseek() and (api_key or llm._server_key()):  # noqa: SLF001
            ext = _ext(name)
            if ext in TEXT_EXTS or ext in {".xlsx", ".xls", ".epub", ".mobi"}:
                purpose = "user_data"  # 纯文本/表格/电子书：Files API 用 user_data，不计解析费
            else:
                purpose = "rich_layout_recognition" if rich else "text_recognition"
            try:
                fid = files_upload(name, data, api_key, purpose)
                parts.append({"type": "file", "file_id": fid})
                extras.append(
                    f"【文档：{name}】（已通过 DeepSeek Files API 上传；{purpose}）"
                )
                continue
            except (RuntimeError, ValueError):
                # 文件解析失败时，能本地读文字的就退化为本地文字
                local = local_extract(name, data)
                if local is None:
                    raise
                clipped, _ = _clip(local)
                extras.append(f"【文档：{name}】\n{clipped}")
                continue
        local = local_extract(name, data)
        if local is None:
            raise ValueError(
                "当前 API 不是 DeepSeek 官方接口：文档只能本地解析 txt / md / docx / pptx / xlsx；"
                "PDF 可安装可选依赖 pypdf 后在本地取文（pip install pypdf），或换用 DeepSeek 官方 API，或先转成 Word/txt"
            )
        clipped, _ = _clip(local)
        extras.append(f"【文档：{name}】\n{clipped}")

    summary = ""
    if names_img or names_doc:
        bits = []
        if names_img:
            bits.append("图片：" + "、".join(names_img))
        if names_doc:
            bits.append("文档：" + "、".join(names_doc))
        summary = "\n\n【随附材料】" + "；".join(bits)
    extra_text = ("\n\n" + "\n\n".join(extras) if extras else "") + summary
    return {"parts": parts, "extra_text": extra_text, "images": names_img, "files": names_doc}
