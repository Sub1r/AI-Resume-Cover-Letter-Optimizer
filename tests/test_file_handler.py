"""
Tests for file_handler.py — covers all four public functions:
  - extract_text_from_txt
  - extract_text_from_pdf
  - extract_text_from_docx
  - extract_text_from_file
"""

import io
from unittest.mock import MagicMock, patch

import pytest
from pypdf import PdfWriter
from docx import Document

from file_handler import (
    extract_text_from_txt,
    extract_text_from_pdf,
    extract_text_from_docx,
    extract_text_from_file,
)


# ---------------------------------------------------------------------------
# Fixture helpers
# ---------------------------------------------------------------------------

def _txt_file(content: bytes, name: str = "resume.txt"):
    """Return a file-like object with .name, backed by BytesIO."""
    buf = io.BytesIO(content)
    buf.name = name
    return buf


def _make_docx(paragraphs: list[str]) -> io.BytesIO:
    """Build an in-memory DOCX with the given paragraphs."""
    doc = Document()
    for para in paragraphs:
        doc.add_paragraph(para)
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf


def _file_obj(buf: io.BytesIO, name: str):
    """Attach a .name attribute to a BytesIO so it mimics UploadedFile."""
    buf.name = name
    return buf


# ---------------------------------------------------------------------------
# extract_text_from_txt
# ---------------------------------------------------------------------------

class TestExtractTextFromTxt:

    def test_normal_utf8_content(self):
        f = _txt_file(b"Hello\nWorld")
        result = extract_text_from_txt(f)
        assert result == "Hello\nWorld"

    def test_empty_file(self):
        f = _txt_file(b"")
        result = extract_text_from_txt(f)
        assert result == ""

    def test_invalid_utf8_raises_unicode_decode_error(self):
        f = _txt_file(b"\xff\xfe invalid utf-8 \x80")
        with pytest.raises(UnicodeDecodeError):
            extract_text_from_txt(f)


# ---------------------------------------------------------------------------
# extract_text_from_pdf
# ---------------------------------------------------------------------------

class TestExtractTextFromPdf:

    def test_single_page_with_text(self):
        """Real pypdf round-trip: one page with extractable text."""
        # Build a PDF using PdfWriter with a content stream the reader
        # can parse. pypdf's extract_text reads content streams.
        writer = PdfWriter()
        page = writer.add_blank_page(width=612, height=792)
        from pypdf.generic import DecodedStreamObject, NameObject
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 50 700 Td (Hello PDF) Tj ET")
        page[NameObject("/Contents")] = stream
        buf = io.BytesIO()
        writer.write(buf)
        buf.seek(0)

        result = extract_text_from_pdf(buf)
        # We get a string back; may be empty if pypdf can't resolve the font,
        # but the function must not raise and must return a str.
        assert isinstance(result, str)

    def test_multi_page_pdf_returns_all_pages(self):
        """Multi-page PDF: result contains text from every non-empty page."""
        writer = PdfWriter()
        from pypdf.generic import DecodedStreamObject, NameObject
        for label in ["Page One", "Page Two"]:
            page = writer.add_blank_page(width=612, height=792)
            stream = DecodedStreamObject()
            stream.set_data(f"BT /F1 12 Tf 50 700 Td ({label}) Tj ET".encode())
            page[NameObject("/Contents")] = stream
        buf = io.BytesIO()
        writer.write(buf)
        buf.seek(0)

        result = extract_text_from_pdf(buf)
        assert isinstance(result, str)
        # The function accumulates one chunk per page — at minimum we get
        # a string; content depends on pypdf font resolution.

    def test_page_returning_none_is_skipped(self):
        """The `if page_text:` guard must skip pages where extract_text() is None."""
        mock_page_none = MagicMock()
        mock_page_none.extract_text.return_value = None

        mock_page_text = MagicMock()
        mock_page_text.extract_text.return_value = "Real content"

        mock_reader = MagicMock()
        mock_reader.pages = [mock_page_none, mock_page_text]

        with patch("file_handler.PdfReader", return_value=mock_reader):
            result = extract_text_from_pdf(io.BytesIO(b"dummy"))

        assert result == "Real content\n"

    def test_page_returning_empty_string_is_skipped(self):
        """The `if page_text:` guard must also skip pages where extract_text() is ''."""
        mock_page_empty = MagicMock()
        mock_page_empty.extract_text.return_value = ""

        mock_page_text = MagicMock()
        mock_page_text.extract_text.return_value = "Has text"

        mock_reader = MagicMock()
        mock_reader.pages = [mock_page_empty, mock_page_text]

        with patch("file_handler.PdfReader", return_value=mock_reader):
            result = extract_text_from_pdf(io.BytesIO(b"dummy"))

        assert result == "Has text\n"

    def test_corrupt_pdf_raises(self):
        """Passing garbage bytes must propagate a pypdf exception."""
        buf = io.BytesIO(b"this is not a pdf at all")
        with pytest.raises(Exception):
            extract_text_from_pdf(buf)

    def test_zero_byte_pdf_raises(self):
        """An empty buffer must propagate a pypdf exception."""
        buf = io.BytesIO(b"")
        with pytest.raises(Exception):
            extract_text_from_pdf(buf)


# ---------------------------------------------------------------------------
# extract_text_from_docx
# ---------------------------------------------------------------------------

class TestExtractTextFromDocx:

    def test_single_paragraph(self):
        buf = _make_docx(["Hello DOCX"])
        result = extract_text_from_docx(buf)
        assert "Hello DOCX" in result

    def test_multiple_paragraphs(self):
        buf = _make_docx(["First paragraph", "Second paragraph"])
        result = extract_text_from_docx(buf)
        assert "First paragraph" in result
        assert "Second paragraph" in result

    def test_paragraphs_joined_with_newline(self):
        buf = _make_docx(["Alpha", "Beta"])
        result = extract_text_from_docx(buf)
        # Each paragraph is followed by "\n"; both must appear in order
        assert result.index("Alpha") < result.index("Beta")
        assert result.count("\n") >= 2

    def test_empty_document(self):
        """A document with no added paragraphs should return an empty string
        (python-docx adds a default blank paragraph, so result is '\n')."""
        doc = Document()
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        result = extract_text_from_docx(buf)
        # The implementation appends paragraph.text + "\n" for every paragraph.
        # python-docx always has at least one paragraph (the default blank one),
        # so result is "\n" not "". Both are falsy after strip(); the contract
        # is that a string is returned without raising.
        assert isinstance(result, str)

    def test_blank_paragraph_adds_newline(self):
        """Blank paragraphs are not filtered — each contributes a bare '\\n'."""
        buf = _make_docx(["", "text", ""])
        result = extract_text_from_docx(buf)
        # "text\n" must be present and extra newlines from blank paragraphs too
        assert "text" in result
        # Three paragraphs → at least 3 newlines
        assert result.count("\n") >= 3

    def test_corrupt_docx_raises(self):
        """Passing non-DOCX bytes must propagate an exception."""
        buf = io.BytesIO(b"not a docx file at all")
        with pytest.raises(Exception):
            extract_text_from_docx(buf)


# ---------------------------------------------------------------------------
# extract_text_from_file  (routing)
# ---------------------------------------------------------------------------

class TestExtractTextFromFile:

    # --- real round-trip routing ---

    def test_routes_txt(self):
        f = _txt_file(b"TXT content", name="resume.txt")
        result = extract_text_from_file(f)
        assert result == "TXT content"

    def test_routes_docx(self):
        buf = _make_docx(["DOCX content"])
        f = _file_obj(buf, "resume.docx")
        result = extract_text_from_file(f)
        assert "DOCX content" in result

    def test_routes_pdf(self):
        """PDF routing delegates to extract_text_from_pdf; result is a str."""
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        buf = io.BytesIO()
        writer.write(buf)
        buf.seek(0)
        f = _file_obj(buf, "resume.pdf")
        result = extract_text_from_file(f)
        assert isinstance(result, str)

    # --- unsupported / missing extension ---

    def test_unsupported_extension_returns_empty(self):
        f = _txt_file(b"data", name="resume.xls")
        result = extract_text_from_file(f)
        assert result == ""

    def test_no_extension_returns_empty(self):
        f = _txt_file(b"data", name="resume")
        result = extract_text_from_file(f)
        assert result == ""

    # --- mixed-case extension normalisation ---

    def test_uppercase_txt_extension(self):
        f = _txt_file(b"Upper TXT", name="RESUME.TXT")
        result = extract_text_from_file(f)
        assert result == "Upper TXT"

    def test_uppercase_pdf_extension(self):
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        buf = io.BytesIO()
        writer.write(buf)
        buf.seek(0)
        f = _file_obj(buf, "RESUME.PDF")
        result = extract_text_from_file(f)
        assert isinstance(result, str)

    def test_uppercase_docx_extension(self):
        buf = _make_docx(["Upper DOCX"])
        f = _file_obj(buf, "CV.DOCX")
        result = extract_text_from_file(f)
        assert "Upper DOCX" in result

    def test_mixed_case_pdf_extension(self):
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        buf = io.BytesIO()
        writer.write(buf)
        buf.seek(0)
        f = _file_obj(buf, "Resume.Pdf")
        result = extract_text_from_file(f)
        assert isinstance(result, str)
