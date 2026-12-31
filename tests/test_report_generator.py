"""Unit tests for DOCX and PDF cover letter generators."""

from io import BytesIO
import zipfile

from docx import Document

from report_generator import (
    generate_cover_letter_docx,
    generate_cover_letter_pdf,
)


SAMPLE_COVER_LETTER = (
    "Dear Hiring Manager,\n\n"
    "I am excited to apply for the Backend Engineer role.\n"
    "I built FastAPI services backed by PostgreSQL.\n\n"
    "Sincerely,\n"
    "Ada Lovelace"
)


def test_generate_cover_letter_docx_returns_valid_readable_docx():
    data = generate_cover_letter_docx(SAMPLE_COVER_LETTER)

    assert isinstance(data, bytes)
    assert data.startswith(b"PK")
    assert zipfile.is_zipfile(BytesIO(data))

    doc = Document(BytesIO(data))
    full_text = "\n".join(paragraph.text for paragraph in doc.paragraphs)

    assert "Tailored Cover Letter" in full_text
    assert "Dear Hiring Manager," in full_text
    assert "I built FastAPI services backed by PostgreSQL." in full_text
    assert "Ada Lovelace" in full_text


def test_generate_cover_letter_docx_handles_empty_input():
    data = generate_cover_letter_docx("")

    assert zipfile.is_zipfile(BytesIO(data))
    doc = Document(BytesIO(data))
    assert doc.paragraphs


def test_generate_cover_letter_pdf_returns_valid_deterministic_pdf():
    first = generate_cover_letter_pdf(SAMPLE_COVER_LETTER)
    second = generate_cover_letter_pdf(SAMPLE_COVER_LETTER)

    assert isinstance(first, bytes)
    assert first.startswith(b"%PDF")
    assert len(first) > 500
    assert first == second


def test_generate_cover_letter_pdf_escapes_xml_special_chars():
    data = generate_cover_letter_pdf("R&D team <backend> & platform work.")
    assert data.startswith(b"%PDF")
