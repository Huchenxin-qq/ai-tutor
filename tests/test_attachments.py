from __future__ import annotations

import base64
import glob
import io
import os
import unittest
import zipfile
from unittest.mock import patch

from app import attachments, brief, llm

from .base import TempData

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"\x00" * 16


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def docx_bytes() -> bytes:
    buf = io.BytesIO()
    xml = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
        "<w:p><w:r><w:t>第一段：极限定义</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>第二段：等价无穷小</w:t></w:r></w:p>"
        "</w:body></w:document>"
    )
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", xml)
    return buf.getvalue()


def pptx_bytes() -> bytes:
    buf = io.BytesIO()
    xml = (
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:cSld><p:spTree>'
        "<p:sp><p:txBody>"
        '<a:p><a:r><a:t>第一页标题</a:t></a:r></a:p>'
        '<a:p><a:r><a:t>导数与积分</a:t></a:r></a:p>'
        "</p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
    )
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ppt/slides/slide1.xml", xml)
    return buf.getvalue()


def xlsx_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            "xl/sharedStrings.xml",
            '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            "<si><t>科目</t></si><si><t>数学</t></si></sst>",
        )
        z.writestr(
            "xl/worksheets/sheet1.xml",
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
            '<row r="1"><c t="s"><v>0</v></c><c t="s"><v>1</v></c></row>'
            "</sheetData></worksheet>",
        )
    return buf.getvalue()


class AttachmentsTest(TempData):
    def test_sniff_and_image_part(self):
        self.assertEqual(attachments.sniff_image(PNG), "image/png")
        self.assertEqual(attachments.sniff_image(JPEG), "image/jpeg")
        self.assertEqual(attachments.sniff_image(WEBP), "image/webp")
        self.assertIsNone(attachments.sniff_image(b"not an image"))
        part = attachments.image_part("a.png", b64(PNG))
        self.assertEqual(part["type"], "image_url")
        self.assertTrue(part["image_url"]["url"].startswith("data:image/png;base64,"))
        with self.assertRaises(ValueError):
            attachments.image_part("a.txt", b64(b"hello"))
        with patch.object(attachments, "MAX_IMAGE_BYTES", 10):
            with self.assertRaises(ValueError):
                attachments.image_part("big.png", b64(PNG))

    def test_local_extract_text_and_office(self):
        self.assertIn("极限", attachments.local_extract("笔记.md", "极限 0/0 型".encode("utf-8")))
        self.assertIn("第一段", attachments.local_extract("a.docx", docx_bytes()))
        self.assertIn("第二段", attachments.local_extract("a.docx", docx_bytes()))
        ppt = attachments.local_extract("a.pptx", pptx_bytes())
        self.assertIn("第一页标题", ppt)
        self.assertIn("导数", ppt)
        xls = attachments.local_extract("a.xlsx", xlsx_bytes())
        self.assertIn("科目", xls)
        self.assertIn("数学", xls)
        self.assertIsNone(attachments.local_extract("a.pdf", b"%PDF-1.4"))
        with self.assertRaises(ValueError):
            attachments.local_extract("bad.docx", b"not a zip")

    def test_extract_for_note_local_and_mock_pdf(self):
        out = attachments.extract_for_note("notes.txt", b64("每天只有一小时".encode("utf-8")))
        self.assertEqual(out["method"], "local")
        self.assertIn("一小时", out["text"])
        self.assertFalse(out["truncated"])
        pdf = attachments.extract_for_note("slide.pdf", b64(b"%PDF-1.4 fake"), mock=True)
        self.assertEqual(pdf["method"], "mock")
        self.assertIn("slide.pdf", pdf["text"])
        with self.assertRaises(ValueError):
            attachments.extract_for_note("a.exe", b64(b"MZ"))

    def test_extract_for_note_calls_ocr_for_pdf_when_live(self):
        with patch.object(attachments, "is_deepseek", return_value=True), \
                patch.object(llm, "_server_key", return_value="k"), \
                patch.object(attachments, "ocr_text", return_value={"text": "OCR 的正文", "pages": 2}) as ocr:
            out = attachments.extract_for_note("report.pdf", b64(b"%PDF-1.4 fake"))
        self.assertEqual(out["method"], "ocr")
        self.assertIn("OCR 的正文", out["text"])
        ocr.assert_called_once()

    def test_local_pdf_extract_optional(self):
        try:
            import pypdf  # noqa: F401
        except ImportError:
            self.skipTest("pypdf not installed")
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        files = glob.glob(os.path.join(base, "docs", "AI个人学习导师-*.pdf"))
        self.assertTrue(files, "找不到作品介绍 PDF")
        with open(files[0], "rb") as fh:
            data = fh.read()
        text = attachments.local_extract("作品介绍.pdf", data)
        self.assertIsNotNone(text)
        self.assertIn("AI 个人学习导师", text)

    def test_prepare_mock_with_image_and_file(self):
        res = attachments.prepare(
            [{"name": "图.png", "data": b64(PNG)}],
            [{"name": "笔记.txt", "data": b64("文档正文".encode("utf-8"))}],
            mock=True,
        )
        self.assertEqual(res["images"], ["图.png"])
        self.assertEqual(res["files"], ["笔记.txt"])
        self.assertEqual(res["parts"][0]["type"], "image_url")
        self.assertIn("【随附材料】", res["extra_text"])
        self.assertIn("文档：笔记.txt", res["extra_text"])

    def test_prepare_non_deepseek_uses_local_text_and_rejects_pdf(self):
        with patch.object(attachments, "is_deepseek", return_value=False):
            res = attachments.prepare([], [{"name": "a.docx", "data": b64(docx_bytes())}], api_key="k", mock=False)
            self.assertIn("第一段", res["extra_text"])
            self.assertEqual(res["parts"], [])
            with self.assertRaises(ValueError):
                attachments.prepare([], [{"name": "a.pdf", "data": b64(b"%PDF-1.4")}], api_key="k", mock=False)

    def test_prepare_deepseek_uploads_docs(self):
        with patch.object(attachments, "is_deepseek", return_value=True), \
                patch.object(llm, "_server_key", return_value="k"), \
                patch.object(attachments, "files_upload", return_value="file-api-abc") as up:
            res = attachments.prepare([], [{"name": "a.pdf", "data": b64(b"%PDF-1.4")}], rich=True, mock=False)
        self.assertEqual(res["parts"], [{"type": "file", "file_id": "file-api-abc"}])
        self.assertEqual(up.call_args.args[3], "rich_layout_recognition")
        self.assertIn("a.pdf", res["extra_text"])
        self.assertIn("rich_layout_recognition", res["extra_text"])

    def test_multipart_order_and_content(self):
        body, ctype = attachments._multipart(
            [("purpose", "text_recognition")], [("file", "a.pdf", b"PDFDATA")]
        )
        self.assertTrue(ctype.startswith("multipart/form-data; boundary="))
        self.assertLess(body.index(b'name="purpose"'), body.index(b'filename="a.pdf"'))
        self.assertIn(b"PDFDATA", body)

    def test_ocr_and_upload_parse_responses(self):
        with patch.object(attachments, "_post_multipart", return_value={"pages": [{"text": "第一页<｜ref｜>标题<｜/ref｜>"}]}) as fake:
            out = attachments.ocr_text("a.pdf", b"x", api_key="k")
        self.assertEqual(out["pages"], 1)
        self.assertNotIn("ref", out["text"])
        self.assertIn("第一页", out["text"])
        self.assertEqual(fake.call_args.args[0], llm.base_url() + "/tools/ocr")
        with patch.object(attachments, "_post_multipart", return_value={"id": "file-api-xyz"}):
            fid = attachments.files_upload("a.pdf", b"x", api_key="k")
        self.assertEqual(fid, "file-api-xyz")

    def test_capabilities_follow_api(self):
        with patch.object(llm, "live_ready", return_value=False):
            caps = attachments.capabilities()
            self.assertFalse(caps["files"])
        with patch.object(llm, "live_ready", return_value=True), \
                patch.object(attachments, "is_deepseek", return_value=True):
            caps = attachments.capabilities()
            self.assertTrue(caps["files"] and caps["ocr"] and caps["deepseek"])
            self.assertTrue(caps["images"])

    def test_mock_reply_mentions_material(self):
        reply = llm.mock_reply("【自定义导师设定】你是导师", "看图\n\n【随附材料】图片：图.png")
        self.assertIn("收到随附", reply)
        self.assertIn("【本次关键词】", reply)

    def test_brief_passes_attachments(self):
        parts = [{"type": "image_url", "image_url": {"url": "data:image/png;base64,xx"}}]
        reply = "【简报】看图题\n【派给】subject\nsubject：看材料回答"
        with patch.object(brief.llm, "chat", return_value=reply) as fake:
            out = brief.build(
                "看图", {}, [], attachments=parts, extra_text="\n\n【随附材料】图片：a.png"
            )
        self.assertEqual(out["roles"], ["subject"])
        self.assertEqual(fake.call_args.kwargs.get("attachments"), parts)
        self.assertIn("【随附材料】", fake.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
